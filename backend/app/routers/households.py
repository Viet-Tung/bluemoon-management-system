from datetime import date, datetime, timezone
import re
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.core.security import generate_secure_temporary_password, get_password_hash
from app.models.billing import HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.fee import FeeExemption, FeeType
from app.models.portal import ProfileChangeRequest
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.residency import TemporaryAbsence, TemporaryResidence
from app.models.user import AuditLog, Role, User
from app.models.utility import UtilitySubscription
from app.models.vehicle import Vehicle
from app.schemas.household import (
    Household as HouseholdSchema,
    HouseholdChangeHead,
    HouseholdCreate,
    HouseholdCreated,
    HouseholdDeactivate,
    HouseholdPage,
    HouseholdTransferRequest,
    HouseholdUpdate,
    ResidentAccount,
)
from app.services.validators import (
    check_duplicate_cccd,
    normalize_vietnamese_text,
    validate_d08_cccd,
)

router = APIRouter(tags=["Households"])


def build_household_schema(db: Session, household: Household) -> HouseholdSchema:
    """Tập hợp dữ liệu từ apartment_occupancies, apartments và residents để tạo HouseholdSchema hoàn chỉnh."""
    occupancy_stmt = (
        select(ApartmentOccupancy, Apartment)
        .join(Apartment, Apartment.id == ApartmentOccupancy.apartment_id)
        .where(
            ApartmentOccupancy.household_id == household.id,
            ApartmentOccupancy.end_date.is_(None),
        )
    )
    occ_row = db.execute(occupancy_stmt).first()
    apt_id = None
    apt_code = None
    apt_floor = None
    apt_area = None
    if occ_row:
        _occ, apt = occ_row
        apt_id = apt.id
        apt_code = apt.code
        apt_floor = apt.floor
        apt_area = float(apt.area_m2) if apt.area_m2 is not None else None

    head_stmt = (
        select(Resident)
        .where(
            Resident.household_id == household.id,
            Resident.is_head.is_(True),
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(["THUONG_TRU", "TAM_VANG"]),
        )
    )
    head_resident = db.scalar(head_stmt)
    head_id = head_resident.id if head_resident else None
    head_name = head_resident.full_name if head_resident else None
    head_phone = head_resident.phone if head_resident else None

    member_stmt = (
        select(func.count(Resident.id))
        .where(
            Resident.household_id == household.id,
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(["THUONG_TRU", "TAM_VANG"]),
        )
    )
    member_count = db.scalar(member_stmt) or 0

    return HouseholdSchema(
        id=household.id,
        household_code=household.household_code,
        status=household.status,
        contact_phone=household.contact_phone,
        contact_email=household.contact_email,
        note=household.note,
        apartment_id=apt_id,
        apartment_code=apt_code,
        floor=apt_floor,
        area_m2=apt_area,
        head_resident_id=head_id,
        head_name=head_name,
        head_phone=head_phone,
        member_count=member_count,
        created_at=household.created_at,
        updated_at=household.updated_at,
    )


def get_household_mandatory_debt(db: Session, household_id: int) -> int:
    """
    Tính tổng công nợ phí bắt buộc chưa tất toán (net_amount - credit_applied - paid_amount > 0).
    Không gộp khoản thu hộ tiện ích (TD-04).
    """
    rows = db.execute(
        select(InvoiceItem.net_amount, InvoiceItem.credit_applied, InvoiceItem.paid_amount)
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(FeeType, FeeType.id == InvoiceItem.fee_type_id)
        .where(
            Invoice.household_id == household_id,
            FeeType.is_pass_through.is_(False),
        )
    ).all()
    total = 0
    for net_amt, cred_amt, paid_amt in rows:
        outstanding = int(round(float(net_amt or 0) - float(cred_amt or 0) - float(paid_amt or 0)))
        if outstanding > 0:
            total += outstanding
    return total


def get_household_credit_balance(db: Session, household_id: int) -> int:
    """Tính số dư có hiện tại của hộ từ household_credit_ledger."""
    raw = db.scalar(
        select(func.coalesce(func.sum(HouseholdCreditLedger.amount), 0))
        .where(HouseholdCreditLedger.household_id == household_id)
    )
    return max(0, int(round(float(raw or 0))))


