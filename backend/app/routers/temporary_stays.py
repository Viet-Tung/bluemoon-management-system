from datetime import date, timedelta
from typing import Any, List, Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.residency import ResidencyEvent, TemporaryAbsence, TemporaryResidence
from app.models.user import AuditLog, User
from app.schemas.residency import (
    ExpiringStay,
    ExpiringStayType,
    TemporaryAbsence as TemporaryAbsenceSchema,
    TemporaryAbsenceCreate,
    TemporaryAbsencePage,
    TemporaryAbsenceReturn,
    TemporaryAbsenceStatus,
    TemporaryStay as TemporaryStaySchema,
    TemporaryStayCreate,
    TemporaryStayPage,
    TemporaryStayStatus,
)

router = APIRouter(tags=["Temporary stays"])

_EXPIRING_WARNING_DAYS = 15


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


# =====================================================================
# US-08: GET /temporary-stays — Danh sách tạm trú
# =====================================================================
@router.get(
    "/temporary-stays",
    response_model=TemporaryStayPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách tạm trú",
    description="Tra cứu và lọc danh sách đăng ký tạm trú theo trạng thái và hộ gia đình (US-08). Phân quyền: ADMIN.",
    operation_id="listTemporaryStays",
)
def list_temporary_stays(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    status_param: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái (ACTIVE, EXPIRED, ENDED)",
    ),
    household_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID hộ gia đình"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryStayPage:
    query = select(TemporaryResidence)

    if status_param is not None:
        status_clean = status_param.strip().upper()
        valid_statuses = {s.value for s in TemporaryStayStatus}
        if status_clean not in valid_statuses:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái tạm trú chỉ có thể là ACTIVE, EXPIRED hoặc ENDED.",
                details=[{"field": "status", "message": f"Giá trị không hợp lệ: {status_param}"}],
            )
        query = query.where(TemporaryResidence.status == status_clean)

    if household_id is not None:
        query = query.where(TemporaryResidence.household_id == household_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    stays = db.scalars(
        query.options(
            joinedload(TemporaryResidence.household),
            joinedload(TemporaryResidence.apartment),
        )
        .order_by(TemporaryResidence.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return TemporaryStayPage(
        items=[TemporaryStaySchema.model_validate(s) for s in stays],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-08: POST /temporary-stays — Đăng ký tạm trú mới
# =====================================================================
@router.post(
    "/temporary-stays",
    response_model=TemporaryStaySchema,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tạm trú mới",
    description=(
        "Đăng ký tạm trú có thời hạn (end_date > start_date) cho người thuê/khách ở dài ngày (US-08, AC-08.1). "
        "Tự động sinh biến động TAM_TRU và ghi Audit Log. Phân quyền: ADMIN."
    ),
    operation_id="createTemporaryStay",
)
def create_temporary_stay(
    req: TemporaryStayCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryStaySchema:
    household = db.scalar(select(Household).where(Household.id == req.household_id))
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hộ gia đình có ID {req.household_id}.",
        )
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Hộ gia đình '{household.household_code}' không ở trạng thái hoạt động (ACTIVE).",
            details=[{"field": "household_id", "message": "Chỉ được đăng ký tạm trú vào hộ đang hoạt động."}],
        )

    apartment = db.scalar(select(Apartment).where(Apartment.id == req.apartment_id))
    if not apartment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy căn hộ có ID {req.apartment_id}.",
        )
    if apartment.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Căn hộ '{apartment.code}' không ở trạng thái hoạt động (ACTIVE).",
            details=[{"field": "apartment_id", "message": "Chỉ được đăng ký tạm trú tại căn hộ đang hoạt động."}],
        )

    # Nếu hộ gia đình đã gắn căn hộ cư trú hiện tại, đảm bảo apartment_id khớp với hộ tiếp nhận
    active_occupancies = db.scalars(
        select(ApartmentOccupancy).where(
            ApartmentOccupancy.household_id == household.id,
            ApartmentOccupancy.end_date.is_(None),
        )
    ).all()
    if active_occupancies and all(occ.apartment_id != apartment.id for occ in active_occupancies):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Hộ gia đình '{household.household_code}' hiện không cư trú tại căn hộ '{apartment.code}'.",
            details=[{"field": "apartment_id", "message": "Căn hộ tạm trú không khớp với căn hộ hiện tại của hộ tiếp nhận."}],
        )

    other_household_occupancy = db.scalar(
        select(ApartmentOccupancy).where(
            ApartmentOccupancy.apartment_id == apartment.id,
            ApartmentOccupancy.household_id != household.id,
            ApartmentOccupancy.end_date.is_(None),
        )
    )
    if other_household_occupancy is not None:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Căn hộ '{apartment.code}' hiện đang có hộ gia đình khác cư trú, không thể đăng ký tạm trú cho hộ '{household.household_code}'.",
            details=[{"field": "apartment_id", "message": "Căn hộ đã có hộ khác cư trú."}],
        )

    if req.date_of_birth is not None and req.start_date < req.date_of_birth:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày bắt đầu tạm trú không được nhỏ hơn ngày sinh.",
            details=[
                {
                    "field": "start_date",
                    "message": f"Ngày bắt đầu phải >= ngày sinh ({req.date_of_birth.isoformat()}).",
                }
            ],
        )

    stay = TemporaryResidence(
        household_id=req.household_id,
        apartment_id=req.apartment_id,
        full_name=req.full_name,
        date_of_birth=req.date_of_birth,
        gender=req.gender,
        cccd=req.cccd,
        phone=req.phone,
        permanent_address=req.permanent_address,
        start_date=req.start_date,
        end_date=req.end_date,
        status=TemporaryStayStatus.ACTIVE.value,
        note=req.note,
        created_by=current_user.id,
    )
    db.add(stay)
    db.flush()

    # Tự động sinh biến động TAM_TRU trong bảng residency_events
    event = ResidencyEvent(
        resident_id=None,
        temporary_residence_id=stay.id,
        event_type="TAM_TRU",
        effective_date=req.start_date,
        reason=req.note or f"Đăng ký tạm trú từ {req.start_date.isoformat()} đến {req.end_date.isoformat()}",
        created_by=current_user.id,
    )
    db.add(event)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_TEMPORARY_STAY",
        entity_type="TEMPORARY_RESIDENCE",
        entity_id=stay.id,
        old_value=None,
        new_value={
            "id": stay.id,
            "household_id": stay.household_id,
            "apartment_id": stay.apartment_id,
            "full_name": stay.full_name,
            "cccd": stay.cccd,
            "start_date": stay.start_date.isoformat(),
            "end_date": stay.end_date.isoformat(),
            "status": stay.status,
        },
        reason=f"Đăng ký tạm trú cho '{stay.full_name}' tại căn hộ {apartment.code} (hộ {household.household_code}).",
    )
    db.commit()

    stay_loaded = db.scalar(
        select(TemporaryResidence)
        .options(
            joinedload(TemporaryResidence.household),
            joinedload(TemporaryResidence.apartment),
        )
        .where(TemporaryResidence.id == stay.id)
    )
    return TemporaryStaySchema.model_validate(stay_loaded)


