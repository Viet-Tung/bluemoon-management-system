from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.property import Apartment, ApartmentOccupancy
from app.models.user import AuditLog, User
from app.schemas.apartment import (
    Apartment as ApartmentSchema,
    ApartmentCreate,
    ApartmentPage,
    ApartmentUpdate,
)

router = APIRouter(tags=["Apartments"])


@router.get(
    "",
    response_model=ApartmentPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách căn hộ",
    description="Tra cứu và lọc danh sách căn hộ theo tầng và trạng thái (US-01). Phân quyền: BQT, ACCOUNTANT.",
    operation_id="listApartments",
)
def list_apartments(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số lượng bản ghi mỗi trang (1-100)"),
    floor: Optional[int] = Query(default=None, description="Lọc theo số tầng"),
    status_param: Optional[str] = Query(default=None, alias="status", description="Lọc theo trạng thái (ACTIVE, INACTIVE)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> ApartmentPage:
    """Liệt kê danh sách căn hộ kèm phân trang và bộ lọc theo OpenAPI spec."""
    query = select(Apartment)

    if floor is not None:
        query = query.where(Apartment.floor == floor)

    if status_param is not None:
        status_clean = status_param.strip().upper()
        if status_clean not in ("ACTIVE", "INACTIVE"):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái chỉ có thể là ACTIVE hoặc INACTIVE."
            )
        query = query.where(Apartment.status == status_clean)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items_stmt = query.order_by(Apartment.code.asc()).offset((page - 1) * page_size).limit(page_size)
    apartments = db.scalars(items_stmt).all()

    return ApartmentPage(
        page=page,
        page_size=page_size,
        total=total,
        items=[ApartmentSchema.model_validate(a) for a in apartments],
    )


@router.post(
    "",
    response_model=ApartmentSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo căn hộ mới",
    description="Khai báo căn hộ vật lý mới với địa chỉ và diện tích > 0 (US-01, AC-01.1). Phân quyền: BQT.",
    operation_id="createApartment",
)
def create_apartment(
    req: ApartmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ApartmentSchema:
    """Tạo căn hộ mới, kiểm tra trùng mã căn hộ."""
    existing = db.scalar(
        select(Apartment).where(func.lower(Apartment.code) == req.code.strip().lower())
    )
    if existing:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_APARTMENT_CODE",
            message=f"Mã căn hộ '{req.code.strip()}' đã tồn tại trên hệ thống."
        )

    new_apartment = Apartment(
        code=req.code.strip(),
        address=req.address.strip(),
        floor=req.floor,
        area_m2=req.area_m2,
        status="ACTIVE",
        note=req.note.strip() if req.note else None,
    )
    db.add(new_apartment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_APARTMENT_CODE",
            message=f"Mã căn hộ '{req.code.strip()}' đã tồn tại trên hệ thống."
        ) from exc

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="CREATE_APARTMENT",
            entity_type="APARTMENT",
            entity_id=str(new_apartment.id),
            new_value={
                "code": new_apartment.code,
                "address": new_apartment.address,
                "floor": new_apartment.floor,
                "area_m2": float(new_apartment.area_m2),
            },
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )
    db.commit()
    db.refresh(new_apartment)

    return ApartmentSchema.model_validate(new_apartment)


@router.get(
    "/{id:int}",
    response_model=ApartmentSchema,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết căn hộ",
    description="Xem thông tin chi tiết của một căn hộ theo ID (US-01). Phân quyền: BQT, ACCOUNTANT.",
    operation_id="getApartment",
)
def get_apartment(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> ApartmentSchema:
    """Lấy thông tin chi tiết căn hộ theo ID."""
    apartment = db.scalar(select(Apartment).where(Apartment.id == id))
    if not apartment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy căn hộ có ID {id}."
        )
    return ApartmentSchema.model_validate(apartment)


@router.patch(
    "/{id:int}",
    response_model=ApartmentSchema,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật căn hộ",
    description="Cập nhật địa chỉ, diện tích, tầng, trạng thái hoặc ghi chú căn hộ (US-01). Phân quyền: BQT.",
    operation_id="updateApartment",
)
def update_apartment(
    id: int,
    req: ApartmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT")),
) -> ApartmentSchema:
    """Cập nhật thông tin căn hộ."""
    apartment = db.scalar(select(Apartment).where(Apartment.id == id))
    if not apartment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy căn hộ có ID {id}."
        )

    if req.status == "INACTIVE":
        active_occ = db.scalar(
            select(ApartmentOccupancy).where(
                ApartmentOccupancy.apartment_id == apartment.id,
                ApartmentOccupancy.end_date.is_(None),
            )
        )
        if active_occ is not None:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="APARTMENT_OCCUPIED",
                message=f"Căn hộ '{apartment.code}' đang có hộ gia đình cư trú, không thể chuyển sang INACTIVE.",
            )

    old_val = {
        "address": apartment.address,
        "floor": apartment.floor,
        "area_m2": float(apartment.area_m2),
        "status": apartment.status,
        "note": apartment.note,
    }

    if req.address is not None:
        apartment.address = req.address
    if req.floor is not None:
        apartment.floor = req.floor
    if req.area_m2 is not None:
        apartment.area_m2 = req.area_m2
    if req.status is not None:
        apartment.status = req.status
    if req.note is not None:
        apartment.note = req.note.strip() if req.note else None

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="UPDATE_APARTMENT",
            entity_type="APARTMENT",
            entity_id=str(apartment.id),
            old_value=old_val,
            new_value={
                "address": apartment.address,
                "floor": apartment.floor,
                "area_m2": float(apartment.area_m2),
                "status": apartment.status,
                "note": apartment.note,
            },
            ip_address=sanitize_ip_address(request.client.host if request.client else None),
            user_agent=request.headers.get("user-agent"),
        )
    )
    db.commit()
    db.refresh(apartment)

    return ApartmentSchema.model_validate(apartment)
