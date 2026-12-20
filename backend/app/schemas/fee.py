from datetime import date, datetime
from enum import Enum
import math  # [SỬA] Thêm math để kiểm tra số hữu hạn (chặn NaN và Infinity)
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import PageMeta


class FeeGroup(str, Enum):
    MANAGEMENT = "MANAGEMENT"
    PARKING = "PARKING"
    UTILITY = "UTILITY"
    OTHER = "OTHER"


class CalcMethod(str, Enum):
    PER_M2 = "PER_M2"
    PER_HOUSEHOLD = "PER_HOUSEHOLD"
    PER_PERSON = "PER_PERSON"
    PER_VEHICLE = "PER_VEHICLE"
    METERED = "METERED"


class VehicleType(str, Enum):
    MOTORBIKE = "MOTORBIKE"
    CAR = "CAR"
    BICYCLE = "BICYCLE"


class FeeCycle(str, Enum):
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    YEARLY = "YEARLY"


class FeeStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class DiscountType(str, Enum):
    PERCENT = "PERCENT"
    AMOUNT = "AMOUNT"


class ExemptionStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


class FeeTierRate(BaseModel):
    """Bậc thang đơn giá tiện ích theo sản lượng (D-15, AC-38.3)."""
    model_config = ConfigDict(extra="ignore")

    tier_order: int = Field(..., ge=1, description="Thứ tự bậc (bắt đầu từ 1)")
    from_qty: int = Field(..., ge=0, description="Ngưỡng dưới sản lượng (kWh/m3)")
    to_qty: Optional[int] = Field(default=None, ge=1, description="Ngưỡng trên sản lượng (null = không giới hạn bậc cuối)")
    unit_price: int = Field(..., ge=0, description="Đơn giá của bậc (VNĐ)")

    @model_validator(mode="after")
    def validate_bounds(self) -> "FeeTierRate":
        if self.to_qty is not None and self.to_qty <= self.from_qty:
            raise ValueError("Ngưỡng trên (to_qty) phải lớn hơn ngưỡng dưới (from_qty).")
        return self


