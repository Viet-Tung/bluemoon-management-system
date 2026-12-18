from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
import math
from typing import Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class PaymentMethod(str, Enum):
    """Phương thức thanh toán (CASH hoặc BANK_TRANSFER)."""
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"


class PaymentStatus(str, Enum):
    """Trạng thái chứng từ thu tiền (VALID hoặc CANCELLED)."""
    VALID = "VALID"
    CANCELLED = "CANCELLED"


def round_vnd(v: Any) -> Any:
    """Làm tròn an toàn giá trị Numeric/Decimal/float sang int VNĐ."""
    if v is None:
        return 0
    if isinstance(v, Decimal) and v.is_finite():
        return int(v.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if isinstance(v, float):
        d = Decimal(str(v))
        if d.is_finite():
            return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if isinstance(v, int) and not isinstance(v, bool):
        return v
    return int(v)


def validate_positive_vnd(v: Any, field_label: str) -> int:
    """Kiểm chuẩn số tiền nguyên dương VNĐ."""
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


class ErrorDetail(BaseModel):
    """Chi tiết lỗi tại từng trường hoặc từng dòng import."""
    model_config = ConfigDict(extra="ignore")

    field: Optional[str] = Field(default=None, description="Tên trường dữ liệu bị lỗi")
    message: str = Field(..., description="Chi tiết nguyên nhân lỗi")
    row: Optional[int] = Field(default=None, description="Số dòng nếu phát sinh khi import file")


class Error(BaseModel):
    """Cấu trúc lỗi chuẩn hóa 100% theo docs/API_CONTRACT.md (Chương 1.2)."""
    model_config = ConfigDict(extra="ignore")

    code: str = Field(..., description="Mã lỗi dạng SNAKE_CASE", json_schema_extra={"example": "VALIDATION_ERROR"})
    message: str = Field(..., description="Mô tả thân thiện với người dùng")
    details: List[ErrorDetail] = Field(default_factory=list, description="Danh sách chi tiết lỗi")


class PageMeta(BaseModel):
    """Thông tin phân trang chuẩn theo docs/openapi.yaml."""
    model_config = ConfigDict(extra="ignore")

    page: int = Field(default=1, ge=1, description="Trang hiện tại")
    page_size: int = Field(default=20, ge=1, le=100, description="Kích thước trang")
    total: int = Field(default=0, ge=0, description="Tổng số bản ghi")
    total_pages: Optional[int] = Field(default=None, ge=0, description="Tổng số trang")

    @model_validator(mode="after")
    def _ensure_total_pages(self) -> "PageMeta":
        if self.total_pages is None:
            self.total_pages = math.ceil(self.total / self.page_size) if self.page_size > 0 else 0
        return self