def _provision_resident_user(
    db: Session,
    household_id: int,
    household_code: str,
    full_name: str,
    email: Optional[str],
    phone: Optional[str],
) -> tuple[User, str]:
    """Tạo tài khoản Cư dân duy nhất cho hộ gia đình (D-12, AC-30.2)."""
    resident_role = db.scalar(select(Role).where(Role.code == "RESIDENT"))
    if not resident_role:
        resident_role = Role(code="RESIDENT", name="Cư dân")
        db.add(resident_role)
        db.flush()

    clean_code = re.sub(r"[^a-zA-Z0-9_.-]", "_", household_code.strip().lower())
    base_username = f"res_{clean_code}"
    username = base_username
    counter = 1
    while db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        username = f"{base_username}_{counter}"
        counter += 1

    temp_password = generate_secure_temporary_password(12)
    hashed_password = get_password_hash(temp_password)

    resident_user = User(
        username=username,
        password_hash=hashed_password,
        full_name=full_name,
        email=email,
        phone=phone,
        role_id=resident_role.id,
        household_id=household_id,
        is_active=True,
        must_change_password=True,
        failed_login_count=0,
    )
    db.add(resident_user)
    return resident_user, temp_password


def _close_household_dependencies(
    db: Session,
    household_id: int,
    end_date: date,
    reason: str,
    actor_id: int,
) -> None:
    """Đóng đồng bộ các thực thể phụ thuộc khi ngừng quản lý hoặc chuyển nhượng hộ cũ."""
    now = datetime.now(timezone.utc)

    # 1. Nhân khẩu đang cư trú -> DA_CHUYEN_DI (không xóa vật lý)
    active_residents = db.scalars(
        select(Resident).where(
            Resident.household_id == household_id,
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(["THUONG_TRU", "TAM_VANG"]),
        )
    ).all()
    res_ids = [r.id for r in active_residents]
    for r in active_residents:
        r.residence_status = "DA_CHUYEN_DI"
        r.is_head = False
        r.status_effective_date = end_date
        r.status_reason = reason

    # 2. Tài khoản Cư dân -> is_active = False
    resident_users = db.scalars(
        select(User).where(User.household_id == household_id, User.is_active.is_(True))
    ).all()
    for u in resident_users:
        u.is_active = False

    # 3. Phương tiện ACTIVE -> INACTIVE
    active_vehicles = db.scalars(
        select(Vehicle).where(Vehicle.household_id == household_id, Vehicle.status == "ACTIVE")
    ).all()
    for veh in active_vehicles:
        veh.status = "INACTIVE"
        veh.unregistered_date = max(end_date, veh.registered_date)

    # 4. Gói cước thu hộ tiện ích ACTIVE -> INACTIVE (CR-BE-04 / TD-04)
    active_subs = db.scalars(
        select(UtilitySubscription).where(
            UtilitySubscription.household_id == household_id,
            UtilitySubscription.status == "ACTIVE",
        )
    ).all()
    for sub in active_subs:
        sub.status = "INACTIVE"

    # 5. Tạm trú / Tạm vắng ACTIVE -> ENDED
    active_stays = db.scalars(
        select(TemporaryResidence).where(
            TemporaryResidence.household_id == household_id,
            TemporaryResidence.status == "ACTIVE",
        )
    ).all()
    for stay in active_stays:
        stay.status = "ENDED"

    if res_ids:
        active_absences = db.scalars(
            select(TemporaryAbsence).where(
                TemporaryAbsence.resident_id.in_(res_ids),
                TemporaryAbsence.status == "ACTIVE",
            )
        ).all()
        for ab in active_absences:
            ab.status = "ENDED"

    # 6. Miễn giảm PENDING/ACTIVE -> REVOKED
    open_exemptions = db.scalars(
        select(FeeExemption).where(
            FeeExemption.household_id == household_id,
            FeeExemption.status.in_(["PENDING", "ACTIVE"]),
        )
    ).all()
    for ex in open_exemptions:
        ex.status = "REVOKED"
        ex.revoked_by = actor_id
        ex.revoked_at = now
        ex.revoke_reason = reason

    # 7. Đề nghị chỉnh sửa PENDING -> REJECTED
    pending_reqs = db.scalars(
        select(ProfileChangeRequest).where(
            ProfileChangeRequest.household_id == household_id,
            ProfileChangeRequest.status == "PENDING",
        )
    ).all()
    for pr in pending_reqs:
        pr.status = "REJECTED"
        pr.reject_reason = reason
        pr.reviewed_by = actor_id
        pr.reviewed_at = now