# =====================================================================
# US-09: GET /temporary-stays/expiring — Cảnh báo sắp hết hạn (<= 15 ngày)
# (Đặt trước route động /temporary-stays/{stay_id}/end để tránh xung đột path)
# =====================================================================
@router.get(
    "/temporary-stays/expiring",
    response_model=List[ExpiringStay],
    status_code=status.HTTP_200_OK,
    summary="Cảnh báo tạm trú và tạm vắng sắp hết hạn (<= 15 ngày)",
    description=(
        "Tổng hợp các bản ghi tạm trú và tạm vắng đang ACTIVE có ngày hết hạn - ngày hiện tại <= 15 ngày "
        "(bao gồm cả quá hạn, US-09, AC-09.1, D-04). Phân quyền: ADMIN."
    ),
    operation_id="listExpiringStays",
)
def list_expiring_stays(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN")),
) -> List[ExpiringStay]:
    today = date.today()
    cutoff = today + timedelta(days=_EXPIRING_WARNING_DAYS)

    expiring_items: List[ExpiringStay] = []

    # 1. Tạm trú ACTIVE sắp hết hạn hoặc đã quá hạn
    stays = db.scalars(
        select(TemporaryResidence)
        .options(joinedload(TemporaryResidence.household))
        .where(
            TemporaryResidence.status == TemporaryStayStatus.ACTIVE.value,
            TemporaryResidence.end_date <= cutoff,
        )
    ).all()
    for s in stays:
        expiring_items.append(
            ExpiringStay(
                stay_type=ExpiringStayType.TAM_TRU,
                record_id=s.id,
                household_id=s.household_id,
                household_code=s.household_code,
                full_name=s.full_name,
                end_date=s.end_date,
                days_left=(s.end_date - today).days,
            )
        )

    # 2. Tạm vắng ACTIVE sắp hết hạn hoặc đã quá hạn (bỏ qua nhân khẩu đã xóa mềm)
    absences = db.scalars(
        select(TemporaryAbsence)
        .join(Resident, Resident.id == TemporaryAbsence.resident_id)
        .options(
            joinedload(TemporaryAbsence.resident).joinedload(Resident.household)
        )
        .where(
            TemporaryAbsence.status == TemporaryAbsenceStatus.ACTIVE.value,
            TemporaryAbsence.end_date <= cutoff,
            Resident.is_deleted.is_(False),
        )
    ).all()
    for a in absences:
        if not a.resident:
            continue
        expiring_items.append(
            ExpiringStay(
                stay_type=ExpiringStayType.TAM_VANG,
                record_id=a.id,
                household_id=a.resident.household_id,
                household_code=a.household_code,
                full_name=a.resident.full_name,
                end_date=a.end_date,
                days_left=(a.end_date - today).days,
            )
        )

    # Sắp xếp ưu tiên bản ghi khẩn cấp nhất (quá hạn / còn ít ngày nhất) lên đầu
    expiring_items.sort(key=lambda item: (item.days_left, item.end_date, item.stay_type.value, item.record_id))
    return expiring_items


