from datetime import date, datetime
from enum import Enum
import re
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PageMeta

_CCCD_REGEX = re.compile(r"^[0-9]{9,12}$")


class ResidencyEventType(str, Enum):
    """Tất cả loại biến động cư trú lưu trong bảng residency_events (US-07, US-11)."""
    CHUYEN_DEN = "CHUYEN_DEN"
    CHUYEN_DI = "CHUYEN_DI"
    SINH = "SINH"
    QUA_DOI = "QUA_DOI"
    TAM_TRU = "TAM_TRU"
    TAM_VANG = "TAM_VANG"
    TRO_VE = "TRO_VE"


class ResidencyEventCreateType(str, Enum):
    """Các loại biến động cho phép gửi qua POST /residents/{id}/events (không gồm TAM_TRU, TAM_VANG)."""
    CHUYEN_DEN = "CHUYEN_DEN"
    CHUYEN_DI = "CHUYEN_DI"
    SINH = "SINH"
    QUA_DOI = "QUA_DOI"
    TRO_VE = "TRO_VE"


class TemporaryStayStatus(str, Enum):
    """Trạng thái đăng ký tạm trú (US-08)."""
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    ENDED = "ENDED"


class TemporaryAbsenceStatus(str, Enum):
    """Trạng thái đăng ký tạm vắng (US-10)."""
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"
    RETURNED = "RETURNED"


class ExpiringStayType(str, Enum):
    """Phân loại bản ghi sắp hết hạn trong cảnh báo US-09."""
    TAM_TRU = "TAM_TRU"
    TAM_VANG = "TAM_VANG"


# =====================================================================
# RESIDENCY EVENTS (US-07, US-11)
# =====================================================================

