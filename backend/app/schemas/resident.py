from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import PageMeta
from app.schemas.residency import ResidencyEventCreate


def _validate_cccd(v: Optional[str]) -> Optional[str]:
    if v is not None and v.strip() != "":
        v = v.strip()
        if not v.isdigit() or len(v) not in (9, 12):
            raise ValueError("CCCD/CMND phải gồm 9 hoặc 12 chữ số hợp lệ.")
        return v
    return None


class ResidentBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    date_of_birth: date
    gender: str = Field(..., pattern="^(NAM|NU|KHAC)$")
    cccd: Optional[str] = Field(None, max_length=20)
    no_cccd_reason: Optional[str] = Field(None, max_length=500)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    permanent_address: Optional[str] = Field(None, max_length=500)
    relationship_to_head: Optional[str] = Field(None, max_length=100)
    is_head: bool = False


class ResidentCreate(ResidentBase):
    permanent_address: str = Field(..., min_length=1, max_length=500)
    relationship_to_head: str = Field(..., min_length=1, max_length=100)
    arrival_event: Optional[ResidencyEventCreate] = Field(
        default=None,
        description="Tùy chọn ghi nhận đồng thời biến động CHUYEN_DEN/SINH (AC-07.1)",
    )

    @field_validator("cccd")
    @classmethod
    def validate_cccd(cls, v: Optional[str]) -> Optional[str]:
        return _validate_cccd(v)

    @field_validator("permanent_address", "relationship_to_head")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Trường dữ liệu bắt buộc không được để trống.")
        return s

    @field_validator("no_cccd_reason")
    @classmethod
    def clean_no_cccd_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s if s else None


class ResidentUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=255)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(None, pattern="^(NAM|NU|KHAC)$")
    cccd: Optional[str] = Field(None, max_length=20)
    no_cccd_reason: Optional[str] = Field(None, max_length=500)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    permanent_address: Optional[str] = Field(None, max_length=500)
    relationship_to_head: Optional[str] = Field(None, max_length=100)

    @field_validator("cccd")
    @classmethod
    def validate_cccd(cls, v: Optional[str]) -> Optional[str]:
        return _validate_cccd(v)

    @field_validator("no_cccd_reason", "permanent_address")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s if s else None


class ResidentResponse(ResidentBase):
    id: int
    household_id: int
    residence_status: str
    status_effective_date: Optional[date] = None
    status_reason: Optional[str] = None
    is_deleted: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResidentPage(PageMeta):
    items: List[ResidentResponse] = Field(default_factory=list, description="Danh sách nhân khẩu")