# =====================================================================
# US-08: POST /temporary-stays/{id}/end — Kết thúc tạm trú
# =====================================================================
@router.post(
    "/temporary-stays/{stay_id:int}/end",
    response_model=TemporaryStaySchema,
    status_code=status.HTTP_200_OK,
    summary="Kết thúc tạm trú",
    description="Kết thúc hiệu lực bản ghi tạm trú đang ACTIVE (US-08). Phân quyền: ADMIN.",
    operation_id="endTemporaryStay",
)
def end_temporary_stay(
    stay_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryStaySchema:
    stay = db.scalar(
        select(TemporaryResidence)
        .where(TemporaryResidence.id == stay_id)
        .with_for_update()
    )
    if not stay:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy bản ghi tạm trú có ID {stay_id}.",
        )

    if stay.status != TemporaryStayStatus.ACTIVE.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_ENDED",
            message=f"Bản ghi tạm trú ID {stay_id} đã ở trạng thái '{stay.status}', không thể kết thúc lại.",
        )

    old_status = stay.status
    stay.status = TemporaryStayStatus.ENDED.value

    # Tự động ghi nhận biến động CHUYEN_DI khi kết thúc tạm trú để phục vụ báo cáo Công an (US-11)
    end_event = ResidencyEvent(
        resident_id=None,
        temporary_residence_id=stay.id,
        event_type="CHUYEN_DI",
        effective_date=max(date.today(), stay.start_date),
        reason=f"Kết thúc tạm trú cho '{stay.full_name}' (ID {stay.id})",
        created_by=current_user.id,
    )
    db.add(end_event)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="END_TEMPORARY_STAY",
        entity_type="TEMPORARY_RESIDENCE",
        entity_id=stay.id,
        old_value={"status": old_status},
        new_value={"status": stay.status},
        reason=f"Kết thúc tạm trú cho '{stay.full_name}' (ID {stay.id}).",
    )
    db.commit()

    stay_loaded = db.scalar(
        select(TemporaryResidence)
        .options(
            joinedload(TemporaryResidence.household),
            joinedload(TemporaryResidence.apartment),
        )
        .where(TemporaryResidence.id == stay.id)
    )
    return TemporaryStaySchema.model_validate(stay_loaded)


