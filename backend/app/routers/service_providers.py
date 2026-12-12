from decimal import Decimal
from typing import Any, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.billing import Invoice, InvoiceItem
from app.models.fee import FeeType, ProviderSettlement, ServiceProvider
from app.models.user import AuditLog, User
from app.schemas.service_provider import (
    ProviderSettlement as ProviderSettlementSchema,
    ProviderSettlementPage,
    ProviderSettlementReconcile,
    ProviderSettlementStatus,
    ServiceProvider as ServiceProviderSchema,
    ServiceProviderCreate,
    ServiceProviderPage,
)
from app.services.credit_allocation import compute_item_credit_breakdowns

router = APIRouter(tags=["Service providers"])


def _write_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    old_value: Optional[dict[str, Any]],
    new_value: Optional[dict[str, Any]],
    reason: str,
) -> None:
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )


def compute_pass_through_collections(
    db: Session,
    provider_id: Optional[int] = None,
    billing_period_id: Optional[int] = None,
) -> dict[tuple[int, int], tuple[int, Decimal]]:
    """
    Tổng hợp số tiền thu hộ thực tế theo từng cặp `(provider_id, billing_period_id)`,
    bao gồm cả phần nộp tiền mặt và phần được khấu trừ qua `Invoice.credit_applied` (US-39).
    """
    stmt = (
        select(
            FeeType.provider_id,
            Invoice.billing_period_id,
            Invoice.household_id,
            InvoiceItem.id.label("item_id"),
            InvoiceItem.paid_amount,
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(FeeType, FeeType.id == InvoiceItem.fee_type_id)
        .where(
            FeeType.is_pass_through.is_(True),
            FeeType.provider_id.is_not(None),
        )
    )
    if provider_id is not None:
        stmt = stmt.where(FeeType.provider_id == provider_id)
    if billing_period_id is not None:
        stmt = stmt.where(Invoice.billing_period_id == billing_period_id)

    item_rows = db.execute(stmt).all()
    if not item_rows:
        return {}

    pass_through_hh_ids = {row.household_id for row in item_rows if row.household_id is not None}
    hh_with_credit = set(
        db.scalars(
            select(Invoice.household_id)
            .where(
                Invoice.household_id.in_(pass_through_hh_ids),
                Invoice.credit_applied > 0,
            )
            .distinct()
        ).all()
    )
    breakdowns = compute_item_credit_breakdowns(db, hh_with_credit) if hh_with_credit else {}

    collections: dict[tuple[int, int], tuple[int, Decimal]] = {}
    for row in item_rows:
        if row.provider_id is None or row.billing_period_id is None:
            continue
        bd = breakdowns.get(row.item_id) if row.household_id in hh_with_credit else None
        collected_val = (
            bd.effective_paid_amount
            if bd is not None
            else max(Decimal("0"), Decimal(str(row.paid_amount or 0)))
        )
        key = (row.provider_id, row.billing_period_id)
        prev_cnt, prev_sum = collections.get(key, (0, Decimal("0")))
        collections[key] = (prev_cnt + 1, prev_sum + collected_val)

    return collections


def sync_provider_settlements(
    db: Session,
    provider_id: Optional[int] = None,
    billing_period_id: Optional[int] = None,
    actor_user_id: Optional[int] = None,
) -> None:
    """
    Tự động đồng bộ bảng provider_settlements từ các khoản phí thu hộ (is_pass_through=True)
    đã phát sinh trong invoice_items theo từng cặp (provider_id, billing_period_id) (US-39, AC-39.1).

    - Nếu cặp chưa có bản ghi đối soát -> khởi tạo mới ở trạng thái PENDING.
    - Nếu bản ghi đang PENDING -> cập nhật total_collected theo tổng thực thu mới nhất.
    - Nếu bản ghi đã RECONCILED -> giữ nguyên snapshot đã chốt.
    """
    collections = compute_pass_through_collections(
        db=db,
        provider_id=provider_id,
        billing_period_id=billing_period_id,
    )
    if not collections:
        return

    existing_stmt = select(ProviderSettlement)
    if provider_id is not None:
        existing_stmt = existing_stmt.where(ProviderSettlement.provider_id == provider_id)
    if billing_period_id is not None:
        existing_stmt = existing_stmt.where(ProviderSettlement.billing_period_id == billing_period_id)

    existing_rows = db.scalars(existing_stmt).all()
    existing_map = {(row.provider_id, row.billing_period_id): row for row in existing_rows}

    dirty = False
    for (p_id, bp_id), (_item_cnt, collected_raw) in collections.items():
        collected = collected_raw.quantize(Decimal("0.01"))
        existing = existing_map.get((p_id, bp_id))
        if existing is None:
            db.add(
                ProviderSettlement(
                    provider_id=p_id,
                    billing_period_id=bp_id,
                    total_collected=collected,
                    amount_remitted=Decimal("0.00"),
                    status=ProviderSettlementStatus.PENDING.value,
                    created_by=actor_user_id,
                )
            )
            dirty = True
        elif existing.status == ProviderSettlementStatus.PENDING.value:
            current_val = Decimal(str(existing.total_collected or 0)).quantize(Decimal("0.01"))
            if current_val != collected:
                existing.total_collected = collected
                dirty = True

    if dirty:
        try:
            db.commit()
        except IntegrityError:
            # Phòng ngừa race condition khi 2 request đồng thời tạo cùng (provider_id, billing_period_id)
            db.rollback()


# =====================================================================
# US-39: GET /service-providers — Danh sách nhà cung cấp
# =====================================================================
@router.get(
    "/service-providers",
    response_model=ServiceProviderPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách nhà cung cấp (điện, nước, internet)",
    description="Tra cứu danh sách nhà cung cấp dịch vụ thu hộ có phân trang (US-39). Phân quyền: ADMIN, ACCOUNTANT.",
    operation_id="listServiceProviders",
)
def list_service_providers(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "ACCOUNTANT")),
) -> ServiceProviderPage:
    query = select(ServiceProvider)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    providers = db.scalars(
        query.order_by(ServiceProvider.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ServiceProviderPage(
        items=[ServiceProviderSchema.model_validate(p) for p in providers],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-39: POST /service-providers — Thêm nhà cung cấp
# =====================================================================
@router.post(
    "/service-providers",
    response_model=ServiceProviderSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Thêm nhà cung cấp",
    description="Thêm mới nhà cung cấp dịch vụ thu hộ (điện, nước, internet...) (US-39). Phân quyền: ADMIN, ACCOUNTANT.",
    operation_id="createServiceProvider",
)
def create_service_provider(
    req: ServiceProviderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "ACCOUNTANT")),
) -> ServiceProviderSchema:
    provider = ServiceProvider(
        name=req.name,
        service_type=req.service_type.value,
        contact=req.contact,
        is_active=True,
    )
    db.add(provider)
    db.flush()

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_SERVICE_PROVIDER",
        entity_type="SERVICE_PROVIDER",
        entity_id=provider.id,
        old_value=None,
        new_value={
            "id": provider.id,
            "name": provider.name,
            "service_type": provider.service_type,
            "contact": provider.contact,
            "is_active": provider.is_active,
        },
        reason=f"Thêm nhà cung cấp dịch vụ '{provider.name}' ({provider.service_type}).",
    )
    db.commit()
    db.refresh(provider)

    return ServiceProviderSchema.model_validate(provider)


