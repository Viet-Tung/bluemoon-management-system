from datetime import date
from typing import Any, List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.property import Household, Resident
from app.models.residency import ResidencyEvent, TemporaryAbsence, TemporaryResidence
from app.models.user import AuditLog, User
from app.schemas.residency import (
    ResidencyEvent as ResidencyEventSchema,
    ResidencyEventCreate,
    ResidencyEventCreateType,
    ResidencyEventPage,
)
from app.schemas.resident import (
    ResidentCreate,
    ResidentPage,
    ResidentResponse,
    ResidentUpdate,
)
from app.services.validators import (
    calculate_age,
    check_duplicate_cccd,
    clean_optional_str,
    validate_d08_cccd,
)

router = APIRouter(tags=["Residents"])


def _validate_dob(dob: date) -> None:
    if dob > date.today():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày sinh không được lớn hơn ngày hiện tại.",
            details=[{"field": "date_of_birth", "message": "Ngày sinh không hợp lệ (nằm ở tương lai)."}],
        )


def _clean_full_name(full_name: str) -> str:
    cleaned = full_name.strip()
    if not cleaned:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Họ và tên không được để trống hoặc chỉ chứa khoảng trắng.",
            details=[{"field": "full_name", "message": "Không được chỉ chứa khoảng trắng."}],
        )
    return cleaned


def _create_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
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
            entity_type="RESIDENT",
            entity_id=str(entity_id),
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )


