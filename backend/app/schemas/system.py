from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PageMeta


class BackupJobType(str, Enum):
    """Loại tác vụ hệ thống."""
    BACKUP = "BACKUP"
    RESTORE = "RESTORE"


class BackupTriggerType(str, Enum):
    """Nguồn kích hoạt tác vụ sao lưu/phục hồi."""
    MANUAL = "MANUAL"
    SCHEDULED = "SCHEDULED"


class BackupStatus(str, Enum):
    """Trạng thái của tác vụ sao lưu/phục hồi CSDL."""
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class BackupJob(BaseModel):
    """Schema thông tin tiến trình sao lưu/phục hồi CSDL theo docs/openapi.yaml (US-45)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int = Field(..., description="Định danh duy nhất của tác vụ")
    job_type: BackupJobType = Field(default=BackupJobType.BACKUP, description="Loại tác vụ (BACKUP, RESTORE)")
    trigger_type: BackupTriggerType = Field(default=BackupTriggerType.MANUAL, description="Nguồn kích hoạt (MANUAL, SCHEDULED)")
    source_backup_id: Optional[int] = Field(default=None, description="ID bản sao lưu nguồn nếu là tác vụ RESTORE")
    status: str = Field(..., description="Trạng thái (QUEUED, RUNNING, SUCCEEDED, FAILED)")
    requested_by: Optional[int] = Field(default=None, description="ID người dùng yêu cầu (null nếu cronjob)")
    requested_at: datetime = Field(..., description="Thời điểm khởi tạo yêu cầu")
    finished_at: Optional[datetime] = Field(default=None, description="Thời điểm hoàn tất")
    size_bytes: Optional[int] = Field(default=None, ge=0, description="Dung lượng tệp sao lưu tính bằng bytes")
    storage_location: Optional[str] = Field(default=None, description="Vị trí lưu trữ bản sao lưu hoặc DB đích khi restore")
    expires_at: Optional[datetime] = Field(default=None, description="Thời điểm hết hạn lưu giữ bản sao lưu")
    error_message: Optional[str] = Field(default=None, description="Thông báo lỗi nếu FAILED")


class BackupJobPage(PageMeta):
    """Danh sách lịch sử sao lưu/phục hồi CSDL phân trang theo docs/openapi.yaml (US-45)."""
    items: List[BackupJob] = Field(default_factory=list, description="Danh sách các tác vụ")


class BackupPolicy(BaseModel):
    """Cấu hình lịch sao lưu tự động hằng ngày (US-45, AC-45.1)."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    cron_schedule: str = Field(default="0 2 * * *", description="Lịch chạy cron 5 trường (mặc định 02:00)")
    retention_days: int = Field(default=30, ge=30, description="Số ngày lưu giữ tối thiểu >= 30")
    storage_target: str = Field(..., min_length=1, description="Thư mục / volume lưu trữ độc lập")
    enabled: bool = Field(default=True, description="Bật/tắt lịch sao lưu tự động")
    updated_at: Optional[datetime] = Field(default=None, description="Thời điểm cập nhật gần nhất")


class BackupPolicyUpdate(BaseModel):
    """Payload cập nhật cấu hình sao lưu tự động (US-45)."""
    model_config = ConfigDict(extra="ignore")

    cron_schedule: Optional[str] = Field(default=None, description="Biểu thức cron 5 trường")
    retention_days: Optional[int] = Field(default=None, ge=30, description="Số ngày lưu giữ >= 30")
    storage_target: Optional[str] = Field(default=None, description="Đường dẫn lưu trữ độc lập")
    enabled: Optional[bool] = Field(default=None, description="Bật/tắt lịch tự động")

    @field_validator("cron_schedule")
    @classmethod
    def validate_cron(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        parts = cleaned.split(" ")
        if len(parts) != 5:
            raise ValueError("Biểu thức cron phải gồm đúng 5 trường (phút giờ ngày tháng thứ).")
        return cleaned

    @field_validator("storage_target")
    @classmethod
    def validate_storage_target(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Vị trí lưu trữ không được để trống.")
        return cleaned