class FeeTypeBase(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    code: str = Field(..., min_length=1, max_length=50, description="Mã định danh khoản thu (VD: PQL, P_XE_MAY)")
    name: str = Field(..., min_length=1, max_length=255, description="Tên khoản thu")
    fee_group: FeeGroup = Field(..., description="Nhóm phí")
    calc_method: CalcMethod = Field(..., description="Phương pháp tính")
    unit_label: str = Field(..., min_length=1, max_length=50, description="Đơn vị tính (m2, hộ, người, xe, kWh, m3)")
    vehicle_type: Optional[VehicleType] = Field(default=None, description="Bắt buộc khi calc_method = PER_VEHICLE")
    is_mandatory: bool = Field(default=True, description="true: Khoản thu bắt buộc; false: Quỹ tự nguyện (AC-12.1, AC-12.3)")
    is_pass_through: bool = Field(default=False, description="Thu hộ: không gộp vào công nợ phí quản lý")
    provider_id: Optional[int] = Field(default=None, description="Nhà cung cấp dùng cho khoản thu hộ")
    cycle: FeeCycle = Field(default=FeeCycle.MONTHLY, description="Kỳ tính phí")
    due_day: Optional[int] = Field(default=None, ge=1, le=31, description="Hạn nộp phí hàng tháng (1-31)")
    description: Optional[str] = Field(default=None, description="Mô tả chi tiết")


class FeeTypeCreate(FeeTypeBase):
    """Schema tạo khoản thu mới (US-12)."""

    @field_validator("code", "name", "unit_label")
    @classmethod
    def check_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Trường không được để trống hoặc chỉ chứa khoảng trắng.")
        return s

    @model_validator(mode="after")
    def validate_vehicle_type(self) -> "FeeTypeCreate":
        if self.calc_method == CalcMethod.PER_VEHICLE and not self.vehicle_type:
            raise ValueError("vehicle_type bắt buộc khi calc_method là PER_VEHICLE")
        return self


class FeeTypeUpdate(BaseModel):
    """Schema cập nhật khoản thu (US-12). Tuân thủ 100% docs/openapi.yaml."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    code: Optional[str] = Field(default=None, min_length=1, max_length=50)
    name: Optional[str] = Field(default=None, max_length=255)
    calc_method: Optional[CalcMethod] = Field(default=None)
    unit_label: Optional[str] = Field(default=None, max_length=50)
    provider_id: Optional[int] = Field(default=None)
    cycle: Optional[FeeCycle] = Field(default=None)
    due_day: Optional[int] = Field(default=None, ge=1, le=31)
    description: Optional[str] = Field(default=None)

    @field_validator("code", "name", "unit_label")
    @classmethod
    def check_non_empty_if_present(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            s = v.strip()
            if not s:
                raise ValueError("Trường không được chỉ chứa khoảng trắng.")
            return s
        return v


class FeeType(BaseModel):
    """Schema chi tiết khoản thu trả về cho client."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    code: str
    name: str
    fee_group: FeeGroup
    calc_method: CalcMethod
    unit_label: str
    vehicle_type: Optional[VehicleType] = None
    is_mandatory: bool = True
    is_pass_through: bool = False
    provider_id: Optional[int] = None
    cycle: FeeCycle = FeeCycle.MONTHLY
    due_day: Optional[int] = None
    status: FeeStatus = FeeStatus.ACTIVE
    description: Optional[str] = None
    current_unit_price: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class FeeTypePage(PageMeta):
    """Phân trang danh sách khoản thu."""
    items: List[FeeType] = Field(default_factory=list)


class FeeRateCreate(BaseModel):
    """Dữ liệu yêu cầu tạo đơn giá hoặc biểu giá bậc thang cho khoản thu (US-14, AC-38.3)."""
    model_config = ConfigDict(extra="ignore")

    unit_price: Optional[int] = Field(default=None, ge=0, description="Đơn giá đồng giá (VNĐ); null nếu dùng tier_rates")
    effective_from: date = Field(..., description="Ngày bắt đầu có hiệu lực (YYYY-MM-DD)")
    tier_rates: Optional[List[FeeTierRate]] = Field(
        default=None,
        description="Biểu giá bậc thang tùy chọn theo D-15 (AC-38.3)",
    )

    @field_validator("unit_price", mode="before")
    @classmethod
    def convert_unit_price(cls, v):
        if v is None:
            return None
        if isinstance(v, bool):
            raise ValueError("Đơn giá phải là số nguyên hợp lệ.")
        if isinstance(v, float) and not v.is_integer():
            raise ValueError("Đơn giá VNĐ phải là số nguyên, không chứa phần thập phân.")
        try:
            return int(v)
        except (ValueError, TypeError):
            raise ValueError("Đơn giá phải là số nguyên hợp lệ.")

    @model_validator(mode="after")
    def validate_price_or_tiers(self) -> "FeeRateCreate":
        has_price = self.unit_price is not None
        has_tiers = bool(self.tier_rates)
        if has_price == has_tiers:
            raise ValueError("Phải cung cấp đúng một trong hai: `unit_price` hoặc danh sách `tier_rates` (AC-38.3).")
        if self.tier_rates:
            ordered = sorted(self.tier_rates, key=lambda t: (t.tier_order, t.from_qty))
            for idx, tier in enumerate(ordered):
                if idx < len(ordered) - 1:
                    if tier.to_qty is None:
                        raise ValueError("Chỉ bậc cuối cùng mới được để trống `to_qty`.")
                    if ordered[idx + 1].from_qty < tier.to_qty:
                        raise ValueError("Các bậc trong biểu giá bậc thang không được chồng lấn.")
            self.tier_rates = ordered
        return self


class FeeRate(BaseModel):
    """Thông tin đơn giá hoặc biểu giá bậc thang của khoản thu theo ngày hiệu lực (US-14)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int = Field(..., description="Mã định danh đơn giá")
    fee_type_id: int = Field(..., description="Mã khoản thu liên kết")
    unit_price: Optional[int] = Field(default=None, ge=0, description="Đơn giá đồng giá (VNĐ)")
    tier_rates: Optional[List[FeeTierRate]] = Field(default=None, description="Biểu giá bậc thang (nếu áp dụng)")
    effective_from: date = Field(..., description="Ngày bắt đầu có hiệu lực")
    effective_to: Optional[date] = Field(default=None, description="Ngày kết thúc hiệu lực (NULL = đang áp dụng)")
    created_by: Optional[int] = Field(default=None, description="ID người tạo bản ghi")
    created_at: datetime = Field(..., description="Thời gian tạo bản ghi")

    @field_validator("unit_price", mode="before")
    @classmethod
    def convert_unit_price(cls, v):
        if v is not None:
            return int(v)
        return v


class ExemptionCreate(BaseModel):
    """Dữ liệu yêu cầu tạo đề xuất chính sách miễn giảm phí (US-15, US-16)."""
    model_config = ConfigDict(extra="ignore")

    household_id: int = Field(..., gt=0, description="ID hộ gia đình được hưởng miễn giảm")
    fee_type_id: int = Field(..., gt=0, description="ID khoản thu được miễn giảm")
    discount_type: DiscountType = Field(..., description="Loại miễn giảm: PERCENT hoặc AMOUNT")
    discount_value: float = Field(..., ge=0.01, description="Giá trị miễn giảm (>= 0.01)")
    reason: str = Field(..., min_length=1, description="Lý do miễn giảm")
    decision_no: str = Field(..., min_length=1, max_length=100, description="Số quyết định miễn giảm (AC-16.2)")
    valid_from: date = Field(..., description="Ngày bắt đầu có hiệu lực (YYYY-MM-DD)")
    valid_to: Optional[date] = Field(default=None, description="Ngày kết thúc hiệu lực (NULL = không thời hạn)")

    @field_validator("reason", "decision_no")
    @classmethod
    def validate_required_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Trường dữ liệu bắt buộc không được để trống hoặc chỉ chứa khoảng trắng.")
        return s

    # [SỬA] Chặn NaN/Infinity bằng math.isfinite() và đưa kiểm tra <= 0 ra ngoài try/except để không bị nuốt thông báo lỗi
    @field_validator("discount_value", mode="before")
    @classmethod
    def check_discount_value_types(cls, v):
        if isinstance(v, bool):
            raise ValueError("Giá trị miễn giảm phải là số hợp lệ.")
        if v is not None:
            try:
                val = float(v)
            except (ValueError, TypeError):
                raise ValueError("Giá trị miễn giảm phải là số hợp lệ.")
            if not math.isfinite(val) or val < 0.01:
                raise ValueError("Giá trị miễn giảm phải là số hữu hạn từ 0.01 trở lên.")
            return val
        return v

    @model_validator(mode="after")
    def validate_discount_and_dates(self) -> "ExemptionCreate":
        if self.discount_type == DiscountType.PERCENT:
            if self.discount_value > 100:
                raise ValueError("Tỷ lệ miễn giảm theo phần trăm không được vượt quá 100%.")

        if self.discount_type == DiscountType.AMOUNT:
            if not self.discount_value.is_integer():
                raise ValueError("Số tiền miễn giảm VNĐ phải là số nguyên, không chứa phần thập phân.")

        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("Ngày kết thúc hiệu lực (valid_to) phải lớn hơn hoặc bằng ngày bắt đầu (valid_from).")

        return self


class ExemptionRevoke(BaseModel):
    """Payload BQT thu hồi chính sách miễn giảm (US-16, AC-16.4)."""
    model_config = ConfigDict(extra="ignore")

    reason: str = Field(..., min_length=1, max_length=1000, description="Lý do thu hồi chính sách miễn giảm")

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Lý do thu hồi không được để trống.")
        return s


class FeeExemption(BaseModel):
    """Chi tiết chính sách miễn giảm phí trả về cho client (US-15, US-16)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    fee_type_id: int
    household_code: Optional[str] = None
    fee_name: Optional[str] = None
    discount_type: DiscountType
    discount_value: float
    reason: str
    decision_no: Optional[str] = None
    created_by: Optional[int] = None
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    revoked_by: Optional[int] = None
    revoked_at: Optional[datetime] = None
    revoke_reason: Optional[str] = None
    valid_from: date
    valid_to: Optional[date] = None
    status: ExemptionStatus = ExemptionStatus.PENDING
    created_at: datetime
    updated_at: datetime

    @field_validator("discount_value", mode="before")
    @classmethod
    def convert_discount_value(cls, v):
        if v is not None:
            return float(v)
        return v


class FeeExemptionPage(PageMeta):
    """Phân trang danh sách chính sách miễn giảm phí."""
    items: List[FeeExemption] = Field(default_factory=list)
    total_exempted_amount: Optional[int] = Field(
        default=None,
        ge=0,
        description="Tổng số tiền miễn giảm thực tế khi truyền filter billing_period_id (AC-16.1)",
    )