# =====================================================================
# US-06: GET /households/{id}/residents — Danh sách nhân khẩu trong hộ
# =====================================================================
@router.get(
    "/households/{id:int}/residents",
    response_model=ResidentPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách nhân khẩu trong hộ",
    description="Lấy danh sách nhân khẩu trong một hộ gia đình (US-06). Phân quyền: BQT.",
    operation_id="listResidents",
)
def list_household_residents(
    id: int,
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    residence_status: Optional[str] = Query(default=None, description="Lọc theo trạng thái cư trú"),
    include_deleted: bool = Query(default=False, description="Bao gồm cả nhân khẩu đã xóa logic (chỉ BQT)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ResidentPage:
    household_id = id
    # 1. Kiểm tra hộ gia đình tồn tại
    household = db.scalar(select(Household).where(Household.id == household_id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {household_id}.",
        )

    # 2. Xây dựng truy vấn
    query = select(Resident).where(Resident.household_id == household_id)

    # Chỉ BQT mới được xem bản ghi đã xóa nếu include_deleted=True
    if not include_deleted or current_user.role.code != "BQT":
        query = query.where(Resident.is_deleted.is_(False))

    if residence_status:
        status_clean = residence_status.strip().upper()
        query = query.where(Resident.residence_status == status_clean)

    # 3. Đếm tổng số bản ghi
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    # 4. Phân trang: Chủ hộ lên đầu, sau đó sắp xếp theo ID tăng dần
    residents = db.scalars(
        query.order_by(Resident.is_head.desc(), Resident.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ResidentPage(
        items=[ResidentResponse.model_validate(r) for r in residents],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-05: POST /households/{id}/residents — Thêm nhân khẩu mới
# =====================================================================
@router.post(
    "/households/{id:int}/residents",
    response_model=ResidentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Thêm nhân khẩu mới",
    description="Thêm mới một nhân khẩu vào hộ gia đình (US-05, D-08). Phân quyền: BQT.",
    operation_id="createResident",
)
def create_resident(
    id: int,
    req: ResidentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ResidentResponse:
    household_id = id
    # 1. Kiểm tra hộ gia đình tồn tại và đang ACTIVE
    household = db.scalar(select(Household).where(Household.id == household_id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {household_id}.",
        )
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message=f"Hộ gia đình '{household.household_code}' đã ngừng hoạt động (INACTIVE), không thể thêm nhân khẩu.",
        )

    full_name_clean = _clean_full_name(req.full_name)
    _validate_dob(req.date_of_birth)

    # 2. Kiểm chuẩn CCCD theo D-08 (>=14 tuổi bắt buộc CCCD; <14 tuổi cho phép kèm no_cccd_reason)
    cccd_clean, no_cccd_reason_clean = validate_d08_cccd(
        req.date_of_birth,
        req.cccd,
        req.no_cccd_reason,
    )
    check_duplicate_cccd(db, cccd_clean)

    # 3. Kiểm tra tùy chọn arrival_event (AC-07.1)
    arrival_effective_date = date.today()
    arrival_reason: Optional[str] = None
    if req.arrival_event is not None:
        if req.arrival_event.event_type not in (
            ResidencyEventCreateType.CHUYEN_DEN,
            ResidencyEventCreateType.SINH,
        ):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Biến động kèm theo khi tạo nhân khẩu mới chỉ chấp nhận CHUYEN_DEN hoặc SINH.",
                details=[{"field": "arrival_event.event_type", "message": "Chỉ chấp nhận CHUYEN_DEN hoặc SINH."}],
            )
        if req.arrival_event.effective_date < req.date_of_birth:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Ngày hiệu lực biến động không được nhỏ hơn ngày sinh của nhân khẩu.",
                details=[{"field": "arrival_event.effective_date", "message": "Ngày hiệu lực phải >= ngày sinh."}],
            )
        arrival_effective_date = req.arrival_event.effective_date
        arrival_reason = req.arrival_event.reason

    # 4. Kiểm tra ràng buộc Chủ hộ duy nhất (AC-05.1, khớp ux_residents_one_head trong 01_schema.sql)
    if req.is_head:
        existing_head = db.scalar(
            select(Resident).where(
                Resident.household_id == household_id,
                Resident.is_head.is_(True),
                Resident.is_deleted.is_(False),
                Resident.residence_status.in_(("THUONG_TRU", "TAM_VANG")),
            )
        )
        if existing_head:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="HEAD_ALREADY_EXISTS",
                message=f"Hộ gia đình đã có chủ hộ đang hoạt động là '{existing_head.full_name}'. Vui lòng sử dụng chức năng đổi chủ hộ nếu muốn thay thế.",
            )

    rel = req.relationship_to_head.strip() if req.relationship_to_head and req.relationship_to_head.strip() else (
        "CHỦ HỘ" if req.is_head else "THÀNH VIÊN"
    )

    new_resident = Resident(
        household_id=household_id,
        full_name=full_name_clean,
        date_of_birth=req.date_of_birth,
        gender=req.gender.strip().upper(),
        cccd=cccd_clean,
        no_cccd_reason=no_cccd_reason_clean,
        phone=clean_optional_str(req.phone),
        email=clean_optional_str(req.email),
        permanent_address=req.permanent_address,
        relationship_to_head=rel,
        is_head=req.is_head,
        residence_status="THUONG_TRU",
        status_effective_date=arrival_effective_date,
        status_reason=arrival_reason,
        is_deleted=False,
    )
    db.add(new_resident)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        err_msg = str(exc).lower()
        if "one_head" in err_msg or req.is_head:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="HEAD_ALREADY_EXISTS",
                message="Hộ gia đình đã có chủ hộ đang hoạt động.",
            ) from exc
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_CCCD",
            message=f"Số CCCD/CMND '{cccd_clean}' đã tồn tại trên hệ thống.",
        ) from exc

    if req.arrival_event is not None:
        db.add(
            ResidencyEvent(
                resident_id=new_resident.id,
                temporary_residence_id=None,
                event_type=req.arrival_event.event_type.value,
                effective_date=req.arrival_event.effective_date,
                reason=req.arrival_event.reason,
                created_by=current_user.id,
            )
        )

    # 5. Ghi Audit Log (US-32)
    _create_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_RESIDENT",
        entity_id=new_resident.id,
        old_value=None,
        new_value={
            "id": new_resident.id,
            "household_id": household_id,
            "full_name": new_resident.full_name,
            "date_of_birth": new_resident.date_of_birth.isoformat(),
            "gender": new_resident.gender,
            "cccd": new_resident.cccd,
            "no_cccd_reason": new_resident.no_cccd_reason,
            "permanent_address": new_resident.permanent_address,
            "is_head": new_resident.is_head,
        },
        reason=f"Thêm nhân khẩu '{new_resident.full_name}' vào hộ ID {household_id}.",
    )
    db.commit()
    db.refresh(new_resident)

    return ResidentResponse.model_validate(new_resident)


# =====================================================================
# US-06: GET /residents/{id} — Chi tiết nhân khẩu
# =====================================================================
@router.get(
    "/residents/{id:int}",
    response_model=ResidentResponse,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết nhân khẩu",
    description="Tra cứu thông tin chi tiết một nhân khẩu (US-06). Phân quyền: BQT.",
    operation_id="getResident",
)
def get_resident(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT")),
) -> ResidentResponse:
    resident_id = id
    resident = db.scalar(
        select(Resident).where(
            Resident.id == resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {resident_id}.",
        )

    return ResidentResponse.model_validate(resident)


# =====================================================================
# US-06: PATCH /residents/{id} — Cập nhật nhân khẩu
# =====================================================================
@router.patch(
    "/residents/{id:int}",
    response_model=ResidentResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật nhân khẩu",
    description="Cập nhật thông tin nhân khẩu (US-06). Phân quyền: BQT.",
    operation_id="updateResident",
)
def update_resident(
    id: int,
    req: ResidentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ResidentResponse:
    resident_id = id
    resident = db.scalar(
        select(Resident).where(
            Resident.id == resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {resident_id}.",
        )

    fields_set = req.model_fields_set

    new_full_name = None
    if "full_name" in fields_set and req.full_name is not None:
        new_full_name = _clean_full_name(req.full_name)

    target_dob = req.date_of_birth if ("date_of_birth" in fields_set and req.date_of_birth is not None) else resident.date_of_birth
    if "date_of_birth" in fields_set and req.date_of_birth is not None:
        _validate_dob(req.date_of_birth)

    target_cccd = req.cccd if "cccd" in fields_set else resident.cccd
    target_reason = req.no_cccd_reason if "no_cccd_reason" in fields_set else resident.no_cccd_reason

    # Kiểm tra tuổi & CCCD / no_cccd_reason theo D-08 khi cập nhật ngày sinh, CCCD hoặc lý do chưa có CCCD
    if "date_of_birth" in fields_set or "cccd" in fields_set or "no_cccd_reason" in fields_set:
        target_cccd_clean, target_reason_clean = validate_d08_cccd(target_dob, target_cccd, target_reason)
    else:
        target_cccd_clean = target_cccd
        target_reason_clean = target_reason

    # Kiểm tra trùng CCCD nếu có thay đổi CCCD
    if target_cccd_clean and target_cccd_clean != resident.cccd:
        check_duplicate_cccd(db, target_cccd_clean, exclude_resident_id=resident.id)

    old_val = {
        "full_name": resident.full_name,
        "date_of_birth": resident.date_of_birth.isoformat() if resident.date_of_birth else None,
        "gender": resident.gender,
        "cccd": resident.cccd,
        "no_cccd_reason": resident.no_cccd_reason,
        "phone": resident.phone,
        "email": resident.email,
        "permanent_address": resident.permanent_address,
        "relationship_to_head": resident.relationship_to_head,
    }

    if new_full_name is not None:
        resident.full_name = new_full_name
    if "date_of_birth" in fields_set and req.date_of_birth is not None:
        resident.date_of_birth = req.date_of_birth
    if "gender" in fields_set and req.gender is not None:
        resident.gender = req.gender.strip().upper()
    if "cccd" in fields_set:
        resident.cccd = target_cccd_clean
    if "no_cccd_reason" in fields_set:
        resident.no_cccd_reason = target_reason_clean
    if "phone" in fields_set:
        resident.phone = clean_optional_str(req.phone)
    if "email" in fields_set:
        resident.email = clean_optional_str(req.email)
    if "permanent_address" in fields_set:
        resident.permanent_address = clean_optional_str(req.permanent_address)
    if "relationship_to_head" in fields_set:
        resident.relationship_to_head = clean_optional_str(req.relationship_to_head)

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_CCCD",
            message=f"Số CCCD/CMND '{target_cccd_clean}' đã tồn tại trên hệ thống.",
        ) from exc

    # Ghi Audit Log (US-32)
    _create_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="UPDATE_RESIDENT",
        entity_id=resident.id,
        old_value=old_val,
        new_value={
            "full_name": resident.full_name,
            "date_of_birth": resident.date_of_birth.isoformat() if resident.date_of_birth else None,
            "gender": resident.gender,
            "cccd": resident.cccd,
            "phone": resident.phone,
            "email": resident.email,
            "relationship_to_head": resident.relationship_to_head,
        },
        reason=f"Cập nhật thông tin nhân khẩu '{resident.full_name}'.",
    )
    db.commit()
    db.refresh(resident)

    return ResidentResponse.model_validate(resident)


# =====================================================================
# US-06: DELETE /residents/{id} — Xóa logic nhân khẩu
# =====================================================================
@router.delete(
    "/residents/{id:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Xóa logic nhân khẩu",
    description="Xóa mềm nhân khẩu khỏi hệ thống (US-06, AC-06.1). Chặn xóa nếu là chủ hộ của hộ đang hoạt động. Phân quyền: BQT.",
    operation_id="deleteResident",
)
def delete_resident(
    id: int,
    request: Request,
    reason: Optional[str] = Query(default=None, description="Lý do xóa (lưu vào delete_reason)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
):
    resident_id = id
    if reason is not None and not reason.strip():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Lý do xóa không được chỉ chứa khoảng trắng.",
            details=[{"field": "reason", "message": "Lý do xóa không hợp lệ."}],
        )

    resident = db.scalar(
        select(Resident).where(
            Resident.id == resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {resident_id}.",
        )

    # AC-06.1: Chặn xóa Chủ hộ khi hộ vẫn đang hoạt động
    if resident.is_head:
        household = db.scalar(select(Household).where(Household.id == resident.household_id))
        if household and household.status == "ACTIVE":
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="CANNOT_DELETE_HEAD",
                message=f"Không thể xóa nhân khẩu '{resident.full_name}' vì đang là Chủ hộ của một hộ gia đình đang hoạt động. Vui lòng chỉ định Chủ hộ mới trước khi xóa.",
            )

    clean_reason = reason.strip() if reason is not None else "Xóa logic bởi quản trị viên"

    # Xóa logic (Soft delete)
    resident.is_deleted = True
    resident.deleted_at = func.now()
    resident.deleted_by = current_user.id
    resident.delete_reason = clean_reason

    # Ghi Audit Log (US-32)
    _create_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="DELETE_RESIDENT",
        entity_id=resident.id,
        old_value={
            "id": resident.id,
            "household_id": resident.household_id,
            "full_name": resident.full_name,
            "is_head": resident.is_head,
            "cccd": resident.cccd,
        },
        new_value={"is_deleted": True},
        reason=clean_reason if reason is not None else f"Xóa logic nhân khẩu '{resident.full_name}' khỏi hộ ID {resident.household_id}.",
    )
    db.commit()

    return None


# =====================================================================
# US-11: GET /residents/{id}/events — Lịch sử biến động nhân khẩu
# =====================================================================
@router.get(
    "/residents/{id:int}/events",
    response_model=ResidencyEventPage,
    status_code=status.HTTP_200_OK,
    summary="Lịch sử biến động của nhân khẩu",
    description="Tra cứu danh sách các biến động cư trú của một nhân khẩu (US-10, US-11). Phân quyền: BQT.",
    operation_id="listResidencyEvents",
)
def list_residency_events(
    id: int,
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT")),
) -> ResidencyEventPage:
    resident_id = id
    resident = db.scalar(
        select(Resident).where(
            Resident.id == resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {resident_id}.",
        )

    query = select(ResidencyEvent).where(ResidencyEvent.resident_id == resident_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    events = db.scalars(
        query.options(
            joinedload(ResidencyEvent.resident),
            joinedload(ResidencyEvent.temporary_residence),
            joinedload(ResidencyEvent.creator),
        )
        .order_by(ResidencyEvent.effective_date.desc(), ResidencyEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ResidencyEventPage(
        items=[ResidencyEventSchema.model_validate(ev) for ev in events],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-07: POST /residents/{id}/events — Ghi nhận biến động nhân khẩu
# =====================================================================
_EVENT_TO_RESIDENCE_STATUS = {
    ResidencyEventCreateType.CHUYEN_DEN: "THUONG_TRU",
    ResidencyEventCreateType.SINH: "THUONG_TRU",
    ResidencyEventCreateType.CHUYEN_DI: "DA_CHUYEN_DI",
    ResidencyEventCreateType.QUA_DOI: "DA_QUA_DOI",
}


@router.post(
    "/residents/{id:int}/events",
    response_model=ResidencyEventSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận biến động nhân khẩu (đến, đi, sinh, mất)",
    description=(
        "Ghi nhận biến động cư trú cho nhân khẩu thường trú và cập nhật trạng thái cư trú tương ứng (US-07, AC-07.1). "
        "Biến động TAM_TRU, TAM_VANG và TRO_VE được sinh tự động qua các endpoint tạm trú, tạm vắng. Phân quyền: BQT."
    ),
    operation_id="createResidencyEvent",
)
def create_residency_event(
    id: int,
    req: ResidencyEventCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ResidencyEventSchema:
    resident_id = id
    resident = db.scalar(
        select(Resident).where(
            Resident.id == resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {resident_id}.",
        )

    household = db.scalar(select(Household).where(Household.id == resident.household_id))
    if not household or household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message="Hộ gia đình đã ngừng hoạt động (INACTIVE), không thể ghi nhận biến động cư trú.",
        )

    if resident.residence_status == "DA_QUA_DOI":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_RESIDENT_STATUS",
            message=f"Nhân khẩu '{resident.full_name}' đã qua đời (DA_QUA_DOI), không thể ghi nhận biến động khác.",
        )

    if req.event_type == ResidencyEventCreateType.CHUYEN_DI and resident.residence_status == "DA_CHUYEN_DI":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_RESIDENT_STATUS",
            message=f"Nhân khẩu '{resident.full_name}' đã ở trạng thái DA_CHUYEN_DI.",
        )

    if req.event_type in (ResidencyEventCreateType.CHUYEN_DI, ResidencyEventCreateType.QUA_DOI) and resident.is_head:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HEAD_CANNOT_LEAVE",
            message=(
                f"Không thể ghi nhận biến động '{req.event_type.value}' cho '{resident.full_name}' "
                "vì đang là Chủ hộ của hộ gia đình đang hoạt động. Vui lòng thực hiện Đổi chủ hộ trước."
            ),
        )

    # Ngày hiệu lực biến động không được nhỏ hơn ngày sinh của nhân khẩu
    if resident.date_of_birth and req.effective_date < resident.date_of_birth:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày hiệu lực biến động không được nhỏ hơn ngày sinh của nhân khẩu.",
            details=[
                {
                    "field": "effective_date",
                    "message": f"Ngày hiệu lực phải >= ngày sinh ({resident.date_of_birth.isoformat()}).",
                }
            ],
        )

    old_val = {
        "residence_status": resident.residence_status,
        "status_effective_date": resident.status_effective_date.isoformat() if resident.status_effective_date else None,
        "status_reason": resident.status_reason,
        "is_head": resident.is_head,
    }

    new_status = _EVENT_TO_RESIDENCE_STATUS[req.event_type]

    # Đóng các bản ghi tạm vắng đang ACTIVE để không tồn đọng trạng thái mâu thuẫn
    active_absences = db.scalars(
        select(TemporaryAbsence).where(
            TemporaryAbsence.resident_id == resident.id,
            TemporaryAbsence.status == "ACTIVE",
        )
    ).all()

    # Nếu nhân khẩu chuyển về trạng thái THUONG_TRU nhưng hộ đã có chủ hộ hoạt động khác,
    # hạ cờ is_head để đảm bảo ràng buộc ux_residents_one_head (AC-05.1).
    if new_status == "THUONG_TRU" and resident.is_head:
        other_active_head = db.scalar(
            select(Resident).where(
                Resident.household_id == resident.household_id,
                Resident.id != resident.id,
                Resident.is_head.is_(True),
                Resident.is_deleted.is_(False),
                Resident.residence_status.in_(("THUONG_TRU", "TAM_VANG")),
            )
        )
        if other_active_head:
            resident.is_head = False

    for absence in active_absences:
        absence.status = "ENDED"

    # Cập nhật trạng thái cư trú của nhân khẩu (AC-07.1: không xóa vật lý)
    resident.residence_status = new_status
    resident.status_effective_date = req.effective_date
    resident.status_reason = req.reason

    event = ResidencyEvent(
        resident_id=resident.id,
        temporary_residence_id=None,
        event_type=req.event_type.value,
        effective_date=req.effective_date,
        reason=req.reason,
        created_by=current_user.id,
    )
    db.add(event)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HEAD_ALREADY_EXISTS",
            message="Xung đột ràng buộc chủ hộ đang hoạt động khi cập nhật biến động cư trú.",
        ) from exc

    _create_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_RESIDENCY_EVENT",
        entity_id=resident.id,
        old_value=old_val,
        new_value={
            "event_id": event.id,
            "event_type": event.event_type,
            "effective_date": event.effective_date.isoformat(),
            "reason": event.reason,
            "residence_status": resident.residence_status,
            "is_head": resident.is_head,
        },
        reason=req.reason or f"Ghi nhận biến động {event.event_type} cho nhân khẩu '{resident.full_name}'.",
    )
    db.commit()

    event_loaded = db.scalar(
        select(ResidencyEvent)
        .options(joinedload(ResidencyEvent.resident), joinedload(ResidencyEvent.creator))
        .where(ResidencyEvent.id == event.id)
    )
    return ResidencyEventSchema.model_validate(event_loaded)


# =====================================================================
# US-10: GET /households/{id}/events — Lịch sử biến động cư trú của cả hộ
# =====================================================================
@router.get(
    "/households/{id:int}/events",
    response_model=ResidencyEventPage,
    status_code=status.HTTP_200_OK,
    summary="Lịch sử biến động cư trú của cả hộ",
    description=(
        "Tổng hợp lịch sử biến động nhân khẩu thuộc hộ theo thời gian gồm loại biến động, ngày hiệu lực, "
        "lý do và người ghi nhận (AC-10.1). Phân quyền: BQT."
    ),
    operation_id="listHouseholdResidencyEvents",
)
def list_household_residency_events(
    id: int,
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT")),
) -> ResidencyEventPage:
    household_id = id
    household = db.scalar(select(Household).where(Household.id == household_id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {household_id}.",
        )

    query = (
        select(ResidencyEvent)
        .outerjoin(Resident, Resident.id == ResidencyEvent.resident_id)
        .outerjoin(TemporaryResidence, TemporaryResidence.id == ResidencyEvent.temporary_residence_id)
        .where(
            or_(
                Resident.household_id == household_id,
                TemporaryResidence.household_id == household_id,
            )
        )
    )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    events = db.scalars(
        query.options(
            joinedload(ResidencyEvent.resident),
            joinedload(ResidencyEvent.temporary_residence),
            joinedload(ResidencyEvent.creator),
        )
        .order_by(ResidencyEvent.effective_date.desc(), ResidencyEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return ResidencyEventPage(
        items=[ResidencyEventSchema.model_validate(ev) for ev in events],
        page=page,
        page_size=page_size,
        total=total,
    )
