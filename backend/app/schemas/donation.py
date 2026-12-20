from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PageMeta
from app.schemas.payment import PaymentMethod


def _coerce_vnd_int(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, (Decimal, float)):
        return int(round(v))
    return int(v)


def _validate_strict_positive_vnd(v: Any, field_label: str) -> int:
    if isinstance(v, bool):
        raise ValueError(f"{field_label} phải là số nguyên VNĐ hợp lệ, không được là boolean.")
    if isinstance(v, float):
        raise ValueError(f"{field_label} phải là số nguyên VNĐ (không chấp nhận số thập phân).")
    if isinstance(v, str):
        stripped = v.strip()
        if not stripped.isdigit():
            raise ValueError(f"{field_label} phải là số nguyên dương VNĐ.")
        v = int(stripped)
    if not isinstance(v, int):
        raise ValueError(f"{field_label} phải là số nguyên VNĐ.")
    if v < 1:
        raise ValueError(f"{field_label} phải lớn hơn 0.")
    return v


class DonationCampaignStatus(str, Enum):
    """Trạng thái đợt vận động đóng góp tự nguyện (US-40)."""
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"


class DonationStatus(str, Enum):
    """Trạng thái phiếu đóng góp tự nguyện (US-41)."""
    VALID = "VALID"
    CANCELLED = "CANCELLED"


# =====================================================================
# DONATION CAMPAIGNS (US-40)
# =====================================================================

class DonationCampaignCreate(BaseModel):
    """Payload tạo mới đợt vận động đóng góp tự nguyện (US-40)."""
    model_config = ConfigDict(extra="ignore")

    code: str = Field(..., min_length=1, max_length=50, description="Mã đợt vận động (duy nhất)")
    name: str = Field(..., min_length=1, max_length=255, description="Tên đợt vận động")
    description: Optional[str] = Field(default=None, max_length=2000, description="Mô tả mục đích đợt vận động")
    start_date: date = Field(..., description="Ngày bắt đầu đợt vận động")
    end_date: date = Field(..., description="Ngày kết thúc bắt buộc (>= start_date, AC-40.1, AC-40.2)")

    @field_validator("code", "name")
    @classmethod
    def validate_required_str(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Trường bắt buộc không được để trống hoặc chỉ chứa khoảng trắng.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_optional_str(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_date_range(self) -> "DonationCampaignCreate":
        if self.end_date < self.start_date:
            raise ValueError("Ngày kết thúc (end_date) phải lớn hơn hoặc bằng ngày bắt đầu (start_date).")
        return self


class DonationCampaign(BaseModel):
    """Thông tin đợt vận động kèm thống kê tổng hợp các phiếu đóng góp hợp lệ (US-40, WL-026)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    code: str
    name: str
    description: Optional[str] = None
    start_date: date
    end_date: date
    status: DonationCampaignStatus
    total_collected: int = Field(default=0, ge=0, description="Tổng tiền đã vận động (chỉ tính phiếu VALID)")
    donation_count: int = Field(default=0, ge=0, description="Số lượt đóng góp hợp lệ")
    created_at: datetime

    @field_validator("total_collected", mode="before")
    @classmethod
    def coerce_total_collected(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class DonationCampaignPage(PageMeta):
    """Danh sách đợt vận động có phân trang."""
    items: List[DonationCampaign] = Field(default_factory=list)


# =====================================================================
# DONATIONS (US-41)
# =====================================================================

class DonationCreate(BaseModel):
    """Payload ghi nhận khoản đóng góp tự nguyện của hộ gia đình (US-41)."""
    model_config = ConfigDict(extra="ignore")

    campaign_id: int = Field(..., ge=1, description="ID đợt vận động")
    household_id: int = Field(..., ge=1, description="ID hộ gia đình đóng góp")
    amount: int = Field(..., ge=1, description="Số tiền đóng góp (VNĐ, >= 1)")
    method: PaymentMethod = Field(..., description="Phương thức đóng góp: CASH hoặc BANK_TRANSFER")
    note: Optional[str] = Field(default=None, max_length=1000, description="Ghi chú đóng góp (bắt buộc khi BANK_TRANSFER hoặc ACCOUNTANT)")
    reference_no: Optional[str] = Field(default=None, max_length=100, description="Mã giao dịch ngân hàng (khi BANK_TRANSFER)")
    donated_at: Optional[datetime] = Field(default=None, description="Thời điểm đóng góp")

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, v: Any) -> int:
        return _validate_strict_positive_vnd(v, "Số tiền đóng góp")

    @field_validator("note", "reference_no")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class DonationCancel(BaseModel):
    """Payload hủy phiếu đóng góp ghi nhận sai (US-41)."""
    model_config = ConfigDict(extra="ignore")

    cancel_reason: str = Field(..., min_length=1, max_length=1000, description="Lý do hủy phiếu (bắt buộc)")

    @field_validator("cancel_reason")
    @classmethod
    def validate_cancel_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Lý do hủy phiếu không được để trống hoặc chỉ chứa khoảng trắng.")
        return cleaned


class Donation(BaseModel):
    """Thông tin phiếu xác nhận đóng góp tự nguyện trả về từ API back-office (US-41)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    campaign_id: int
    campaign_name: Optional[str] = None
    household_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    voucher_no: str
    amount: int = Field(..., ge=0)
    donated_at: datetime
    method: PaymentMethod
    reference_no: Optional[str] = None
    collected_by: int
    collector_name: Optional[str] = None
    status: DonationStatus
    cancel_reason: Optional[str] = None
    cancelled_by: Optional[int] = None
    cancelled_at: Optional[datetime] = None
    print_count: int = Field(default=0, ge=0)
    note: Optional[str] = None
    created_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_amount(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class DonationPage(PageMeta):
    """Danh sách phiếu đóng góp có phân trang."""
    items: List[Donation] = Field(default_factory=list)