# =====================================================================
# US-39: GET /provider-settlements — Đối soát thu hộ theo kỳ
# =====================================================================
@router.get(
    "/provider-settlements",
    response_model=ProviderSettlementPage,
    status_code=status.HTTP_200_OK,
    summary="Đối soát thu hộ theo kỳ",
    description=(
        "Tra cứu bảng đối soát thu hộ điện/nước/internet theo nhà cung cấp và kỳ thu (US-39, AC-39.1). "
        "Tự động đồng bộ số tiền thu hộ từ các khoản is_pass_through=True. Phân quyền: ADMIN, ACCOUNTANT."
    ),
    operation_id="listProviderSettlements",
)
def list_provider_settlements(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    provider_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID nhà cung cấp"),
    billing_period_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID kỳ thu"),
    status_param: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái (PENDING, RECONCILED)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "ACCOUNTANT")),
) -> ProviderSettlementPage:
    status_clean: Optional[str] = None
    if status_param is not None:
        status_clean = status_param.strip().upper()
        valid_statuses = {s.value for s in ProviderSettlementStatus}
        if status_clean not in valid_statuses:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái đối soát chỉ có thể là PENDING hoặc RECONCILED.",
                details=[{"field": "status", "message": f"Giá trị không hợp lệ: {status_param}"}],
            )

    # Đồng bộ tự động các cặp (provider_id, billing_period_id) từ khoản thu hộ thực tế
    sync_provider_settlements(
        db=db,
        provider_id=provider_id,
        billing_period_id=billing_period_id,
        actor_user_id=current_user.id,
    )

    query = select(ProviderSettlement)
    if provider_id is not None:
        query = query.where(ProviderSettlement.provider_id == provider_id)
    if billing_period_id is not None:
        query = query.where(ProviderSettlement.billing_period_id == billing_period_id)
    if status_clean is not None:
        query = query.where(ProviderSettlement.status == status_clean)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    rows = db.scalars(
        query.options(
            joinedload(ProviderSettlement.provider),
            joinedload(ProviderSettlement.billing_period),
        )
        .order_by(ProviderSettlement.billing_period_id.desc(), ProviderSettlement.provider_id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ProviderSettlementPage(
        items=[ProviderSettlementSchema.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-39: POST /provider-settlements/{id}/reconcile — Ghi nhận đã nộp lại nhà cung cấp
# =====================================================================
@router.post(
    "/provider-settlements/{settlement_id:int}/reconcile",
    response_model=ProviderSettlementSchema,
    status_code=status.HTTP_200_OK,
    summary="Ghi nhận đã nộp lại nhà cung cấp",
    description=(
        "Xác nhận số tiền và ngày đã chuyển trả tiền thu hộ cho nhà cung cấp, chuyển trạng thái sang RECONCILED "
        "và ghi Audit Log (US-39). Phân quyền: ADMIN, ACCOUNTANT."
    ),
    operation_id="reconcileProviderSettlement",
)
def reconcile_provider_settlement(
    settlement_id: int,
    req: ProviderSettlementReconcile,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "ACCOUNTANT")),
) -> ProviderSettlementSchema:
    settlement = db.scalar(
        select(ProviderSettlement)
        .where(ProviderSettlement.id == settlement_id)
        .with_for_update()
    )
    if not settlement:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy bản ghi đối soát nhà cung cấp có ID {settlement_id}.",
        )

    if settlement.status == ProviderSettlementStatus.RECONCILED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_RECONCILED",
            message=f"Bản ghi đối soát ID {settlement_id} đã được xác nhận đối soát trước đó.",
        )

    # Làm mới total_collected từ dữ liệu thu hộ mới nhất (nếu có phát sinh invoice_items thu hộ)
    # trước khi chốt cứng trạng thái RECONCILED.
    latest_collections = compute_pass_through_collections(
        db=db,
        provider_id=settlement.provider_id,
        billing_period_id=settlement.billing_period_id,
    )
    latest_pair = latest_collections.get((settlement.provider_id, settlement.billing_period_id))
    if latest_pair and latest_pair[0] > 0:
        settlement.total_collected = latest_pair[1].quantize(Decimal("0.01"))

    old_val = {
        "total_collected": int(round(settlement.total_collected)),
        "amount_remitted": int(round(settlement.amount_remitted)),
        "remitted_date": settlement.remitted_date.isoformat() if settlement.remitted_date else None,
        "status": settlement.status,
        "note": settlement.note,
    }

    settlement.amount_remitted = Decimal(req.amount_remitted)
    settlement.remitted_date = req.remitted_date
    settlement.note = req.note
    settlement.status = ProviderSettlementStatus.RECONCILED.value

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="RECONCILE_PROVIDER_SETTLEMENT",
        entity_type="PROVIDER_SETTLEMENT",
        entity_id=settlement.id,
        old_value=old_val,
        new_value={
            "total_collected": int(round(settlement.total_collected)),
            "amount_remitted": req.amount_remitted,
            "remitted_date": req.remitted_date.isoformat(),
            "status": settlement.status,
            "note": settlement.note,
        },
        reason=req.note or f"Xác nhận đối soát nộp lại tiền thu hộ (bản ghi ID {settlement.id}).",
    )
    db.commit()

    loaded = db.scalar(
        select(ProviderSettlement)
        .options(
            joinedload(ProviderSettlement.provider),
            joinedload(ProviderSettlement.billing_period),
        )
        .where(ProviderSettlement.id == settlement.id)
    )
    return ProviderSettlementSchema.model_validate(loaded)
