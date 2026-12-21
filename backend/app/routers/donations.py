from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.donation import Donation, DonationCampaign
from app.models.payment import generate_next_document_no
from app.models.property import ApartmentOccupancy, Household
from app.models.user import AuditLog, User
from app.schemas.donation import (
    Donation as DonationSchema,
    DonationCampaign as DonationCampaignSchema,
    DonationCampaignCreate,
    DonationCampaignPage,
    DonationCampaignStatus,
    DonationCancel,
    DonationCreate,
    DonationPage,
    DonationStatus,
)
from app.schemas.payment import PaymentMethod
from app.services.receipt_pdf import render_donation_receipt_pdf

router = APIRouter(tags=["Donations"])

_STAFF_ROLES = ("BQT", "ACCOUNTANT", "TREASURER")


def _to_vnd_int(value: Any) -> int:
    if value is None:
        return 0
    return int(round(Decimal(str(value))))


def _write_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    old_value: Optional[Dict[str, Any]],
    new_value: Optional[Dict[str, Any]],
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


def _fetch_campaign_aggregates(
    db: Session,
    campaign_ids: List[int],
) -> Dict[int, Tuple[int, int]]:
    """
    Tổng hợp (total_collected, donation_count) chỉ từ các phiếu đóng góp VALID
    cho toàn bộ danh sách campaign_ids trong đúng 1 truy vấn SQL (Zero N+1).
    """
    if not campaign_ids:
        return {}
    rows = db.execute(
        select(
            Donation.campaign_id,
            func.coalesce(func.sum(Donation.amount), 0).label("total_collected"),
            func.count(Donation.id).label("donation_count"),
        )
        .where(
            Donation.campaign_id.in_(campaign_ids),
            Donation.status == DonationStatus.VALID.value,
        )
        .group_by(Donation.campaign_id)
    ).all()
    return {
        row.campaign_id: (_to_vnd_int(row.total_collected), int(row.donation_count or 0))
        for row in rows
    }


def _build_campaign_schema(
    campaign: DonationCampaign,
    agg_map: Dict[int, Tuple[int, int]],
) -> DonationCampaignSchema:
    total_collected, donation_count = agg_map.get(campaign.id, (0, 0))
    return DonationCampaignSchema(
        id=campaign.id,
        code=campaign.code,
        name=campaign.name,
        description=campaign.description,
        start_date=campaign.start_date,
        end_date=campaign.end_date,
        status=DonationCampaignStatus(campaign.status),
        total_collected=total_collected,
        donation_count=donation_count,
        created_at=campaign.created_at,
    )


