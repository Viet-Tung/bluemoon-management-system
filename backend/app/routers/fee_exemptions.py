import calendar
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import Household
from app.models.user import AuditLog, User
from app.schemas.common import round_vnd
from app.schemas.fee import (
    DiscountType,
    ExemptionCreate,
    ExemptionRevoke,
    ExemptionStatus,
    FeeExemption as FeeExemptionSchema,
    FeeExemptionPage,
)

router = APIRouter(tags=["Fee catalog"])


def _check_exemption_overlap(
    db: Session,
    *,
    household_id: int,
    fee_type_id: int,
    valid_from: date,
    valid_to: Optional[date],
    statuses: tuple[str, ...],
    exclude_id: Optional[int] = None,
) -> None:
    """Kiểm tra chồng lấn thời gian hiệu lực miễn giảm cho cùng hộ và khoản thu (AC-16.5)."""
    stmt = select(FeeExemption).where(
        FeeExemption.household_id == household_id,
        FeeExemption.fee_type_id == fee_type_id,
        FeeExemption.status.in_(statuses),
        FeeExemption.valid_from <= (valid_to or date.max),
        or_(FeeExemption.valid_to.is_(None), FeeExemption.valid_to >= valid_from),
    )
    if exclude_id is not None:
        stmt = stmt.where(FeeExemption.id != exclude_id)
    if db.scalar(stmt):
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="EXEMPTION_OVERLAP",
            message="Hộ gia đình đã có chính sách miễn giảm trùng khoản thu trong khoảng thời gian đã chọn.",
            details=[{"field": "valid_from", "message": "Khoảng thời gian hiệu lực bị chồng lấn với chính sách hiện có."}],
        )