@router.get(
    "",
    response_model=HouseholdPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách hộ gia đình",
    description="Tra cứu và lọc danh sách hộ gia đình theo mã hộ, tên chủ hộ, SĐT và trạng thái (US-01). Phân quyền: BQT, ACCOUNTANT.",
    operation_id="listHouseholds",
)
def list_households(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số lượng bản ghi mỗi trang (1-100)"),
    q: Optional[str] = Query(default=None, description="Tìm theo mã hộ, tên chủ hộ, SĐT"),
    status_param: Optional[str] = Query(default=None, alias="status", description="Lọc theo trạng thái (ACTIVE, INACTIVE)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> HouseholdPage:
    """Liệt kê danh sách hộ gia đình kèm phân trang và tìm kiếm theo OpenAPI spec."""
    query = select(Household)

    if status_param is not None:
        status_clean = status_param.strip().upper()
        if status_clean not in ("ACTIVE", "INACTIVE"):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái chỉ có thể là ACTIVE hoặc INACTIVE."
            )
        query = query.where(Household.status == status_clean)

    if q and q.strip():
        q_pattern = f"%{q.strip()}%"
        matching_residents_hh = (
            select(Resident.household_id)
            .where(
                Resident.is_deleted.is_(False),
                or_(
                    Resident.full_name.ilike(q_pattern),
                    Resident.phone.ilike(q_pattern),
                ),
            )
        )
        query = query.where(
            or_(
                Household.household_code.ilike(q_pattern),
                Household.contact_phone.ilike(q_pattern),
                Household.id.in_(matching_residents_hh),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items_stmt = query.order_by(Household.id.asc()).offset((page - 1) * page_size).limit(page_size)
    households = db.scalars(items_stmt).all()

    return HouseholdPage(
        page=page,
        page_size=page_size,
        total=total,
        items=[build_household_schema(db, h) for h in households],
    )


@router.post(
    "",
    response_model=HouseholdCreated,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo hộ gia đình mới",
    description="Tạo hộ gia đình mới, gán căn hộ, tạo chủ hộ và tự động sinh tài khoản cư dân (US-01, AC-01.2, AC-30.2, D-12). Phân quyền: BQT.",
    operation_id="createHousehold",
)
def create_household(
    req: HouseholdCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> HouseholdCreated:
    """Tạo hộ gia đình mới trong 1 giao dịch ACID nguyên tử."""
    existing_code = db.scalar(
        select(Household).where(func.lower(Household.household_code) == req.household_code.lower())
    )
    if existing_code:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_HOUSEHOLD_CODE",
            message=f"Mã hộ gia đình '{req.household_code}' đã tồn tại trên hệ thống."
        )

    apartment = db.scalar(select(Apartment).where(Apartment.id == req.apartment_id))
    if not apartment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy căn hộ có ID {req.apartment_id}."
        )
    if apartment.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Căn hộ '{apartment.code}' đang ở trạng thái INACTIVE, không thể gán hộ mới.",
        )

    active_occupancy = db.scalar(
        select(ApartmentOccupancy).where(
            ApartmentOccupancy.apartment_id == req.apartment_id,
            ApartmentOccupancy.end_date.is_(None),
        )
    )
    if active_occupancy:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="APARTMENT_OCCUPIED",
            message=f"Căn hộ '{apartment.code}' đang có hộ gia đình khác cư trú."
        )

    cccd_clean, no_cccd_reason_clean = validate_d08_cccd(
        req.head.date_of_birth, req.head.cccd, req.head.no_cccd_reason
    )
    check_duplicate_cccd(db, cccd_clean)

    new_household = Household(
        household_code=req.household_code,
        status="ACTIVE",
        contact_phone=req.contact_phone,
        contact_email=req.contact_email,
        note=req.note.strip() if req.note else None,
    )
    db.add(new_household)
    db.flush()

    db.add(
        ApartmentOccupancy(
            apartment_id=req.apartment_id,
            household_id=new_household.id,
            start_date=req.occupancy_start_date or date.today(),
            end_date=None,
        )
    )

    head_resident = Resident(
        household_id=new_household.id,
        full_name=req.head.full_name,
        date_of_birth=req.head.date_of_birth,
        gender=req.head.gender,
        cccd=cccd_clean,
        no_cccd_reason=no_cccd_reason_clean,
        permanent_address=req.head.permanent_address,
        phone=req.head.phone.strip() if req.head.phone else req.contact_phone,
        email=req.head.email.strip() if req.head.email else req.contact_email,
        relationship_to_head="CHỦ HỘ",
        is_head=True,
        residence_status="THUONG_TRU",
        status_effective_date=req.occupancy_start_date or date.today(),
        is_deleted=False,
    )
    db.add(head_resident)

    resident_user, temp_password = _provision_resident_user(
        db=db,
        household_id=new_household.id,
        household_code=new_household.household_code,
        full_name=head_resident.full_name,
        email=head_resident.email,
        phone=head_resident.phone,
    )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="CREATE_HOUSEHOLD",
            entity_type="HOUSEHOLD",
            entity_id=str(new_household.id),
            new_value={
                "household_code": new_household.household_code,
                "apartment_id": req.apartment_id,
                "head_name": head_resident.full_name,
            },
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc).lower()
        if "cccd" in err_msg:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_CCCD",
                message="Số CCCD/CMND đã tồn tại trên hệ thống.",
            ) from exc
        if "occupancy" in err_msg or "apartments" in err_msg:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="APARTMENT_OCCUPIED",
                message="Căn hộ đang có hộ gia đình khác cư trú.",
            ) from exc
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_HOUSEHOLD_CODE",
            message=f"Mã hộ gia đình '{req.household_code}' đã tồn tại trên hệ thống.",
        ) from exc

    db.refresh(new_household)
    base_household = build_household_schema(db, new_household)

    return HouseholdCreated(
        **base_household.model_dump(),
        resident_account=ResidentAccount(
            username=resident_user.username,
            temporary_password=temp_password,
        ),
    )