def load_campaigns_page(
    db: Session,
    page: int,
    page_size: int,
    status_filter: Optional[str] = None,
    exclude_draft: bool = False,
) -> DonationCampaignPage:
    """Truy vấn danh sách đợt vận động có phân trang kèm tổng hợp Zero N+1 (dùng chung cho back-office & portal)."""
    filters = []
    if status_filter is not None:
        filters.append(DonationCampaign.status == status_filter)

    total = db.scalar(select(func.count(DonationCampaign.id)).where(*filters)) or 0
    campaigns = db.scalars(
        select(DonationCampaign)
        .where(*filters)
        .order_by(
            (DonationCampaign.status == DonationCampaignStatus.ACTIVE.value).desc(),
            DonationCampaign.start_date.desc(),
            DonationCampaign.id.desc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    agg_map = _fetch_campaign_aggregates(db, [c.id for c in campaigns])
    return DonationCampaignPage(
        items=[_build_campaign_schema(c, agg_map) for c in campaigns],
        page=page,
        page_size=page_size,
        total=total,
    )


def _donation_eager_options():
    """Eager-load đồng nhất cho Donation để tránh N+1 query và không làm lệch LIMIT phân trang."""
    return (
        joinedload(Donation.campaign),
        joinedload(Donation.household)
        .selectinload(Household.occupancies)
        .joinedload(ApartmentOccupancy.apartment),
        joinedload(Donation.collector),
    )


def _load_donation_with_relations(db: Session, donation_id: int) -> Optional[Donation]:
    return db.scalar(
        select(Donation)
        .options(*_donation_eager_options())
        .where(Donation.id == donation_id)
    )


# =====================================================================
# US-40: GET /donation-campaigns — Danh sách đợt vận động
# =====================================================================
@router.get(
    "/donation-campaigns",
    response_model=DonationCampaignPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách đợt vận động",
    description="Tra cứu danh sách các đợt vận động đóng góp tự nguyện kèm tổng tiền và số lượt ủng hộ hợp lệ (US-40). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="listCampaigns",
)
def list_campaigns(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái ACTIVE hoặc CLOSED",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*_STAFF_ROLES)),
) -> DonationCampaignPage:
    normalized_status: Optional[str] = None
    if status_filter is not None:
        cleaned = status_filter.strip().upper()
        if cleaned not in (
            DonationCampaignStatus.ACTIVE.value,
            DonationCampaignStatus.CLOSED.value,
        ):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái đợt vận động không hợp lệ.",
                details=[{"field": "status", "message": "Trạng thái phải là ACTIVE hoặc CLOSED."}],
            )
        normalized_status = cleaned

    # Theo đặc tả US-40/UC-40: TREASURER chỉ nhìn thấy các đợt vận động đang mở (ACTIVE)
    if current_user.role and current_user.role.code == "TREASURER":
        if normalized_status == DonationCampaignStatus.CLOSED.value:
            return DonationCampaignPage(items=[], page=page, page_size=page_size, total=0)
        normalized_status = DonationCampaignStatus.ACTIVE.value

    return load_campaigns_page(
        db=db,
        page=page,
        page_size=page_size,
        status_filter=normalized_status,
        exclude_draft=False,
    )


# =====================================================================
# US-40: POST /donation-campaigns — Tạo đợt vận động mới
# =====================================================================
@router.post(
    "/donation-campaigns",
    response_model=DonationCampaignSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo đợt vận động mới",
    description="Tạo đợt vận động đóng góp tự nguyện mới (US-40). Chặn trùng mã đợt (`409 DUPLICATE_CAMPAIGN_CODE`). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="createCampaign",
)
def create_campaign(
    payload: DonationCampaignCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> DonationCampaignSchema:
    existing = db.scalar(
        select(DonationCampaign).where(
            func.lower(DonationCampaign.code) == payload.code.lower()
        )
    )
    if existing is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_CAMPAIGN_CODE",
            message=f"Mã đợt vận động '{payload.code}' đã tồn tại.",
            details=[{"field": "code", "message": f"Đợt vận động mã '{existing.code}' đã có trong hệ thống."}],
        )

    now = datetime.now(timezone.utc)
    campaign = DonationCampaign(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=DonationCampaignStatus.ACTIVE.value,
        created_by=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(campaign)

    try:
        db.flush()
        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="CREATE_DONATION_CAMPAIGN",
            entity_type="DONATION_CAMPAIGN",
            entity_id=campaign.id,
            old_value=None,
            new_value={
                "code": campaign.code,
                "name": campaign.name,
                "start_date": campaign.start_date.isoformat(),
                "end_date": campaign.end_date.isoformat() if campaign.end_date else None,
                "status": campaign.status,
            },
            reason=f"Tạo đợt vận động đóng góp tự nguyện '{campaign.name}' ({campaign.code}).",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_CAMPAIGN_CODE",
            message=f"Mã đợt vận động '{payload.code}' đã tồn tại.",
            details=[{"field": "code", "message": "Mã đợt vận động bị trùng."}],
        )

    db.refresh(campaign)
    return _build_campaign_schema(campaign, {})


# =====================================================================
# US-40: POST /donation-campaigns/{id}/close — Kết thúc đợt vận động
# =====================================================================
@router.post(
    "/donation-campaigns/{id}/close",
    response_model=DonationCampaignSchema,
    status_code=status.HTTP_200_OK,
    summary="Kết thúc đợt vận động",
    description="Đóng đợt vận động (chuyển sang CLOSED), ngừng tiếp nhận khoản đóng góp mới (US-40). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="closeCampaign",
)
def close_campaign(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> DonationCampaignSchema:
    campaign = db.scalar(
        select(DonationCampaign)
        .where(DonationCampaign.id == id)
        .with_for_update()
    )
    if not campaign:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy đợt vận động.",
            details=[{"field": "id", "message": f"Đợt vận động với ID {id} không tồn tại."}],
        )

    if campaign.status == DonationCampaignStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_CLOSED",
            message="Đợt vận động này đã kết thúc trước đó.",
            details=[{"field": "status", "message": f"Đợt vận động '{campaign.code}' đã ở trạng thái CLOSED."}],
        )

    old_status = campaign.status
    now = datetime.now(timezone.utc)
    campaign.status = DonationCampaignStatus.CLOSED.value
    campaign.updated_at = now

    agg_map = _fetch_campaign_aggregates(db, [campaign.id])
    total_collected, donation_count = agg_map.get(campaign.id, (0, 0))

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CLOSE_DONATION_CAMPAIGN",
        entity_type="DONATION_CAMPAIGN",
        entity_id=campaign.id,
        old_value={"status": old_status},
        new_value={
            "status": campaign.status,
            "total_collected": total_collected,
            "donation_count": donation_count,
        },
        reason=f"Kết thúc đợt vận động '{campaign.name}' ({campaign.code}).",
    )
    db.commit()
    db.refresh(campaign)
    return _build_campaign_schema(campaign, agg_map)