class ResidencyEvent(BaseModel):
    """Thông tin một biến động cư trú trả về từ API."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int = Field(..., description="ID biến động")
    resident_id: Optional[int] = Field(default=None, description="ID nhân khẩu thường trú (nếu có)")
    temporary_residence_id: Optional[int] = Field(default=None, description="ID bản ghi tạm trú (nếu có)")
    event_type: ResidencyEventType = Field(..., description="Loại biến động cư trú")
    effective_date: date = Field(..., description="Ngày hiệu lực biến động")
    reason: Optional[str] = Field(default=None, description="Lý do / ghi chú biến động")
    created_by: Optional[int] = Field(default=None, description="ID người ghi nhận")
    created_at: datetime = Field(..., description="Thời điểm tạo bản ghi")


class ResidencyEventCreate(BaseModel):
    """Payload ghi nhận biến động nhân khẩu (US-07)."""
    model_config = ConfigDict(extra="ignore")

    event_type: ResidencyEventCreateType = Field(
        ...,
        description="Loại biến động: CHUYEN_DEN, CHUYEN_DI, SINH, QUA_DOI, TRO_VE",
    )
    effective_date: date = Field(..., description="Ngày hiệu lực của biến động")
    reason: Optional[str] = Field(default=None, max_length=1000, description="Lý do biến động")

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


# =====================================================================
# TEMPORARY STAYS / TẠM TRÚ (US-08)
# =====================================================================

class TemporaryStayCreate(BaseModel):
    """Payload đăng ký tạm trú mới (US-08, AC-08.1)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., ge=1, description="ID hộ gia đình tiếp nhận")
    apartment_id: int = Field(..., ge=1, description="ID căn hộ tạm trú")
    full_name: str = Field(..., min_length=1, max_length=255, description="Họ và tên người tạm trú")
    date_of_birth: Optional[date] = Field(default=None, description="Ngày sinh")
    gender: Optional[str] = Field(default=None, description="Giới tính (NAM, NU, KHAC)")
    cccd: str = Field(..., description="Số CCCD/CMND (9-12 chữ số)")
    phone: Optional[str] = Field(default=None, max_length=50, description="Số điện thoại")
    permanent_address: str = Field(..., min_length=1, max_length=500, description="Địa chỉ thường trú")
    start_date: date = Field(..., description="Ngày bắt đầu tạm trú")
    end_date: date = Field(..., description="Ngày kết thúc tạm trú (bắt buộc > start_date)")
    note: Optional[str] = Field(default=None, max_length=1000, description="Ghi chú")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Họ và tên không được để trống.")
        return cleaned

    @field_validator("permanent_address")
    @classmethod
    def validate_permanent_address(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Địa chỉ thường trú không được để trống.")
        return cleaned

    @field_validator("date_of_birth")
    @classmethod
    def validate_dob(cls, v: Optional[date]) -> Optional[date]:
        if v is not None and v > date.today():
            raise ValueError("Ngày sinh không được lớn hơn ngày hiện tại.")
        return v

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        cleaned = v.strip().upper()
        if cleaned not in ("NAM", "NU", "KHAC"):
            raise ValueError("Giới tính chỉ có thể là NAM, NU hoặc KHAC.")
        return cleaned

    @field_validator("cccd")
    @classmethod
    def validate_cccd(cls, v: str) -> str:
        cleaned = v.strip()
        if not _CCCD_REGEX.match(cleaned):
            raise ValueError("CCCD/CMND phải gồm từ 9 đến 12 chữ số hợp lệ.")
        return cleaned

    @field_validator("phone", "note")
    @classmethod
    def clean_optional_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_date_range(self) -> "TemporaryStayCreate":
        if self.end_date <= self.start_date:
            raise ValueError("Ngày kết thúc tạm trú phải lớn hơn ngày bắt đầu (AC-08.1).")
        return self


class TemporaryStay(BaseModel):
    """Thông tin bản ghi tạm trú trả về từ API."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    apartment_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    full_name: str
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    cccd: str
    phone: Optional[str] = None
    permanent_address: str
    start_date: date
    end_date: date
    status: TemporaryStayStatus
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class TemporaryStayPage(PageMeta):
    """Danh sách tạm trú có phân trang."""
    items: List[TemporaryStay] = Field(default_factory=list, description="Danh sách đăng ký tạm trú")


# =====================================================================
# TEMPORARY ABSENCES / TẠM VẮNG (US-10)
# =====================================================================

class TemporaryAbsenceCreate(BaseModel):
    """Payload đăng ký tạm vắng cho nhân khẩu thường trú (US-10)."""
    model_config = ConfigDict(extra="ignore")

    resident_id: int = Field(..., ge=1, description="ID nhân khẩu thường trú")
    start_date: date = Field(..., description="Ngày bắt đầu tạm vắng")
    end_date: date = Field(..., description="Ngày kết thúc dự kiến (bắt buộc >= start_date)")
    destination: Optional[str] = Field(default=None, max_length=500, description="Nơi đến")
    reason: Optional[str] = Field(default=None, max_length=1000, description="Lý do tạm vắng")

    @field_validator("destination", "reason")
    @classmethod
    def clean_optional_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_date_range(self) -> "TemporaryAbsenceCreate":
        if self.end_date < self.start_date:
            raise ValueError("Ngày kết thúc tạm vắng phải lớn hơn hoặc bằng ngày bắt đầu.")
        return self


class TemporaryAbsenceReturn(BaseModel):
    """Payload ghi nhận cư dân báo về sớm (US-10)."""
    model_config = ConfigDict(extra="ignore")

    returned_date: date = Field(..., description="Ngày cư dân thực tế trở về")


class TemporaryAbsence(BaseModel):
    """Thông tin bản ghi tạm vắng trả về từ API."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    resident_id: int
    resident_name: Optional[str] = None
    household_id: Optional[int] = None
    household_code: Optional[str] = None
    start_date: date
    end_date: date
    destination: Optional[str] = None
    reason: Optional[str] = None
    status: TemporaryAbsenceStatus
    returned_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime


class TemporaryAbsencePage(PageMeta):
    """Danh sách tạm vắng có phân trang."""
    items: List[TemporaryAbsence] = Field(default_factory=list, description="Danh sách đăng ký tạm vắng")


# =====================================================================
# EXPIRING STAYS WARNING (US-09)
# =====================================================================

class ExpiringStay(BaseModel):
    """Bản ghi cảnh báo tạm trú / tạm vắng sắp hết hạn (<= 15 ngày, D-04)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    stay_type: ExpiringStayType = Field(..., description="Loại bản ghi: TAM_TRU hoặc TAM_VANG")
    record_id: int = Field(..., description="ID bản ghi tạm trú hoặc tạm vắng")
    household_id: int = Field(..., description="ID hộ gia đình liên quan")
    household_code: Optional[str] = Field(default=None, description="Mã hộ gia đình")
    full_name: str = Field(..., description="Họ và tên người tạm trú / nhân khẩu tạm vắng")
    end_date: date = Field(..., description="Ngày hết hạn")
    days_left: int = Field(..., description="Số ngày còn lại (âm nếu đã quá hạn)")