@router.get(
    "",
    response_model=FeeExemptionPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách chính sách miễn giảm",
    description="Tra cứu danh sách chính sách miễn giảm có phân trang và bộ lọc theo hộ, khoản thu, trạng thái (US-15, US-16). Phân quyền: BQT, ACCOUNTANT.",
    operation_id="listExemptions",
)
def list_exemptions(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Kích thước trang (1-100)"),
    household_id: Optional[int] = Query(default=None, description="Lọc theo ID hộ gia đình"),
    fee_type_id: Optional[int] = Query(default=None, description="Lọc theo ID khoản thu"),
    status_filter: Optional[ExemptionStatus] = Query(default=None, alias="status", description="Lọc theo trạng thái (PENDING, ACTIVE, EXPIRED, REVOKED)"),
    billing_period_id: Optional[int] = Query(default=None, ge=1, description="Lọc và tính tổng số tiền miễn giảm trong kỳ (AC-16.1)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> FeeExemptionPage:
    """Tra cứu danh sách chính sách miễn giảm phí có phân trang và bộ lọc."""
    stmt = select(FeeExemption)

    if household_id is not None:
        stmt = stmt.where(FeeExemption.household_id == household_id)

    if fee_type_id is not None:
        stmt = stmt.where(FeeExemption.fee_type_id == fee_type_id)

    if status_filter is not None:
        stmt = stmt.where(FeeExemption.status == status_filter.value)

    total_exempted_amount: Optional[int] = None
    if billing_period_id is not None:
        bp = db.get(BillingPeriod, billing_period_id)
        if bp is None:
            return FeeExemptionPage(
                page=page,
                page_size=page_size,
                total=0,
                items=[],
                total_exempted_amount=0,
            )
        m_start = bp.period_month.replace(day=1)
        m_end = date(m_start.year, m_start.month, calendar.monthrange(m_start.year, m_start.month)[1])
        stmt = stmt.where(
            FeeExemption.valid_from <= m_end,
            or_(FeeExemption.valid_to.is_(None), FeeExemption.valid_to >= m_start),
        )
        inv_filters = [Invoice.billing_period_id == billing_period_id]
        if household_id is not None:
            inv_filters.append(Invoice.household_id == household_id)
        if fee_type_id is not None:
            inv_filters.append(InvoiceItem.fee_type_id == fee_type_id)
        raw_sum = db.scalar(
            select(func.coalesce(func.sum(InvoiceItem.discount_amount), 0))
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
            .where(*inv_filters)
        )
        total_exempted_amount = max(0, int(round_vnd(raw_sum or 0)))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    offset = (page - 1) * page_size
    items = db.scalars(
        stmt.options(joinedload(FeeExemption.household), joinedload(FeeExemption.fee_type))
        .order_by(FeeExemption.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return FeeExemptionPage(
        page=page,
        page_size=page_size,
        total=total,
        items=[FeeExemptionSchema.model_validate(x) for x in items],
        total_exempted_amount=total_exempted_amount,
    )


@router.post(
    "",
    response_model=FeeExemptionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo đề xuất chính sách miễn giảm",
    description="Kế toán lập đề xuất chính sách miễn giảm (mặc định trạng thái PENDING, chờ BQT phê duyệt theo Ma trận SoD, AC-16.2). Phân quyền: ACCOUNTANT.",
    operation_id="createExemption",
)
def create_exemption(
    req: ExemptionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> FeeExemptionSchema:
    """Kế toán tạo đề xuất chính sách miễn giảm ở trạng thái PENDING (US-16)."""
    household = db.get(Household, req.household_id)
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình với ID {req.household_id}.",
            details=[{"field": "household_id", "message": f"Hộ gia đình ID {req.household_id} không tồn tại."}],
        )

    fee_type = db.get(FeeType, req.fee_type_id)
    if not fee_type:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy khoản thu với ID {req.fee_type_id}.",
            details=[{"field": "fee_type_id", "message": f"Khoản thu ID {req.fee_type_id} không tồn tại."}],
        )

    if fee_type.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Khoản thu '{fee_type.code}' đã ngừng áp dụng, không thể tạo chính sách miễn giảm.",
            details=[{"field": "fee_type_id", "message": "Khoản thu đang ở trạng thái INACTIVE."}],
        )

    if fee_type.calc_method == "PER_HOUSEHOLD" and req.discount_type == DiscountType.AMOUNT:
        rate_stmt = (
            select(FeeRate)
            .where(
                FeeRate.fee_type_id == req.fee_type_id,
                FeeRate.effective_from <= req.valid_from,
                or_(FeeRate.effective_to.is_(None), FeeRate.effective_to >= req.valid_from),
            )
            .order_by(FeeRate.effective_from.desc(), FeeRate.id.desc())
            .limit(1)
        )
        applicable_rate = db.scalar(rate_stmt)
        if (
            applicable_rate is not None
            and applicable_rate.unit_price is not None
            and req.discount_value > float(applicable_rate.unit_price)
        ):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message=f"Số tiền miễn giảm ({int(req.discount_value):,} VNĐ) không được vượt quá đơn giá gốc ({int(applicable_rate.unit_price):,} VNĐ).",
                details=[{"field": "discount_value", "message": "Số tiền miễn giảm vượt quá mức phí gốc của khoản thu."}],
            )

    _check_exemption_overlap(
        db,
        household_id=req.household_id,
        fee_type_id=req.fee_type_id,
        valid_from=req.valid_from,
        valid_to=req.valid_to,
        statuses=("ACTIVE", "PENDING"),
    )

    exemption = FeeExemption(
        household_id=req.household_id,
        fee_type_id=req.fee_type_id,
        discount_type=req.discount_type.value,
        discount_value=req.discount_value,
        reason=req.reason,
        decision_no=req.decision_no,
        created_by=current_user.id,
        approved_by=None,
        approved_at=None,
        valid_from=req.valid_from,
        valid_to=req.valid_to,
        status="PENDING",
    )
    db.add(exemption)
    db.flush()

    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    new_state: Dict[str, Any] = {
        "id": exemption.id,
        "household_id": req.household_id,
        "household_code": household.household_code,
        "fee_type_id": req.fee_type_id,
        "fee_type_code": fee_type.code,
        "discount_type": req.discount_type.value,
        "discount_value": req.discount_value,
        "reason": req.reason,
        "decision_no": req.decision_no,
        "created_by": current_user.id,
        "valid_from": str(req.valid_from),
        "valid_to": str(req.valid_to) if req.valid_to else None,
        "status": "PENDING",
    }

    audit = AuditLog(
        user_id=current_user.id,
        action="CREATE_EXEMPTION",
        entity_type="FEE_EXEMPTION",
        entity_id=str(exemption.id),
        old_value=None,
        new_value=new_state,
        reason=f"Đề xuất chính sách miễn giảm cho hộ '{household.household_code}' khoản '{fee_type.code}' (QĐ: {req.decision_no}).",
        ip_address=client_ip,
        user_agent=user_agent,
    )
    db.add(audit)
    db.commit()

    loaded = db.scalar(
        select(FeeExemption)
        .options(joinedload(FeeExemption.household), joinedload(FeeExemption.fee_type))
        .where(FeeExemption.id == exemption.id)
    )
    return FeeExemptionSchema.model_validate(loaded)


@router.post(
    "/{id:int}/approve",
    response_model=FeeExemptionSchema,
    status_code=status.HTTP_200_OK,
    summary="BQT phê duyệt chính sách miễn giảm",
    description="Chuyển chính sách miễn giảm từ PENDING sang ACTIVE, ghi approved_by từ JWT BQT và ghi Audit Log (AC-16.3). Phân quyền: BQT.",
    operation_id="approveExemption",
)
def approve_exemption(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> FeeExemptionSchema:
    """BQT phê duyệt chính sách miễn giảm đang PENDING (AC-16.3)."""
    exemption = db.scalar(select(FeeExemption).where(FeeExemption.id == id).with_for_update(of=FeeExemption))
    if not exemption:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy chính sách miễn giảm với ID {id}.",
        )

    if exemption.status != ExemptionStatus.PENDING.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_EXEMPTION_STATUS",
            message=f"Chính sách miễn giảm ID {id} đang ở trạng thái '{exemption.status}', chỉ phê duyệt được hồ sơ ở trạng thái PENDING.",
        )

    _check_exemption_overlap(
        db,
        household_id=exemption.household_id,
        fee_type_id=exemption.fee_type_id,
        valid_from=exemption.valid_from,
        valid_to=exemption.valid_to,
        statuses=("ACTIVE",),
        exclude_id=exemption.id,
    )

    old_status = exemption.status
    exemption.status = ExemptionStatus.ACTIVE.value
    exemption.approved_by = current_user.id
    exemption.approved_at = datetime.now(timezone.utc)

    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="APPROVE_EXEMPTION",
            entity_type="FEE_EXEMPTION",
            entity_id=str(exemption.id),
            old_value={"status": old_status},
            new_value={
                "status": exemption.status,
                "approved_by": current_user.id,
                "approved_at": exemption.approved_at.isoformat(),
            },
            reason=f"BQT phê duyệt chính sách miễn giảm ID {exemption.id} (QĐ: {exemption.decision_no}).",
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )
    db.commit()

    loaded = db.scalar(
        select(FeeExemption)
        .options(joinedload(FeeExemption.household), joinedload(FeeExemption.fee_type))
        .where(FeeExemption.id == exemption.id)
    )
    return FeeExemptionSchema.model_validate(loaded)