# =====================================================================
# US-41: GET /donations — Danh sách khoản đóng góp (chỉ nội bộ, cấm RESIDENT — WL-026)
# =====================================================================
@router.get(
    "/donations",
    response_model=DonationPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách đóng góp",
    description="Tra cứu chi tiết các phiếu đóng góp tự nguyện theo đợt vận động, hộ gia đình và trạng thái (US-41, WL-026). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="listDonations",
)
def list_donations(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    campaign_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID đợt vận động"),
    household_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID hộ gia đình"),
    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái VALID hoặc CANCELLED",
    ),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ACCOUNTANT", "TREASURER")),
) -> DonationPage:
    normalized_status: Optional[str] = None
    if status_filter is not None:
        cleaned = status_filter.strip().upper()
        if cleaned not in (DonationStatus.VALID.value, DonationStatus.CANCELLED.value):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái phiếu đóng góp không hợp lệ.",
                details=[{"field": "status", "message": "Trạng thái phải là VALID hoặc CANCELLED."}],
            )
        normalized_status = cleaned

    filters = []
    if campaign_id is not None:
        filters.append(Donation.campaign_id == campaign_id)
    if household_id is not None:
        filters.append(Donation.household_id == household_id)
    if normalized_status is not None:
        filters.append(Donation.status == normalized_status)

    total = db.scalar(select(func.count(Donation.id)).where(*filters)) or 0
    donations = db.scalars(
        select(Donation)
        .options(*_donation_eager_options())
        .where(*filters)
        .order_by(Donation.donated_at.desc(), Donation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return DonationPage(
        items=[DonationSchema.model_validate(d) for d in donations],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-41: POST /donations — Ghi nhận đóng góp tự nguyện (tách biệt công nợ AC-40.1)
# =====================================================================
def _resolve_idempotent_donation(
    db: Session,
    idempotency_key: Optional[str],
    payload: DonationCreate,
    response: Response,
) -> Optional[DonationSchema]:
    """Kiểm tra Idempotency-Key trực tiếp qua cột donations.idempotency_key UNIQUE (US-41)."""
    if not idempotency_key:
        return None
    existing_donation = db.scalar(
        select(Donation)
        .options(
            joinedload(Donation.campaign),
            joinedload(Donation.household).joinedload(Household.occupancies).joinedload(ApartmentOccupancy.apartment),
            joinedload(Donation.collector),
            joinedload(Donation.canceller),
        )
        .where(Donation.idempotency_key == idempotency_key)
    )
    if existing_donation is None:
        return None

    same_payload = (
        existing_donation.campaign_id == payload.campaign_id
        and existing_donation.household_id == payload.household_id
        and Decimal(existing_donation.amount) == Decimal(payload.amount)
        and existing_donation.method == payload.method.value
        and (existing_donation.note or None) == (payload.note or None)
        and (existing_donation.reference_no or None) == (payload.reference_no or None)
    )
    if same_payload:
        response.status_code = status.HTTP_200_OK
        return DonationSchema.model_validate(existing_donation)

    raise AppAPIException(
        status_code=status.HTTP_409_CONFLICT,
        code="IDEMPOTENCY_KEY_REUSED",
        message="Idempotency-Key đã được sử dụng cho một phiếu đóng góp tự nguyện khác.",
        details=[{"field": "Idempotency-Key", "message": "Trùng Idempotency-Key nhưng khác nội dung."}],
    )


@router.post(
    "/donations",
    response_model=DonationSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận đóng góp tự nguyện",
    description=(
        "Người thu lấy từ token. Tự sinh mã phiếu xác nhận `QT00000001`. "
        "TREASURER thu CASH/BANK_TRANSFER; ACCOUNTANT chỉ nhập BANK_TRANSFER kèm ghi chú (D-03, AC-41.1). "
        "Phân quyền: TREASURER, ACCOUNTANT."
    ),
    operation_id="createDonation",
)
def create_donation(
    payload: DonationCreate,
    request: Request,
    response: Response,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> DonationSchema:
    if idempotency_key is None or not idempotency_key.strip():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Header Idempotency-Key là bắt buộc khi ghi nhận đóng góp tự nguyện.",
            details=[{"field": "Idempotency-Key", "message": "Vui lòng truyền header Idempotency-Key (8-100 ký tự)."}],
        )
    cleaned_key = idempotency_key.strip()
    if len(cleaned_key) < 8 or len(cleaned_key) > 100:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Header Idempotency-Key phải có độ dài từ 8 đến 100 ký tự.",
            details=[{"field": "Idempotency-Key", "message": "Độ dài hợp lệ từ 8 đến 100 ký tự."}],
        )
    normalized_idem_key = cleaned_key

    if current_user.role.code == "ACCOUNTANT" and payload.method != PaymentMethod.BANK_TRANSFER:
        raise AppAPIException(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="Kế toán chỉ được nhập giao dịch chuyển khoản ngân hàng (BANK_TRANSFER) cho quỹ đóng góp.",
        )

    if (payload.method == PaymentMethod.BANK_TRANSFER or current_user.role.code == "ACCOUNTANT") and not payload.note:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Bắt buộc nhập ghi chú khi đóng góp chuyển khoản hoặc do Kế toán ghi nhận (D-03, AC-41.1).",
            details=[{"field": "note", "message": "Thiếu ghi chú giao dịch."}],
        )

    replayed = _resolve_idempotent_donation(db, normalized_idem_key, payload, response)
    if replayed is not None:
        return replayed

    campaign = db.scalar(
        select(DonationCampaign)
        .where(DonationCampaign.id == payload.campaign_id)
        .with_for_update()
    )
    if not campaign:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy đợt vận động.",
            details=[{"field": "campaign_id", "message": f"Đợt vận động với ID {payload.campaign_id} không tồn tại."}],
        )

    if campaign.status == DonationCampaignStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="CAMPAIGN_CLOSED",
            message="Đợt vận động đã kết thúc, không thể tiếp nhận thêm khoản đóng góp.",
            details=[{"field": "campaign_id", "message": f"Đợt vận động '{campaign.code}' đang ở trạng thái CLOSED."}],
        )

    today_vn = datetime.now(timezone(timedelta(hours=7))).date()
    if campaign.end_date is not None and campaign.end_date < today_vn:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="CAMPAIGN_CLOSED",
            message="Đợt vận động đã quá hạn kết thúc, không thể tiếp nhận thêm khoản đóng góp.",
            details=[{"field": "campaign_id", "message": f"Đợt vận động '{campaign.code}' đã hết hạn vào ngày {campaign.end_date.isoformat()}."}],
        )

    household = db.get(Household, payload.household_id)
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy hộ gia đình.",
            details=[{"field": "household_id", "message": f"Hộ gia đình với ID {payload.household_id} không tồn tại."}],
        )
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message=f"Hộ gia đình '{household.household_code}' đã ngừng hoạt động (INACTIVE), không thể ghi nhận đóng góp.",
        )

    now = datetime.now(timezone.utc)
    voucher_no = generate_next_document_no(db, counter_code="DONATION", prefix="QT")

    donation = Donation(
        campaign_id=campaign.id,
        household_id=household.id,
        voucher_no=voucher_no,
        amount=Decimal(payload.amount),
        donated_at=payload.donated_at or now,
        method=payload.method.value,
        reference_no=payload.reference_no,
        collected_by=current_user.id,
        status=DonationStatus.VALID.value,
        note=payload.note,
        print_count=0,
        idempotency_key=normalized_idem_key,
        created_at=now,
    )
    db.add(donation)
    try:
        db.flush()
        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="CREATE_DONATION",
            entity_type="DONATION",
            entity_id=donation.id,
            old_value=None,
            new_value={
                "voucher_no": voucher_no,
                "campaign_id": campaign.id,
                "campaign_code": campaign.code,
                "household_id": household.id,
                "amount": payload.amount,
                "method": payload.method.value,
                "reference_no": payload.reference_no,
                "note": payload.note,
                "idempotency_key": normalized_idem_key,
            },
            reason=payload.note or f"Ghi nhận đóng góp tự nguyện đợt '{campaign.code}' cho hộ #{household.id}.",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        replayed = _resolve_idempotent_donation(db, normalized_idem_key, payload, response)
        if replayed is not None:
            return replayed
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message="Xung đột dữ liệu khi ghi nhận phiếu đóng góp, vui lòng thử lại.",
        ) from exc

    loaded = _load_donation_with_relations(db, donation.id)
    return DonationSchema.model_validate(loaded or donation)


