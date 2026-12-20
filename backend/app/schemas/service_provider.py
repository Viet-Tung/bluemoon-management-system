from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PageMeta


class ServiceType(str, Enum):
    """Loại dịch vụ của nhà cung cấp thu hộ (US-39)."""
    ELECTRIC = "ELECTRIC"
    WATER = "WATER"
    INTERNET = "INTERNET"
    OTHER = "OTHER"


class ProviderSettlementStatus(str, Enum):
    """Trạng thái đối soát thu hộ với nhà cung cấp (US-39)."""
    PENDING = "PENDING"
    RECONCILED = "RECONCILED"


class ServiceProviderCreate(BaseModel):
    """Payload thêm nhà cung cấp dịch vụ thu hộ (US-39)."""
    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1, max_length=255, description="Tên nhà cung cấp (VD: EVN Hà Nội)")
    service_type: ServiceType = Field(..., description="Loại dịch vụ: ELECTRIC, WATER, INTERNET, OTHER")
    contact: Optional[str] = Field(default=None, max_length=500, description="Thông tin liên hệ / số tài khoản")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Tên nhà cung cấp không được để trống hoặc chỉ chứa khoảng trắng.")
        return cleaned

    @field_validator("contact")
    @classmethod
    def clean_contact(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class ServiceProvider(BaseModel):
    """Thông tin nhà cung cấp trả về từ API (US-39)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    name: str
    service_type: ServiceType
    contact: Optional[str] = None
    is_active: bool = True


class ServiceProviderPage(PageMeta):
    """Danh sách nhà cung cấp có phân trang."""
    items: List[ServiceProvider] = Field(default_factory=list, description="Danh sách nhà cung cấp")


class ProviderSettlementReconcile(BaseModel):
    """Payload ghi nhận đã nộp lại tiền thu hộ cho nhà cung cấp (US-39)."""
    model_config = ConfigDict(extra="ignore")

    amount_remitted: int = Field(..., ge=0, description="Số tiền đã chuyển trả nhà cung cấp (VNĐ, nguyên không âm)")
    remitted_date: date = Field(..., description="Ngày chuyển trả nhà cung cấp")
    note: Optional[str] = Field(default=None, max_length=1000, description="Ghi chú / số ủy nhiệm chi")

    @field_validator("amount_remitted", mode="before")
    @classmethod
    def validate_amount_remitted_strict_int(cls, v: Any) -> int:
        if isinstance(v, bool):
            raise ValueError("Số tiền chuyển trả phải là số nguyên VNĐ hợp lệ, không được là boolean.")
        if isinstance(v, float):
            raise ValueError("Số tiền chuyển trả phải là số nguyên VNĐ (không chấp nhận số thập phân).")
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped.isdigit():
                raise ValueError("Số tiền chuyển trả phải là số nguyên VNĐ không âm.")
            return int(stripped)
        if not isinstance(v, int):
            raise ValueError("Số tiền chuyển trả phải là số nguyên VNĐ.")
        return v

    @field_validator("note")
    @classmethod
    def clean_note(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class ProviderSettlementCreate(BaseModel):
    """Payload lập bảng đối soát nhà cung cấp cuối tháng (US-39)."""
    model_config = ConfigDict(extra="ignore")

    provider_id: int = Field(..., ge=1, description="ID nhà cung cấp")
    billing_month: date = Field(..., description="Tháng đối soát (YYYY-MM-01)")

    @field_validator("billing_month")
    @classmethod
    def validate_billing_month(cls, v: date) -> date:
        if v.day != 1:
            raise ValueError("billing_month phải là ngày đầu tháng (YYYY-MM-01).")
        return v


class ProviderSettlement(BaseModel):
    """Thông tin bản ghi đối soát thu hộ theo tháng và nhà cung cấp (US-39)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    provider_id: int
    provider_name: Optional[str] = None
    billing_month: date
    total_collected: int = Field(..., ge=0, description="Tổng tiền thu hộ đã thu từ cư dân trong tháng (VNĐ)")
    amount_remitted: int = Field(..., ge=0, description="Số tiền đã chuyển trả nhà cung cấp (VNĐ)")
    amount_to_remit: int = Field(default=0, ge=0, description="Số tiền còn phải chuyển cho nhà cung cấp (VNĐ)")
    remitted_date: Optional[date] = None
    status: ProviderSettlementStatus
    note: Optional[str] = None

    @field_validator("total_collected", "amount_remitted", "amount_to_remit", mode="before")
    @classmethod
    def coerce_numeric_to_vnd_int(cls, v: Any) -> int:
        if v is None:
            return 0
        if isinstance(v, Decimal):
            return int(round(v))
        if isinstance(v, float):
            return int(round(v))
        return int(v)


class ProviderSettlementPage(PageMeta):
    """Danh sách đối soát thu hộ có phân trang."""
    items: List[ProviderSettlement] = Field(default_factory=list, description="Danh sách đối soát thu hộ")