@router.post(
    "/{id:int}/revoke",
    response_model=FeeExemptionSchema,
    status_code=status.HTTP_200_OK,
    summary="BQT thu hồi chính sách miễn giảm",
    description="Ghi nhận lý do thu hồi và Audit Log (AC-16.4). Chỉ áp dụng khi đang ACTIVE (409 INVALID_EXEMPTION_STATUS nếu chưa duyệt hoặc đã kết thúc). Phân quyền: BQT.",
    operation_id="revokeExemption",
)
def revoke_exemption(
    id: int,
    req: ExemptionRevoke,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> FeeExemptionSchema:
    """Thu hồi chính sách miễn giảm phí (US-16)."""
    exemption = db.scalar(select(FeeExemption).where(FeeExemption.id == id).with_for_update(of=FeeExemption))
    if not exemption:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy chính sách miễn giảm với ID {id}."
        )

    if exemption.status == ExemptionStatus.REVOKED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_REVOKED",
            message=f"Chính sách miễn giảm với ID {id} đã bị thu hồi trước đó.",
            details=[{"field": "status", "message": "Chính sách đang ở trạng thái REVOKED."}],
        )

    if exemption.status != ExemptionStatus.ACTIVE.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_EXEMPTION_STATUS",
            message=f"Chính sách miễn giảm ID {id} đang ở trạng thái '{exemption.status}', chỉ có thể thu hồi khi đang ACTIVE.",
        )

    old_status = exemption.status
    exemption.status = ExemptionStatus.REVOKED.value
    exemption.revoked_by = current_user.id
    exemption.revoked_at = datetime.now(timezone.utc)
    exemption.revoke_reason = req.reason

    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="REVOKE_EXEMPTION",
            entity_type="FEE_EXEMPTION",
            entity_id=str(exemption.id),
            old_value={"status": old_status},
            new_value={
                "status": exemption.status,
                "revoked_by": current_user.id,
                "revoked_at": exemption.revoked_at.isoformat(),
                "revoke_reason": req.reason,
            },
            reason=f"Thu hồi chính sách miễn giảm ID {exemption.id}: {req.reason}",
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )
    db.commit()

    loaded = db.scalar(
        select(FeeExemption)
        .options(joinedload(FeeExemption.household), joinedload(FeeExemption.fee_type))
        .where(FeeExemption.id == exemption.id)
    )
    return FeeExemptionSchema.model_validate(loaded)