# =====================================================================
# US-41: POST /donations/{id}/cancel — Hủy phiếu đóng góp (không xóa vật lý)
# =====================================================================
@router.post(
    "/donations/{id}/cancel",
    response_model=DonationSchema,
    status_code=status.HTTP_200_OK,
    summary="Hủy phiếu đóng góp",
    description="Hủy phiếu đóng góp ghi nhận sai (giữ nguyên số phiếu, không xóa vật lý) và ghi Audit Log (US-41). Phân quyền: ACCOUNTANT.",
    operation_id="cancelDonation",
)
def cancel_donation(
    id: int,
    payload: DonationCancel,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> DonationSchema:
    donation = db.scalar(
        select(Donation)
        .where(Donation.id == id)
        .with_for_update()
    )
    if not donation:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy phiếu đóng góp.",
            details=[{"field": "id", "message": f"Phiếu đóng góp với ID {id} không tồn tại."}],
        )

    if donation.status == DonationStatus.CANCELLED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_CANCELLED",
            message="Phiếu đóng góp này đã được hủy trước đó.",
            details=[{"field": "status", "message": f"Phiếu {donation.voucher_no} đã ở trạng thái CANCELLED."}],
        )

    old_value = {
        "voucher_no": donation.voucher_no,
        "campaign_id": donation.campaign_id,
        "household_id": donation.household_id,
        "amount": _to_vnd_int(donation.amount),
        "status": donation.status,
    }

    now = datetime.now(timezone.utc)
    donation.status = DonationStatus.CANCELLED.value
    donation.cancel_reason = payload.cancel_reason
    donation.cancelled_by = current_user.id
    donation.cancelled_at = now

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CANCEL_DONATION",
        entity_type="DONATION",
        entity_id=donation.id,
        old_value=old_value,
        new_value={
            "voucher_no": donation.voucher_no,
            "status": donation.status,
            "cancel_reason": donation.cancel_reason,
            "cancelled_by": current_user.id,
            "cancelled_at": now.isoformat(),
        },
        reason=payload.cancel_reason,
    )
    db.commit()

    loaded = _load_donation_with_relations(db, donation.id)
    return DonationSchema.model_validate(loaded or donation)


