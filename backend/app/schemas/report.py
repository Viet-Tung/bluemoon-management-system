from decimal import Decimal
from enum import Enum
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


def _coerce_vnd_int(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, (Decimal, float)):
        return int(round(v))
    return int(v)


class ReportFormat(str, Enum):
    """Định dạng dữ liệu xuất báo cáo hỗ trợ bởi API (US-21, US-26)."""
    JSON = "json"
    XLSX = "xlsx"
    PDF = "pdf"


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

    @field_validator("total_debt", mode="before")
    @classmethod
    def coerce_total_debt(cls, v: Any) -> int:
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
