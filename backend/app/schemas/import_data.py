from typing import List
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ErrorDetail
from app.schemas.household import ResidentAccount


class ImportPreviewResult(BaseModel):
    """Schema kết quả kiểm tra trước khi nhập Excel (US-04, AC-04.1)."""
    model_config = ConfigDict(extra="ignore")

    total_rows: int = Field(..., ge=0, description="Tổng số dòng dữ liệu trong file")
    valid_rows: int = Field(..., ge=0, description="Số dòng hợp lệ")
    error_rows: int = Field(..., ge=0, description="Số dòng có lỗi")
    errors: List[ErrorDetail] = Field(default_factory=list, description="Danh sách lỗi chi tiết theo từng dòng")


class ImportResult(BaseModel):
    """Schema kết quả import file Excel theo OpenAPI specification."""
    model_config = ConfigDict(extra="ignore")

    total_rows: int = Field(..., ge=0, description="Tổng số dòng dữ liệu trong file")
    imported_rows: int = Field(..., ge=0, description="Số dòng đã import thành công vào hệ thống")
    households_created: int = Field(default=0, ge=0, description="Số hộ gia đình đã tạo")
    residents_created: int = Field(default=0, ge=0, description="Số nhân khẩu đã tạo")
    created_accounts: List[ResidentAccount] = Field(
        default_factory=list,
        description="Danh sách tài khoản Cư dân tự động khởi tạo theo D-12 (AC-04.3)",
    )