@router.get(
    "/{id:int}",
    response_model=HouseholdSchema,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết hộ gia đình",
    description="Xem thông tin chi tiết một hộ gia đình kèm thông tin căn hộ và chủ hộ (US-01). Phân quyền: BQT, ACCOUNTANT.",
    operation_id="getHousehold",
)
def get_household(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> HouseholdSchema:
    household = db.scalar(select(Household).where(Household.id == id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {id}."
        )
    return build_household_schema(db, household)


@router.patch(
    "/{id:int}",
    response_model=HouseholdSchema,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật thông tin liên hệ của hộ",
    description="Cập nhật thông tin liên hệ (SĐT, email, ghi chú) của hộ gia đình (US-02). Phân quyền: BQT.",
    operation_id="updateHousehold",
)
def update_household(
    id: int,
    req: HouseholdUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> HouseholdSchema:
    household = db.scalar(select(Household).where(Household.id == id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {id}."
        )

    old_val = {
        "contact_phone": household.contact_phone,
        "contact_email": household.contact_email,
        "note": household.note,
    }
    update_data = req.model_dump(exclude_unset=True)
    if "contact_phone" in update_data:
        household.contact_phone = req.contact_phone.strip() if req.contact_phone else None
    if "contact_email" in update_data:
        household.contact_email = req.contact_email.strip() if req.contact_email else None
    if "note" in update_data:
        household.note = req.note.strip() if req.note else None

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="UPDATE_HOUSEHOLD",
            entity_type="HOUSEHOLD",
            entity_id=str(household.id),
            old_value=old_val,
            new_value={
                "contact_phone": household.contact_phone,
                "contact_email": household.contact_email,
                "note": household.note,
            },
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )
    db.commit()
    db.refresh(household)
    return build_household_schema(db, household)


@router.post(
    "/{id:int}/deactivate",
    response_model=HouseholdSchema,
    status_code=status.HTTP_200_OK,
    summary="Ngừng quản lý hộ",
    description=(
        "Ngừng quản lý hộ (chuyển INACTIVE, đóng tài khoản Cư dân, xe, gói cước utility_subscriptions, "
        "miễn giảm & đề nghị đang mở). Nếu còn công nợ hoặc Số dư có mà chưa xác nhận, trả 409 DEBT_CONFIRMATION_REQUIRED (US-03). "
        "Phân quyền: BQT."
    ),
    operation_id="deactivateHousehold",
)
def deactivate_household(
    id: int,
    req: HouseholdDeactivate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> HouseholdSchema:
    household = db.scalar(select(Household).where(Household.id == id).with_for_update())
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {id}."
        )

    if household.status == "INACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_INACTIVE",
            message=f"Hộ gia đình '{household.household_code}' đã ở trạng thái ngừng quản lý (INACTIVE)."
        )

    mandatory_debt = get_household_mandatory_debt(db, household.id)
    credit_balance = get_household_credit_balance(db, household.id)

    if (mandatory_debt > 0 and not req.confirm_with_debt) or (credit_balance > 0 and not req.confirm_with_balance):
        details = []
        if mandatory_debt > 0 and not req.confirm_with_debt:
            details.append({
                "field": "confirm_with_debt",
                "message": f"Hộ còn công nợ phí bắt buộc {mandatory_debt:,} VNĐ chưa tất toán.",
            })
        if credit_balance > 0 and not req.confirm_with_balance:
            details.append({
                "field": "confirm_with_balance",
                "message": f"Hộ còn Số dư có {credit_balance:,} VNĐ chưa tất toán.",
            })
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DEBT_CONFIRMATION_REQUIRED",
            message=(
                f"Cần xác nhận ngừng quản lý khi hộ còn công nợ ({mandatory_debt:,} VNĐ) "
                f"hoặc Số dư có ({credit_balance:,} VNĐ)."
            ),
            details=details,
        )

    old_status = household.status
    household.status = "INACTIVE"
    today = date.today()
    clean_reason = req.reason.strip()

    active_occupancy = db.scalar(
        select(ApartmentOccupancy).where(
            ApartmentOccupancy.household_id == household.id,
            ApartmentOccupancy.end_date.is_(None),
        )
    )
    if active_occupancy:
        active_occupancy.end_date = max(today, active_occupancy.start_date)
        active_occupancy.end_reason = clean_reason

    _close_household_dependencies(
        db=db,
        household_id=household.id,
        end_date=today,
        reason=clean_reason,
        actor_id=current_user.id,
    )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="DEACTIVATE_HOUSEHOLD",
            entity_type="HOUSEHOLD",
            entity_id=str(household.id),
            old_value={"status": old_status},
            new_value={
                "status": "INACTIVE",
                "mandatory_debt": mandatory_debt,
                "credit_balance": credit_balance,
                "confirm_with_debt": req.confirm_with_debt,
                "confirm_with_balance": req.confirm_with_balance,
            },
            reason=clean_reason,
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )

    db.commit()
    db.refresh(household)
    return build_household_schema(db, household)