# =====================================================================
# US-10: GET /temporary-absences — Danh sách tạm vắng
# =====================================================================
@router.get(
    "/temporary-absences",
    response_model=TemporaryAbsencePage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách tạm vắng",
    description="Tra cứu và lọc danh sách khai báo tạm vắng theo trạng thái và nhân khẩu (US-10). Phân quyền: ADMIN.",
    operation_id="listTemporaryAbsences",
)
def list_temporary_absences(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    status_param: Optional[str] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái (ACTIVE, ENDED, RETURNED)",
    ),
    resident_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID nhân khẩu"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryAbsencePage:
    query = select(TemporaryAbsence)

    if status_param is not None:
        status_clean = status_param.strip().upper()
        valid_statuses = {s.value for s in TemporaryAbsenceStatus}
        if status_clean not in valid_statuses:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái tạm vắng chỉ có thể là ACTIVE, ENDED hoặc RETURNED.",
                details=[{"field": "status", "message": f"Giá trị không hợp lệ: {status_param}"}],
            )
        query = query.where(TemporaryAbsence.status == status_clean)

    if resident_id is not None:
        query = query.where(TemporaryAbsence.resident_id == resident_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    absences = db.scalars(
        query.options(
            joinedload(TemporaryAbsence.resident).joinedload(Resident.household)
        )
        .order_by(TemporaryAbsence.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return TemporaryAbsencePage(
        items=[TemporaryAbsenceSchema.model_validate(a) for a in absences],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-10: POST /temporary-absences — Đăng ký tạm vắng cho nhân khẩu
# =====================================================================
@router.post(
    "/temporary-absences",
    response_model=TemporaryAbsenceSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tạm vắng cho nhân khẩu",
    description=(
        "Ghi nhận khai báo tạm vắng có thời hạn cho nhân khẩu thường trú (US-10, AC-10.1). "
        "Cập nhật trạng thái nhân khẩu sang TAM_VANG, tự động sinh biến động TAM_VANG và ghi Audit Log. Phân quyền: ADMIN."
    ),
    operation_id="createTemporaryAbsence",
)
def create_temporary_absence(
    req: TemporaryAbsenceCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryAbsenceSchema:
    resident = db.scalar(
        select(Resident)
        .options(joinedload(Resident.household))
        .where(
            Resident.id == req.resident_id,
            Resident.is_deleted.is_(False),
        )
    )
    if not resident:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy thông tin nhân khẩu có ID {req.resident_id}.",
        )

    if resident.residence_status in ("DA_CHUYEN_DI", "DA_QUA_DOI"):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Không thể đăng ký tạm vắng cho nhân khẩu đang ở trạng thái '{resident.residence_status}'.",
            details=[{"field": "resident_id", "message": "Chỉ nhân khẩu đang cư trú mới được khai báo tạm vắng."}],
        )

    if resident.household and resident.household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Hộ gia đình '{resident.household.household_code}' không ở trạng thái hoạt động (ACTIVE).",
            details=[{"field": "resident_id", "message": "Không thể đăng ký tạm vắng cho hộ đã ngừng hoạt động."}],
        )

    if resident.date_of_birth and req.start_date < resident.date_of_birth:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày bắt đầu tạm vắng không được nhỏ hơn ngày sinh của nhân khẩu.",
            details=[
                {
                    "field": "start_date",
                    "message": f"Ngày bắt đầu phải >= ngày sinh ({resident.date_of_birth.isoformat()}).",
                }
            ],
        )

    existing_active = db.scalar(
        select(TemporaryAbsence).where(
            TemporaryAbsence.resident_id == resident.id,
            TemporaryAbsence.status == TemporaryAbsenceStatus.ACTIVE.value,
        )
    )
    if existing_active:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ACTIVE_ABSENCE_EXISTS",
            message=f"Nhân khẩu '{resident.full_name}' đang có một bản ghi tạm vắng hiệu lực (ID {existing_active.id}).",
        )

    old_res_status = resident.residence_status
    absence = TemporaryAbsence(
        resident_id=resident.id,
        start_date=req.start_date,
        end_date=req.end_date,
        destination=req.destination,
        reason=req.reason,
        status=TemporaryAbsenceStatus.ACTIVE.value,
        created_by=current_user.id,
    )
    db.add(absence)
    db.flush()

    # Cập nhật trạng thái nhân khẩu sang TAM_VANG
    resident.residence_status = "TAM_VANG"
    resident.status_effective_date = req.start_date
    resident.status_reason = req.reason or req.destination

    # Tự động sinh biến động TAM_VANG trong residency_events
    event = ResidencyEvent(
        resident_id=resident.id,
        temporary_residence_id=None,
        event_type="TAM_VANG",
        effective_date=req.start_date,
        reason=req.reason or (f"Tạm vắng đến {req.destination}" if req.destination else "Đăng ký tạm vắng"),
        created_by=current_user.id,
    )
    db.add(event)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_TEMPORARY_ABSENCE",
        entity_type="TEMPORARY_ABSENCE",
        entity_id=absence.id,
        old_value={"resident_residence_status": old_res_status},
        new_value={
            "id": absence.id,
            "resident_id": resident.id,
            "start_date": absence.start_date.isoformat(),
            "end_date": absence.end_date.isoformat(),
            "destination": absence.destination,
            "status": absence.status,
            "resident_residence_status": resident.residence_status,
        },
        reason=req.reason or f"Đăng ký tạm vắng cho nhân khẩu '{resident.full_name}'.",
    )
    db.commit()

    absence_loaded = db.scalar(
        select(TemporaryAbsence)
        .options(joinedload(TemporaryAbsence.resident).joinedload(Resident.household))
        .where(TemporaryAbsence.id == absence.id)
    )
    return TemporaryAbsenceSchema.model_validate(absence_loaded)


