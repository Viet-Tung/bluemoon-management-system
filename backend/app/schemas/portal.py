from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.billing import Invoice as InvoiceSchema
from app.schemas.common import PageMeta
from app.schemas.household import Household
from app.schemas.residency import ResidencyEvent, TemporaryAbsence, TemporaryStay
from app.schemas.resident import ResidentResponse
from app.schemas.vehicle import Vehicle


class ChangeRequestType(str, Enum):
    """Loại đề nghị chỉnh sửa thông tin từ Cổng cư dân (US-34)."""
    UPDATE_RESIDENT = "UPDATE_RESIDENT"
    ADD_RESIDENT = "ADD_RESIDENT"
    UPDATE_HOUSEHOLD = "UPDATE_HOUSEHOLD"


class ChangeRequestStatus(str, Enum):
    """Trạng thái xử lý đề nghị chỉnh sửa (US-34)."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class PortalHousehold(BaseModel):
    """Thông tin hộ gia đình, nhân khẩu, cư trú và phương tiện của cư dân đang đăng nhập (US-33, ADR-005)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    household: Household = Field(..., description="Thông tin hộ gia đình và căn hộ đang cư trú")
    residents: List[ResidentResponse] = Field(
        default_factory=list,
        description="Danh sách nhân khẩu thuộc hộ (không gồm bản ghi đã xóa mềm)",
    )
    temporary_stays: List[TemporaryStay] = Field(
        default_factory=list,
        description="Danh sách tạm trú gắn với hộ/căn hộ (US-33, AC-33.1)",
    )
    temporary_absences: List[TemporaryAbsence] = Field(
        default_factory=list,
        description="Danh sách tạm vắng của nhân khẩu thuộc hộ (US-33, AC-33.1)",
    )
    residency_events: List[ResidencyEvent] = Field(
        default_factory=list,
        description="Lịch sử biến động cư trú của hộ (US-33, AC-33.1)",
    )
    vehicles: List[Vehicle] = Field(
        default_factory=list,
        description="Danh sách phương tiện đang hoạt động (ACTIVE) đã đăng ký của hộ (ADR-005)",
    )


class PortalInvoicePage(PageMeta):
    """Trang danh sách giấy báo phí kèm tổng công nợ & số dư có của hộ (US-35)."""
    items: List[InvoiceSchema] = Field(default_factory=list)
    total_debt: int = Field(default=0, ge=0, description="Tổng nợ hiện tại của hộ (VNĐ)")
    credit_balance: int = Field(default=0, ge=0, description="Số dư có hiện tại (VNĐ)")


class EvidenceUploadResult(BaseModel):
    """Kết quả tải lên tệp minh chứng cho đề nghị chỉnh sửa hồ sơ (US-34)."""
    model_config = ConfigDict(extra="ignore")

    file_url: str
    file_name: str


class ChangeRequestCreate(BaseModel):
    """Payload cư dân gửi đề nghị chỉnh sửa thông tin hộ / nhân khẩu (US-34, AC-34.1)."""
    model_config = ConfigDict(extra="ignore")

    request_type: ChangeRequestType = Field(
        ...,
        description="Loại yêu cầu: UPDATE_RESIDENT, ADD_RESIDENT, UPDATE_HOUSEHOLD",
    )
    resident_id: Optional[int] = Field(
        default=None,
        ge=1,
        description="Bắt buộc khi request_type = UPDATE_RESIDENT; để trống với các loại khác",
    )
    proposed_data: Dict[str, Any] = Field(
        ...,
        description="Đối tượng chứa các trường thông tin đề nghị cập nhật hoặc thêm mới",
    )
    evidence_files: Optional[List[str]] = Field(
        default=None,
        max_length=20,
        description="Danh sách đường dẫn / tên tệp minh chứng đính kèm",
    )

    @field_validator("evidence_files")
    @classmethod
    def clean_evidence_files(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned: List[str] = []
        for item in v:
            s = item.strip()
            if not s:
                continue
            if len(s) > 2048:
                raise ValueError("Mỗi đường dẫn/tên tệp minh chứng tối đa 2048 ký tự.")
            cleaned.append(s)
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_request_shape(self) -> "ChangeRequestCreate":
        if not self.proposed_data:
            raise ValueError("Dữ liệu đề nghị chỉnh sửa (proposed_data) không được để trống.")
        if self.request_type == ChangeRequestType.UPDATE_RESIDENT and self.resident_id is None:
            raise ValueError("Bắt buộc cung cấp resident_id khi request_type là UPDATE_RESIDENT.")
        if (
            self.request_type in (ChangeRequestType.ADD_RESIDENT, ChangeRequestType.UPDATE_HOUSEHOLD)
            and self.resident_id is not None
        ):
            raise ValueError(f"Không truyền resident_id khi request_type là {self.request_type.value}.")
        return self


class ChangeRequestReject(BaseModel):
    """Payload BQT từ chối đề nghị chỉnh sửa (US-34, AC-34.3)."""
    model_config = ConfigDict(extra="ignore")

    reject_reason: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Lý do từ chối đề nghị chỉnh sửa (bắt buộc)",
    )

    @field_validator("reject_reason")
    @classmethod
    def validate_reject_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Lý do từ chối không được để trống hoặc chỉ chứa khoảng trắng.")
        return cleaned


class ChangeRequest(BaseModel):
    """Thông tin chi tiết một đề nghị chỉnh sửa trả về từ API (US-34)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    household_id: int
    household_code: Optional[str] = None
    apartment_code: Optional[str] = None
    resident_id: Optional[int] = None
    requested_by: int
    request_type: ChangeRequestType
    proposed_data: Dict[str, Any]
    evidence_files: List[str] = Field(default_factory=list)
    status: ChangeRequestStatus
    reject_reason: Optional[str] = None
    reviewed_by: Optional[int] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

    @field_validator("evidence_files", mode="before")
    @classmethod
    def normalize_evidence_files(cls, v: Any) -> List[str]:
        if v is None:
            return []
        return list(v)


class ChangeRequestPage(PageMeta):
    """Danh sách đề nghị chỉnh sửa có phân trang."""
    items: List[ChangeRequest] = Field(
        default_factory=list,
        description="Danh sách đề nghị chỉnh sửa thông tin",
    )
