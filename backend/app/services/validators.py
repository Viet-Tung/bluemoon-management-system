"""Các hàm kiểm chuẩn dùng chung cho cư dân, phương tiện, chuẩn hóa tiếng Việt và phát hiện trùng lặp."""

from datetime import date
import re
from typing import Optional, Tuple
import unicodedata
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac_middleware import AppAPIException
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident

CCCD_REGEX = re.compile(r"^[0-9]{9,12}$")


def calculate_age(dob: date, ref_date: Optional[date] = None) -> int:
    """Tính tuổi chính xác theo ngày sinh so với ngày tham chiếu (mặc định hôm nay)."""
    today = ref_date or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def clean_optional_str(value: Optional[str]) -> Optional[str]:
    """Loại bỏ khoảng trắng thừa; trả None nếu rỗng."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def normalize_vietnamese_text(value: Optional[str]) -> str:
    """Chuẩn hóa tiếng Việt không dấu, chữ thường để tìm kiếm và đối chiếu."""
    if not value:
        return ""
    replaced = value.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    without_marks = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return without_marks.lower().strip()


def canonical_plate(plate: Optional[str]) -> Optional[str]:
    """Chuẩn hóa biển số xe: bỏ khoảng trắng, '-', '.' và viết hoa."""
    if plate is None:
        return None
    cleaned = "".join(plate.split()).replace("-", "").replace(".", "").upper()
    return cleaned if cleaned else None


def normalize_cccd_or_raise(cccd: Optional[str]) -> Optional[str]:
    """Chuẩn hóa và kiểm tra định dạng CCCD/CMND 9-12 chữ số."""
    cleaned = clean_optional_str(cccd)
    if cleaned is None:
        return None
    if not CCCD_REGEX.match(cleaned):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="CCCD/CMND phải gồm từ 9 đến 12 chữ số hợp lệ.",
            details=[{"field": "cccd", "message": "CCCD/CMND phải gồm 9 hoặc 12 chữ số."}],
        )
    return cleaned


def validate_d08_cccd(
    dob: Optional[date],
    cccd: Optional[str],
    no_cccd_reason: Optional[str],
    *,
    require_reason_for_minor: bool = True,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Thực thi quy tắc D-08 (AC-05.3, AC-08.1):
    - Từ 14 tuổi trở lên (hoặc không có ngày sinh): bắt buộc có `cccd` (9-12 số).
    - Dưới 14 tuổi: cho phép `cccd = None` nếu có `no_cccd_reason` không rỗng.
    """
    cccd_clean = normalize_cccd_or_raise(cccd)
    reason_clean = clean_optional_str(no_cccd_reason)

    if dob is not None and dob > date.today():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Ngày sinh không được lớn hơn ngày hiện tại.",
            details=[{"field": "date_of_birth", "message": "Ngày sinh không được nằm ở tương lai."}],
        )

    if dob is None:
        if not cccd_clean and (not require_reason_for_minor or not reason_clean):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Phải cung cấp số CCCD/CMND hoặc lý do chưa có CCCD (D-08).",
                details=[{"field": "no_cccd_reason", "message": "Thiếu CCCD và lý do chưa có CCCD."}],
            )
        return cccd_clean, reason_clean

    age = calculate_age(dob)
    if age >= 14:
        if not cccd_clean:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Nhân khẩu từ 14 tuổi trở lên bắt buộc phải có số CCCD/CMND.",
                details=[{"field": "cccd", "message": "Bắt buộc đối với người từ 14 tuổi trở lên."}],
            )
        return cccd_clean, reason_clean

    # Trẻ em dưới 14 tuổi
    if not cccd_clean and require_reason_for_minor and not reason_clean:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Trẻ em dưới 14 tuổi chưa có CCCD cần nhập lý do chưa có CCCD (`no_cccd_reason`, D-08).",
            details=[{"field": "no_cccd_reason", "message": "Bắt buộc nhập lý do chưa có CCCD cho trẻ dưới 14 tuổi."}],
        )
    return cccd_clean, reason_clean


def check_duplicate_cccd(
    db: Session,
    cccd: Optional[str],
    *,
    exclude_resident_id: Optional[int] = None,
) -> None:
    """
    Kiểm tra trùng CCCD toàn hệ thống trên nhân khẩu chưa xóa mềm (AC-05.2).
    Khi trùng, ném 409 DUPLICATE_CCCD kèm Mã căn hộ/Mã hộ đang giữ trong `details`.
    """
    if not cccd:
        return
    stmt = select(Resident).where(
        Resident.cccd == cccd,
        Resident.is_deleted.is_(False),
    )
    if exclude_resident_id is not None:
        stmt = stmt.where(Resident.id != exclude_resident_id)

    existing = db.scalar(stmt)
    if not existing:
        return

    occ_row = db.execute(
        select(Household.household_code, Apartment.code)
        .outerjoin(
            ApartmentOccupancy,
            (ApartmentOccupancy.household_id == Household.id) & (ApartmentOccupancy.end_date.is_(None)),
        )
        .outerjoin(Apartment, Apartment.id == ApartmentOccupancy.apartment_id)
        .where(Household.id == existing.household_id)
    ).first()
    hh_code = occ_row[0] if occ_row else str(existing.household_id)
    apt_code = occ_row[1] if (occ_row and occ_row[1]) else "chưa gắn căn hộ"

    raise AppAPIException(
        status_code=status.HTTP_409_CONFLICT,
        code="DUPLICATE_CCCD",
        message=f"Số CCCD/CMND '{cccd}' đã tồn tại trên hệ thống (căn hộ {apt_code}, hộ {hh_code}).",
        details=[{
            "field": "cccd",
            "message": f"CCCD '{cccd}' đang gắn với nhân khẩu '{existing.full_name}' tại căn hộ {apt_code} (hộ {hh_code}).",
        }],
    )
