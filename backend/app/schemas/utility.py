from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PageMeta, PaymentMethod, PaymentStatus, round_vnd, validate_positive_vnd
from app.schemas.service_provider import ServiceType


class UtilitySubscriptionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class UtilityBillStatus(str, Enum):
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"
    PAID = "PAID"


class UtilityTierBreakdown(BaseModel):
    """Chi tiết tính tiền tiện ích theo từng bậc thang (AC-38.3, D-15)."""
    model_config = ConfigDict(extra="ignore")

    tier_order: int = Field(..., ge=1)
    from_qty: int = Field(..., ge=0)
    to_qty: Optional[int] = Field(default=None, ge=1)
    quantity: float = Field(..., ge=0)
    unit_price: int = Field(..., ge=0)
    amount: int = Field(..., ge=0)

    @field_validator("unit_price", "amount", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return round_vnd(v)


class UtilityReadingCreate(BaseModel):
    """Payload nhập chỉ số điện/nước theo tháng (tách biệt kỳ thu bắt buộc, US-38)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., ge=1)
    fee_type_id: int = Field(..., ge=1)
    billing_month: date = Field(..., description="Tháng ghi chỉ số (YYYY-MM-01)")
    previous_index: float = Field(..., ge=0)
    current_index: float = Field(..., ge=0)
    unit_price: Optional[int] = Field(default=None, ge=0)

    @field_validator("billing_month")
    @classmethod
    def validate_first_of_month(cls, v: date) -> date:
        if v.day != 1:
            raise ValueError("billing_month phải là ngày đầu tháng (YYYY-MM-01).")
        return v

    @model_validator(mode="after")
    def validate_indexes(self) -> "UtilityReadingCreate":
        if self.current_index < self.previous_index:
            raise ValueError("Chỉ số cuối kỳ (current_index) phải >= chỉ số đầu kỳ (previous_index).")
        return self


class UtilityReadingUpdate(BaseModel):
    """Payload sửa chỉ số điện/nước (US-38)."""
    model_config = ConfigDict(extra="ignore")

    previous_index: Optional[float] = Field(default=None, ge=0)
    current_index: Optional[float] = Field(default=None, ge=0)
    unit_price: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_indexes(self) -> "UtilityReadingUpdate":
        if (
            self.current_index is not None
            and self.previous_index is not None
            and self.current_index < self.previous_index
        ):
            raise ValueError("Chỉ số cuối kỳ (current_index) phải >= chỉ số đầu kỳ (previous_index).")
        return self


class UtilityReading(BaseModel):
    """Thông tin chỉ số điện/nước theo tháng (US-38)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    provider_id: Optional[int] = None
    fee_type_id: int
    billing_month: date
    previous_index: float = Field(..., ge=0)
    current_index: float = Field(..., ge=0)
    consumption: float = Field(..., ge=0)
    unit_price: Optional[int] = Field(default=None, ge=0)
    tier_breakdown: Optional[List[UtilityTierBreakdown]] = None
    amount: int = Field(..., ge=0)
    recorded_by: Optional[int] = None
    household_code: Optional[str] = None
    provider_name: Optional[str] = None
    fee_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_amount(cls, v: Any) -> int:
        return round_vnd(v)

    @field_validator("unit_price", mode="before")
    @classmethod
    def coerce_unit_price(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        return round_vnd(v)

    @field_validator("previous_index", "current_index", "consumption", mode="before")
    @classmethod
    def coerce_index(cls, v: Any) -> float:
        if isinstance(v, Decimal):
            return float(v)
        return float(v) if v is not None else 0.0


class UtilityReadingPage(PageMeta):
    items: List[UtilityReading] = Field(default_factory=list)
    total_pages: Optional[int] = None


class UtilitySubscriptionCreate(BaseModel):
    """Payload đăng ký gói cước Internet / dịch vụ tiện ích cố định (AC-38.4)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., ge=1)
    provider_id: int = Field(..., ge=1)
    fee_type_id: int = Field(..., ge=1)
    package_name: Optional[str] = Field(default=None, max_length=255)
    monthly_fee: Optional[int] = Field(default=None, ge=0)
    effective_from: date

    @field_validator("package_name")
    @classmethod
    def clean_package(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s if s else None


class UtilitySubscription(BaseModel):
    """Thông tin đăng ký gói cước tiện ích cố định theo hộ."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    provider_id: int
    fee_type_id: int
    package_name: Optional[str] = None
    monthly_fee: int = Field(..., ge=0)
    effective_from: date
    status: UtilitySubscriptionStatus = UtilitySubscriptionStatus.ACTIVE
    household_code: Optional[str] = None
    provider_name: Optional[str] = None
    created_at: Optional[datetime] = None

    @field_validator("monthly_fee", mode="before")
    @classmethod
    def coerce_fee(cls, v: Any) -> int:
        return round_vnd(v)


class UtilitySubscriptionPage(PageMeta):
    items: List[UtilitySubscription] = Field(default_factory=list)
    total_pages: Optional[int] = None


class UtilityBill(BaseModel):
    """Hóa đơn thu hộ tiện ích độc lập với kỳ thu bắt buộc (US-38, US-39)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    provider_id: int
    provider_name: Optional[str] = None
    fee_type_id: int
    fee_name: Optional[str] = None
    service_type: ServiceType
    billing_month: date
    reading_id: Optional[int] = None
    subscription_id: Optional[int] = None
    package_name: Optional[str] = None
    consumption: Optional[float] = None
    tier_breakdown: Optional[List[UtilityTierBreakdown]] = None
    amount: int = Field(..., ge=0)
    paid_amount: int = Field(default=0, ge=0)
    outstanding: int = Field(default=0, ge=0)
    status: UtilityBillStatus = UtilityBillStatus.UNPAID
    due_date: Optional[date] = None
    created_at: Optional[datetime] = None

    @field_validator("amount", "paid_amount", "outstanding", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return round_vnd(v)

    @field_validator("consumption", mode="before")
    @classmethod
    def coerce_consumption(cls, v: Any) -> Optional[float]:
        if v is None:
            return None
        return float(v)


class UtilityBillPage(PageMeta):
    items: List[UtilityBill] = Field(default_factory=list)
    total_pages: Optional[int] = None


class UtilityBillGenerate(BaseModel):
    """Payload tổng hợp hóa đơn thu hộ tiện ích theo tháng."""
    model_config = ConfigDict(extra="ignore")

    billing_month: date
    provider_id: Optional[int] = Field(default=None, ge=1)
    due_date: Optional[date] = None

    @field_validator("billing_month")
    @classmethod
    def validate_first_of_month(cls, v: date) -> date:
        if v.day != 1:
            raise ValueError("billing_month phải là ngày 1 của tháng (YYYY-MM-01).")
        return v


class UtilityBillGenerateResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    bills_created: int = Field(..., ge=0)
    total_amount: int = Field(..., ge=0)

    @field_validator("total_amount", mode="before")
    @classmethod
    def coerce_total(cls, v: Any) -> int:
        return round_vnd(v)


class UtilityPaymentAllocation(BaseModel):
    """Phân bổ thanh toán hóa đơn thu hộ (AC-39.1)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    utility_bill_id: int = Field(..., ge=1)
    amount: int = Field(..., ge=1)

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amt(cls, v: Any) -> int:
        if isinstance(v, Decimal):
            return int(round(v))
        return validate_positive_vnd(v, "Số tiền phân bổ thu hộ")


class UtilityPaymentCreate(BaseModel):
    """Payload ghi nhận thu hộ tiện ích tách biệt công nợ phí quản lý (US-39)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., ge=1)
    provider_id: int = Field(..., ge=1)
    amount: int = Field(..., ge=1)
    method: PaymentMethod
    reference_no: Optional[str] = Field(default=None, max_length=100)
    note: Optional[str] = Field(default=None, max_length=1000)
    paid_at: Optional[datetime] = None
    allocations: List[UtilityPaymentAllocation] = Field(..., min_length=1)

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amt(cls, v: Any) -> int:
        return validate_positive_vnd(v, "Tổng tiền thu hộ")

    @field_validator("reference_no", "note")
    @classmethod
    def clean_opt(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s if s else None

    @model_validator(mode="after")
    def validate_unique_bills(self) -> "UtilityPaymentCreate":
        seen = set()
        for a in self.allocations:
            if a.utility_bill_id in seen:
                raise ValueError(f"Trùng utility_bill_id={a.utility_bill_id} trong allocations.")
            seen.add(a.utility_bill_id)
        return self


class UtilityPayment(BaseModel):
    """Biên lai thu hộ tiện ích (đầu số TH...)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    receipt_no: str
    household_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    provider_id: int
    provider_name: Optional[str] = None
    billing_month: Optional[date] = None
    paid_at: datetime
    amount: int = Field(..., ge=0)
    method: PaymentMethod
    reference_no: Optional[str] = None
    collected_by: int
    collector_name: Optional[str] = None
    status: PaymentStatus
    cancel_reason: Optional[str] = None
    cancelled_by: Optional[int] = None
    cancelled_at: Optional[datetime] = None
    print_count: int = Field(default=0, ge=0)
    note: Optional[str] = None
    allocations: List[UtilityPaymentAllocation] = Field(default_factory=list)
    created_at: Optional[datetime] = None

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_amt(cls, v: Any) -> int:
        return round_vnd(v)


class UtilityPaymentPage(PageMeta):
    items: List[UtilityPayment] = Field(default_factory=list)
    total_pages: Optional[int] = None