@router.post(
    "/{id:int}/transfer",
    response_model=HouseholdCreated,
    status_code=status.HTTP_200_OK,
    summary="Chuyển nhượng căn hộ từ hộ này sang hộ mới (1 bước nguyên tử)",
    description=(
        "Chuyển nhượng căn hộ sang hộ mới trong 1 transaction ACID (AC-02.3). "
        "Yêu cầu hộ cũ hết công nợ phí bắt buộc và Số dư có = 0 (`409 DEBT_NOT_SETTLED`); "
        "đóng hồ sơ cũ (kể cả `utility_subscriptions`) và tạo hộ mới + chủ hộ + tài khoản Cư dân. Phân quyền: BQT."
    ),
    operation_id="transferHousehold",
)
def transfer_household(
    id: int,
    req: HouseholdTransferRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> HouseholdCreated:
    """Chuyển nhượng căn hộ nguyên tử 1 bước (US-02, US-03, CR-BE-04)."""
    old_household = db.scalar(select(Household).where(Household.id == id).with_for_update())
    if not old_household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {id}."
        )

    if old_household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message="Hộ gia đình chuyển nhượng đã ngừng hoạt động (INACTIVE), không thể thực hiện chuyển nhượng."
        )

    old_occ_row = db.execute(
        select(ApartmentOccupancy, Apartment)
        .join(Apartment, Apartment.id == ApartmentOccupancy.apartment_id)
        .where(
            ApartmentOccupancy.household_id == old_household.id,
            ApartmentOccupancy.end_date.is_(None),
        )
    ).first()
    if not old_occ_row:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_HAS_NO_APARTMENT",
            message="Hộ gia đình hiện không cư trú tại căn hộ nào, không thể chuyển nhượng."
        )
    old_occupancy, apt = old_occ_row

    if req.effective_date < old_occupancy.start_date:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Ngày hiệu lực chuyển nhượng ({req.effective_date}) không được trước ngày bắt đầu cư trú của hộ cũ ({old_occupancy.start_date})."
        )

    mandatory_debt = get_household_mandatory_debt(db, old_household.id)
    credit_balance = get_household_credit_balance(db, old_household.id)
    if mandatory_debt > 0 or credit_balance > 0:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DEBT_NOT_SETTLED",
            message=(
                f"Hộ cũ còn công nợ bắt buộc ({mandatory_debt:,} VNĐ) hoặc Số dư có ({credit_balance:,} VNĐ) chưa tất toán về 0."
            ),
            details=[{
                "field": "id",
                "message": f"Công nợ hiện tại: {mandatory_debt:,} VNĐ; Số dư có: {credit_balance:,} VNĐ.",
            }],
        )

    new_hh_data = req.new_household
    dup_hh = db.scalar(
        select(Household).where(func.lower(Household.household_code) == new_hh_data.household_code.lower())
    )
    if dup_hh is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_HOUSEHOLD_CODE",
            message=f"Mã hộ gia đình '{new_hh_data.household_code}' đã tồn tại trên hệ thống.",
        )

    cccd_clean, no_cccd_reason_clean = validate_d08_cccd(
        new_hh_data.head.date_of_birth,
        new_hh_data.head.cccd,
        new_hh_data.head.no_cccd_reason,
    )
    check_duplicate_cccd(db, cccd_clean)

    # 1. Đóng hộ cũ, occupancy cũ & toàn bộ dependencies (bao gồm utility_subscriptions)
    transfer_reason = (
        req.reason.strip()
        if req.reason and req.reason.strip()
        else f"Chuyển nhượng căn hộ {apt.code} sang hộ {new_hh_data.household_code}"
    )
    old_household.status = "INACTIVE"
    old_occupancy.end_date = req.effective_date
    old_occupancy.end_reason = transfer_reason

    _close_household_dependencies(
        db=db,
        household_id=old_household.id,
        end_date=req.effective_date,
        reason=transfer_reason,
        actor_id=current_user.id,
    )
    db.flush()

    # 2. Tạo hộ mới, occupancy mới, chủ hộ mới và tài khoản Cư dân mới
    new_household = Household(
        household_code=new_hh_data.household_code,
        status="ACTIVE",
        contact_phone=new_hh_data.contact_phone,
        contact_email=new_hh_data.contact_email,
        note=new_hh_data.note.strip() if new_hh_data.note else None,
    )
    db.add(new_household)
    db.flush()

    db.add(
        ApartmentOccupancy(
            apartment_id=apt.id,
            household_id=new_household.id,
            start_date=req.effective_date,
            end_date=None,
        )
    )

    new_head = Resident(
        household_id=new_household.id,
        full_name=new_hh_data.head.full_name,
        date_of_birth=new_hh_data.head.date_of_birth,
        gender=new_hh_data.head.gender,
        cccd=cccd_clean,
        no_cccd_reason=no_cccd_reason_clean,
        permanent_address=new_hh_data.head.permanent_address,
        phone=new_hh_data.head.phone.strip() if new_hh_data.head.phone else new_hh_data.contact_phone,
        email=new_hh_data.head.email.strip() if new_hh_data.head.email else new_hh_data.contact_email,
        relationship_to_head="CHỦ HỘ",
        is_head=True,
        residence_status="THUONG_TRU",
        status_effective_date=req.effective_date,
        status_reason=transfer_reason,
        is_deleted=False,
    )
    db.add(new_head)

    resident_user, temp_password = _provision_resident_user(
        db=db,
        household_id=new_household.id,
        household_code=new_household.household_code,
        full_name=new_head.full_name,
        email=new_head.email,
        phone=new_head.phone,
    )

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRANSFER_APARTMENT",
            entity_type="HOUSEHOLD",
            entity_id=str(old_household.id),
            old_value={
                "household_id": old_household.id,
                "household_code": old_household.household_code,
                "apartment_id": apt.id,
                "apartment_code": apt.code,
            },
            new_value={
                "household_id": new_household.id,
                "household_code": new_household.household_code,
                "apartment_id": apt.id,
                "apartment_code": apt.code,
                "effective_date": req.effective_date.isoformat(),
            },
            reason=transfer_reason,
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc).lower()
        if "cccd" in err_msg:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_CCCD",
                message="Số CCCD/CMND đã tồn tại trên hệ thống.",
            ) from exc
        if "occupancy" in err_msg or "apartments" in err_msg:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="APARTMENT_OCCUPIED",
                message="Căn hộ đang có hộ gia đình khác cư trú.",
            ) from exc
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_HOUSEHOLD_CODE",
            message=f"Mã hộ gia đình '{new_hh_data.household_code}' đã tồn tại trên hệ thống.",
        ) from exc

    db.refresh(new_household)
    base_household = build_household_schema(db, new_household)
    return HouseholdCreated(
        **base_household.model_dump(),
        resident_account=ResidentAccount(
            username=resident_user.username,
            temporary_password=temp_password,
        ),
    )