# =====================================================================
# US-10: POST /temporary-absences/{id}/return — Ghi nhận cư dân báo về sớm
# =====================================================================
@router.post(
    "/temporary-absences/{absence_id:int}/return",
    response_model=TemporaryAbsenceSchema,
    status_code=status.HTTP_200_OK,
    summary="Ghi nhận cư dân báo về sớm",
    description=(
        "Cập nhật ngày trở về cho bản ghi tạm vắng đang ACTIVE, khôi phục trạng thái nhân khẩu về THUONG_TRU, "
        "tự động sinh biến động TRO_VE và ghi Audit Log (US-10, AC-10.1). Phân quyền: ADMIN."
    ),
    operation_id="returnTemporaryAbsence",
)
def return_temporary_absence(
    absence_id: int,
    req: TemporaryAbsenceReturn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN")),
) -> TemporaryAbsenceSchema:
    absence = db.scalar(
        select(TemporaryAbsence)
        .where(TemporaryAbsence.id == absence_id)
        .with_for_update()
    )
    if not absence:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy bản ghi tạm vắng có ID {absence_id}.",
        )

    if absence.status != TemporaryAbsenceStatus.ACTIVE.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_ENDED",
            message=f"Bản ghi tạm vắng ID {absence_id} đã ở trạng thái '{absence.status}', không thể báo về lại.",
        )

    if req.returned_date < absence.start_date:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày trở về không được nhỏ hơn ngày bắt đầu tạm vắng.",
            details=[
                {
                    "field": "returned_date",
                    "message": f"Ngày trở về phải >= {absence.start_date.isoformat()}.",
                }
            ],
        )

    resident = (
        db.scalar(
            select(Resident)
            .where(Resident.id == absence.resident_id)
            .with_for_update()
        )
        if absence.resident_id is not None
        else None
    )

    old_val = {
        "status": absence.status,
        "returned_date": absence.returned_date.isoformat() if absence.returned_date else None,
        "resident_residence_status": resident.residence_status if resident else None,
    }

    absence.status = TemporaryAbsenceStatus.RETURNED.value
    absence.returned_date = req.returned_date

    # Khôi phục trạng thái nhân khẩu về THUONG_TRU (AC-10.1)
    if resident and not resident.is_deleted and resident.residence_status == "TAM_VANG":
        resident.residence_status = "THUONG_TRU"
        resident.status_effective_date = req.returned_date
        resident.status_reason = "Cư dân báo về kết thúc tạm vắng"

    # Tự động sinh biến động TRO_VE
    event = ResidencyEvent(
        resident_id=absence.resident_id,
        temporary_residence_id=None,
        event_type="TRO_VE",
        effective_date=req.returned_date,
        reason="Cư dân báo về kết thúc tạm vắng",
        created_by=current_user.id,
    )
    db.add(event)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="RETURN_TEMPORARY_ABSENCE",
        entity_type="TEMPORARY_ABSENCE",
        entity_id=absence.id,
        old_value=old_val,
        new_value={
            "status": absence.status,
            "returned_date": absence.returned_date.isoformat(),
            "resident_residence_status": resident.residence_status if resident else None,
        },
        reason=f"Ghi nhận cư dân trở về ngày {req.returned_date.isoformat()} (tạm vắng ID {absence.id}).",
    )
    db.commit()

    absence_loaded = db.scalar(
        select(TemporaryAbsence)
        .options(joinedload(TemporaryAbsence.resident).joinedload(Resident.household))
        .where(TemporaryAbsence.id == absence.id)
    )
    return TemporaryAbsenceSchema.model_validate(absence_loaded)
