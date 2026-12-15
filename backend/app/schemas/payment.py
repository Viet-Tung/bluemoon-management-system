from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PageMeta


def _coerce_decimal_to_int(v: Any) -> int:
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


class PaymentMethod(str, Enum):
    """Phương thức thanh toán tại quầy thu ngân (US-19)."""
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"


class PaymentStatus(str, Enum):
    """Trạng thái biên lai thanh toán (US-19, US-22)."""
    VALID = "VALID"
    CANCELLED = "CANCELLED"


class CreditEntryType(str, Enum):
    """Loại bút toán trên sổ số dư có (credit) của hộ gia đình (US-19, US-22)."""
    OVERPAYMENT = "OVERPAYMENT"
    APPLIED = "APPLIED"
    REVERSAL = "REVERSAL"
    ADJUSTMENT = "ADJUSTMENT"


# =====================================================================
# CASHIER SEARCH & UNPAID DEBT ITEMS (US-18)
# =====================================================================

class DebtItem(BaseModel):
    """Một khoản phí chưa nộp đủ của hộ hiển thị tại quầy thu ngân (US-18)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    invoice_id: int
    invoice_item_id: int
    billing_period_id: int
    period_month: date
    fee_type_id: int
    fee_name: str
    net_amount: int = Field(..., ge=0)
    credit_applied: int = Field(default=0, ge=0)
    paid_amount: int = Field(..., ge=0)
    outstanding: int = Field(..., ge=0)
    status: str = Field(default="UNPAID")
    due_date: date
    days_overdue: int = Field(default=0, ge=0)

    @field_validator("net_amount", "credit_applied", "paid_amount", "outstanding", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return _coerce_decimal_to_int(v)


class CashierHousehold(BaseModel):
    """Thông tin hộ và công nợ trả về khi tra cứu nhanh tại quầy thu ngân (US-18)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    household_id: int
    household_code: str
    apartment_code: Optional[str] = None
    head_name: Optional[str] = None
    head_phone: Optional[str] = None
    total_debt: int = Field(default=0, ge=0)
    credit_balance: int = Field(default=0, ge=0)
    unpaid_items: List[DebtItem] = Field(default_factory=list)

    @field_validator("total_debt", "credit_balance", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return _coerce_decimal_to_int(v)


# =====================================================================
# PAYMENTS & ALLOCATIONS (US-19, US-22)
# =====================================================================

class PaymentAllocation(BaseModel):
    """Chi tiết phân bổ gạch nợ cho một khoản mục trên hóa đơn (AC-19.2)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    invoice_item_id: int = Field(..., ge=1, description="ID dòng khoản phí trên hóa đơn")
    amount: int = Field(..., ge=1, description="Số tiền gạch nợ cho khoản này (VNĐ, >= 1)")

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, v: Any) -> int:
        if isinstance(v, Decimal):
            return int(round(v))
        return _validate_strict_positive_vnd(v, "Số tiền gạch nợ")


class PaymentCreate(BaseModel):
    """Payload lập biên lai thu tiền & gạch nợ tại quầy (US-19)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., ge=1, description="ID hộ gia đình nộp tiền")
    amount: int = Field(..., ge=1, description="Tổng số tiền khách nộp (VNĐ, >= 1)")
    method: PaymentMethod = Field(..., description="Phương thức thanh toán: CASH hoặc BANK_TRANSFER")
    reference_no: Optional[str] = Field(default=None, max_length=100, description="Mã giao dịch ngân hàng (nếu chuyển khoản)")
    note: Optional[str] = Field(default=None, max_length=1000, description="Ghi chú thu tiền")
    allocations: Optional[List[PaymentAllocation]] = Field(
        default=None,
        description="Danh sách khoản phí chỉ định gạch nợ; bỏ trống để tự động gạch theo kỳ cũ nhất",
    )
    confirm_overpayment: bool = Field(
        default=False,
        description="Xác nhận đồng ý hạch toán phần nộp thừa vào Số dư có khi vượt tổng nợ (AC-19.5)",
    )
    paid_at: Optional[datetime] = Field(
        default=None,
        description="Thời điểm nộp tiền thực tế (mặc định thời điểm hiện tại, hữu ích cho sao kê chuyển khoản D-03)",
    )

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, v: Any) -> int:
        return _validate_strict_positive_vnd(v, "Tổng số tiền nộp")

    @field_validator("reference_no", "note")
    @classmethod
    def clean_optional_str(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_unique_allocation_items(self) -> "PaymentCreate":
        if self.allocations:
            seen = set()
            for alloc in self.allocations:
                if alloc.invoice_item_id in seen:
                    raise ValueError(
                        f"Trùng invoice_item_id={alloc.invoice_item_id} trong danh sách allocations."
                    )
                seen.add(alloc.invoice_item_id)
        return self


class PaymentCancel(BaseModel):
    """Payload hủy biên lai thu sai (US-22, AC-22.1)."""
    model_config = ConfigDict(extra="ignore")

    cancel_reason: str = Field(..., min_length=1, max_length=1000, description="Lý do hủy biên lai (bắt buộc)")

    @field_validator("cancel_reason")
    @classmethod
    def validate_cancel_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Lý do hủy biên lai không được để trống hoặc chỉ chứa khoảng trắng.")
        return cleaned


class Payment(BaseModel):
    """Thông tin biên lai điện tử trả về từ API (US-19, US-20, US-22)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    receipt_no: str
    household_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    head_name: Optional[str] = None
    paid_at: datetime
    amount: int = Field(..., ge=0)
    allocated_amount: int = Field(..., ge=0)
    credit_amount: int = Field(..., ge=0)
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
    allocations: List[PaymentAllocation] = Field(default_factory=list)
    created_at: datetime

    @field_validator("amount", "allocated_amount", "credit_amount", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return _coerce_decimal_to_int(v)


class PaymentPage(PageMeta):
    """Danh sách biên lai có phân trang."""
    items: List[Payment] = Field(default_factory=list, description="Danh sách biên lai thanh toán")


# =====================================================================
# HOUSEHOLD CREDIT LEDGER (US-19)
# =====================================================================

class CreditEntry(BaseModel):
    """Một bút toán trong sổ số dư có (credit) của hộ gia đình."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    entry_type: CreditEntryType
    amount: int = Field(..., description="Dương: tăng dư có, âm: trừ dư có (VNĐ)")
    payment_id: Optional[int] = None
    invoice_id: Optional[int] = None
    note: Optional[str] = None
    created_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return _coerce_decimal_to_int(v)


class HouseholdCredit(BaseModel):
    """Tổng số dư có hiện tại và lịch sử biến động credit của hộ (US-19)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    household_id: int
    credit_balance: int = Field(..., ge=0, description="Số dư có hiện tại (VNĐ)")
    entries: List[CreditEntry] = Field(default_factory=list)

    @field_validator("credit_balance", mode="before")
    @classmethod
    def coerce_vnd(cls, v: Any) -> int:
        return _coerce_decimal_to_int(v)