@router.put(
    "/{id:int}/head",
    response_model=HouseholdSchema,
    status_code=status.HTTP_200_OK,
    summary="Đổi chủ hộ",
    description=(
        "Hạ chủ hộ cũ và nâng nhân khẩu thường trú khác trong hộ làm chủ hộ mới trong cùng giao dịch, "
        "giữ nguyên công nợ và Số dư có (AC-02.2, D-06, D-12). Phân quyền: BQT."
    ),
    operation_id="changeHouseholdHead",
)
def change_household_head(
    id: int,
    req: HouseholdChangeHead,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> HouseholdSchema:
    """Thay đổi chủ hộ đại diện của hộ gia đình (không chặn công nợ theo AC-02.2)."""
    household = db.scalar(select(Household).where(Household.id == id).with_for_update())
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {id}."
        )

    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message="Hộ gia đình đã ngừng hoạt động (INACTIVE), không thể thay đổi chủ hộ."
        )

    active_members = db.scalars(
        select(Resident).where(
            Resident.household_id == household.id,
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(["THUONG_TRU", "TAM_VANG"]),
        )
    ).all()
    if len(active_members) < 2:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_HEAD_CANDIDATE",
            message="Hộ gia đình cần tối thiểu 2 nhân khẩu đang cư trú để thực hiện đổi chủ hộ (AC-02.2)."
        )

    new_head = db.scalar(
        select(Resident).where(
            Resident.id == req.new_head_resident_id,
            Resident.household_id == household.id,
            Resident.is_deleted.is_(False),
        )
    )
    if not new_head:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy nhân khẩu có ID {req.new_head_resident_id} thuộc hộ gia đình này."
        )

    if new_head.residence_status not in ("THUONG_TRU", "TAM_VANG") or new_head.is_head:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_HEAD_CANDIDATE",
            message=f"Nhân khẩu '{new_head.full_name}' không đủ điều kiện hoặc đã là chủ hộ hiện tại."
        )

    existing_heads = [m for m in active_members if m.is_head]
    old_head_info = None
    for h in existing_heads:
        if old_head_info is None:
            old_head_info = {"head_resident_id": h.id, "head_name": h.full_name}
        h.is_head = False
        if h.relationship_to_head == "CHỦ HỘ":
            h.relationship_to_head = "THÀNH VIÊN"

    db.flush()

    new_head.is_head = True
    new_head.relationship_to_head = "CHỦ HỘ"
    new_head.status_effective_date = req.effective_date
    if req.reason:
        new_head.status_reason = req.reason.strip()

    if req.member_relationship_updates:
        members_by_id = {m.id: m for m in active_members}
        for rel_upd in req.member_relationship_updates:
            target_member = members_by_id.get(rel_upd.resident_id)
            if target_member and target_member.id != new_head.id:
                if normalize_vietnamese_text(rel_upd.relationship_to_head) == "chu ho":
                    raise AppAPIException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="VALIDATION_ERROR",
                        message="Không thể gán quan hệ 'CHỦ HỘ' cho thành viên khác.",
                    )
                target_member.relationship_to_head = rel_upd.relationship_to_head

    resident_user = db.scalar(select(User).where(User.household_id == household.id))
    if resident_user:
        resident_user.full_name = new_head.full_name
        if new_head.email:
            resident_user.email = new_head.email
        if new_head.phone:
            resident_user.phone = new_head.phone

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="CHANGE_HEAD",
            entity_type="HOUSEHOLD",
            entity_id=str(household.id),
            old_value=old_head_info,
            new_value={
                "head_resident_id": new_head.id,
                "head_name": new_head.full_name,
                "effective_date": req.effective_date.isoformat(),
            },
            reason=req.reason.strip() if req.reason else f"Thay đổi chủ hộ sang {new_head.full_name}.",
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )

    db.commit()
    db.refresh(household)
    return build_household_schema(db, household)