# =====================================================================
# US-41: GET /donations/{id}/receipt — In phiếu xác nhận đóng góp PDF (DOC-02)
# =====================================================================
@router.get(
    "/donations/{id}/receipt",
    status_code=status.HTTP_200_OK,
    summary="In phiếu xác nhận đóng góp quỹ tự nguyện (PDF)",
    description="Xuất file PDF phiếu xác nhận đóng góp tự nguyện theo DOC-02; từ lần in thứ 2 đóng dấu BẢN SAO. Phân quyền: TREASURER, ACCOUNTANT.",
    operation_id="getDonationReceipt",
)
def get_donation_receipt(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> Response:
    locked_donation = db.scalar(
        select(Donation).where(Donation.id == id).with_for_update()
    )
    if not locked_donation:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy phiếu đóng góp.",
        )

    if locked_donation.status == DonationStatus.CANCELLED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DONATION_CANCELLED",
            message=f"Phiếu đóng góp {locked_donation.voucher_no} đã bị hủy, không thể in biên nhận.",
        )

    next_print = int(locked_donation.print_count or 0) + 1
    locked_donation.print_count = next_print
    db.flush()

    loaded = _load_donation_with_relations(db, locked_donation.id)
    pdf_bytes = render_donation_receipt_pdf(loaded or locked_donation, print_count_override=next_print)
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="phieu-dong-gop-{locked_donation.voucher_no}.pdf"',
            "X-Receipt-Print-Count": str(next_print),
        },
    )
