from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.billing import BillingPeriod
from app.schemas.common import round_vnd
from app.schemas.donation import DonationCampaignStatus
from app.schemas.fee import FeeGroup
from app.schemas.residency import ExpiringStay, ResidencyEventType


def _coerce_vnd_int(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, (Decimal, float)):
        return int(round_vnd(v))
    return int(v)


def _coerce_optional_vnd_int(v: Any) -> Optional[int]:
    if v is None:
        return None
    return _coerce_vnd_int(v)


class ReportFormat(str, Enum):
    """Định dạng dữ liệu xuất báo cáo hỗ trợ bởi API (US-11, US-21, US-26, US-42)."""
    JSON = "json"
    XLSX = "xlsx"
    PDF = "pdf"


class DebtStatus(str, Enum):
    """Trạng thái nợ của hộ gia đình trên báo cáo công nợ (AC-21.1)."""
    UNPAID = "UNPAID"
    PARTIAL = "PARTIAL"
    OVERDUE = "OVERDUE"


class DebtRow(BaseModel):
    """Một dòng hộ gia đình còn công nợ trong báo cáo công nợ (US-21)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    household_id: int
    household_code: str
    apartment_code: Optional[str] = None
    head_name: Optional[str] = None
    head_phone: Optional[str] = None
    total_debt: int = Field(..., ge=0, description="Tổng số tiền nợ đọng (VNĐ)")
    unpaid_periods: int = Field(..., ge=0, description="Số kỳ thu còn nợ chưa thanh toán đủ")
    paid_amount: int = Field(default=0, ge=0, description="Số tiền đã nộp trên các hóa đơn còn nợ (VNĐ)")
    due_date: Optional[date] = Field(default=None, description="Hạn nộp sớm nhất của kỳ còn nợ")
    days_overdue: int = Field(default=0, ge=0, description="Số ngày đã quá hạn (>= 0)")
    is_overdue: bool = Field(default=False, description="True nếu đã quá hạn nộp")
    status: DebtStatus = Field(default=DebtStatus.UNPAID, description="Trạng thái nợ: UNPAID, PARTIAL hoặc OVERDUE")

    @field_validator("total_debt", "paid_amount", mode="before")
    @classmethod
    def coerce_vnd_fields(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class DebtReport(BaseModel):
    """Báo cáo danh sách các hộ nợ đọng (US-21, US-26)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    rows: List[DebtRow] = Field(default_factory=list)
    total_debt: int = Field(default=0, ge=0, description="Tổng công nợ toàn bộ danh sách (VNĐ)")

    @field_validator("total_debt", mode="before")
    @classmethod
    def coerce_total_debt(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class RevenueCategory(str, Enum):
    """Phân loại 3 luồng thu tài chính độc lập (US-24, D-02, D-14)."""
    MANDATORY_FEE = "MANDATORY_FEE"
    UTILITY_PASS_THROUGH = "UTILITY_PASS_THROUGH"
    VOLUNTARY_DONATION = "VOLUNTARY_DONATION"


class RevenueGroupBy(str, Enum):
    """Tiêu chí gom nhóm trên GET /reports/revenue."""
    MONTH = "month"
    FEE_TYPE = "fee_type"
    FEE_GROUP = "fee_group"
    REVENUE_CATEGORY = "revenue_category"


class RevenueRow(BaseModel):
    """Một dòng tổng hợp thu trong báo cáo doanh thu / biểu đồ Dashboard."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    period_month: Optional[date] = Field(default=None, description="Tháng thu (YYYY-MM-01)")
    revenue_category: RevenueCategory
    fee_type_id: Optional[int] = Field(default=None)
    fee_code: Optional[str] = Field(default=None)
    fee_name: Optional[str] = Field(default=None)
    fee_group: Optional[FeeGroup] = Field(default=None)
    campaign_id: Optional[int] = Field(default=None)
    campaign_name: Optional[str] = Field(default=None)
    receivable: Optional[int] = Field(default=None, ge=0, description="Phải thu (null với dòng quỹ tự nguyện)")
    collected: int = Field(..., ge=0, description="Thực thu (chỉ giao dịch VALID chưa hủy)")

    @field_validator("receivable", mode="before")
    @classmethod
    def coerce_receivable(cls, v: Any) -> Optional[int]:
        return _coerce_optional_vnd_int(v)

    @field_validator("collected", mode="before")
    @classmethod
    def coerce_collected(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class RevenueReport(BaseModel):
    """Báo cáo tổng thu tách biệt 3 luồng và thống kê kỳ thu (US-24, US-25, US-26)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    rows: List[RevenueRow] = Field(default_factory=list)
    total_receivable: int = Field(default=0, ge=0)
    total_collected: int = Field(default=0, ge=0)
    management_collected: int = Field(default=0, ge=0, description="Tổng thực thu phí quản lý/dịch vụ/gửi xe")
    utility_collected: int = Field(default=0, ge=0, description="Tổng thực thu hộ tiện ích")
    donation_collected: int = Field(default=0, ge=0, description="Tổng thực thu quỹ tự nguyện")
    paid_households_count: Optional[int] = Field(default=None, ge=0)
    partial_households_count: Optional[int] = Field(default=None, ge=0)
    unpaid_households_count: Optional[int] = Field(default=None, ge=0)
    total_debt: Optional[int] = Field(default=None, ge=0)
    collection_rate_pct: Optional[float] = Field(default=None, ge=0, le=100)

    @field_validator(
        "total_receivable",
        "total_collected",
        "management_collected",
        "utility_collected",
        "donation_collected",
        mode="before",
    )
    @classmethod
    def coerce_totals(cls, v: Any) -> int:
        return _coerce_vnd_int(v)

    @field_validator("total_debt", mode="before")
    @classmethod
    def coerce_optional_debt(cls, v: Any) -> Optional[int]:
        return _coerce_optional_vnd_int(v)


class CountBucket(BaseModel):
    """Cặp khóa - số lượng phục vụ thống kê cơ cấu nhân khẩu (US-27)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    key: str
    count: int = Field(..., ge=0)


class DemographicsReport(BaseModel):
    """Báo cáo thống kê cơ cấu nhân khẩu thường trú theo tuổi/giới tính (US-27)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    total_households: int = Field(default=0, ge=0)
    total_residents: int = Field(default=0, ge=0)
    by_gender: List[CountBucket] = Field(default_factory=list)
    by_age_group: List[CountBucket] = Field(default_factory=list)
    by_residence_status: List[CountBucket] = Field(default_factory=list)


class Dashboard(BaseModel):
    """Trang chủ điều hành tổng quan phân tách vai trò BQT & ACCOUNTANT (US-43, NFR-011)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    total_households: Optional[int] = Field(default=None, ge=0)
    total_residents: Optional[int] = Field(default=None, ge=0)
    current_period: Optional[BillingPeriod] = None
    receivable_current_period: int = Field(default=0, ge=0)
    collected_current_period: int = Field(default=0, ge=0)
    total_debt: int = Field(default=0, ge=0)
    expiring_stays_count: Optional[int] = Field(default=None, ge=0)
    pending_change_requests: Optional[int] = Field(default=None, ge=0)
    collection_rate_pct: float = Field(default=0.0, ge=0, le=100)
    monthly_revenue: List[RevenueRow] = Field(default_factory=list)
    expiring_stays: Optional[List[ExpiringStay]] = None

    @field_validator("receivable_current_period", "collected_current_period", "total_debt", mode="before")
    @classmethod
    def coerce_kpis(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class ResidencyReportStatus(str, Enum):
    """Trạng thái cư trú hiển thị trong báo cáo Công an DOC-03."""
    THUONG_TRU = "THUONG_TRU"
    TAM_TRU = "TAM_TRU"
    TAM_VANG = "TAM_VANG"
    DA_CHUYEN_DI = "DA_CHUYEN_DI"
    DA_QUA_DOI = "DA_QUA_DOI"


class ResidencyReportRow(BaseModel):
    """Một dòng nhân khẩu / tạm trú trên báo cáo định kỳ Công an khu vực mẫu DOC-03 (US-11)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    resident_id: Optional[int] = Field(default=None)
    household_code: str
    apartment_code: Optional[str] = Field(default=None)
    full_name: str
    date_of_birth: Optional[date] = Field(default=None)
    gender: Optional[str] = Field(default=None, pattern="^(NAM|NU|KHAC)$")
    cccd: Optional[str] = Field(default=None)
    relationship_to_head: Optional[str] = Field(default=None)
    residence_status: ResidencyReportStatus
    permanent_address: Optional[str] = Field(default=None)
    event_type: Optional[ResidencyEventType] = Field(default=None)
    effective_date: Optional[date] = Field(default=None)


class ResidencyReport(BaseModel):
    """Báo cáo tổng hợp nhân khẩu định kỳ Công an khu vực mẫu DOC-03 (US-11)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    from_date: date
    to_date: date
    permanent_count: int = Field(..., ge=0)
    temporary_stay_count: int = Field(..., ge=0)
    temporary_absence_count: int = Field(..., ge=0)
    increase_count: int = Field(..., ge=0)
    decrease_count: int = Field(..., ge=0)
    items: List[ResidencyReportRow] = Field(default_factory=list)


class DonationSettlementRow(BaseModel):
    """Một dòng quyết toán đợt vận động quỹ tự nguyện theo mẫu Phường/MTTQ (US-42)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    campaign_id: int
    campaign_code: str
    campaign_name: str
    start_date: Optional[date] = Field(default=None)
    end_date: Optional[date] = Field(default=None)
    status: DonationCampaignStatus
    contributing_households: int = Field(..., ge=0)
    valid_voucher_count: int = Field(..., ge=0)
    total_collected: int = Field(..., ge=0)

    @field_validator("total_collected", mode="before")
    @classmethod
    def coerce_collected(cls, v: Any) -> int:
        return _coerce_vnd_int(v)


class DonationSettlementReport(BaseModel):
    """Báo cáo tổng hợp & quyết toán quỹ vận động tự nguyện mẫu Phường (US-42)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    rows: List[DonationSettlementRow] = Field(default_factory=list)
    grand_total_collected: int = Field(default=0, ge=0)

    @field_validator("grand_total_collected", mode="before")
    @classmethod
    def coerce_grand_total(cls, v: Any) -> int:
        return _coerce_vnd_int(v)
