from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.property import Household, Resident
    from app.models.user import User


class ProfileChangeRequest(Base):
    """Bảng profile_change_requests (US-34): Đề nghị chỉnh sửa thông tin hộ / nhân khẩu từ Cổng cư dân."""
    __tablename__ = "profile_change_requests"

    __table_args__ = (
        CheckConstraint(
            "request_type IN ('UPDATE_RESIDENT', 'ADD_RESIDENT', 'UPDATE_HOUSEHOLD')",
            name="chk_pcr_request_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="chk_pcr_status",
        ),
        CheckConstraint(
            "status <> 'REJECTED' OR reject_reason IS NOT NULL",
            name="chk_pcr_reject_reason",
        ),
        CheckConstraint(
            "status = 'PENDING' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="chk_pcr_reviewed_meta",
        ),
        Index("ix_pcr_status", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    household_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("households.id"),
        nullable=False,
        index=True,
    )
    resident_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("residents.id"),
        nullable=True,
    )
    requested_by: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=False,
    )
    request_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )  # UPDATE_RESIDENT, ADD_RESIDENT, UPDATE_HOUSEHOLD
    proposed_data: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    evidence_files: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        server_default="PENDING",
        nullable=False,
    )  # PENDING, APPROVED, REJECTED
    reject_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id])
    resident: Mapped[Optional["Resident"]] = relationship("Resident", foreign_keys=[resident_id])
    requester: Mapped["User"] = relationship("User", foreign_keys=[requested_by])
    reviewer: Mapped[Optional["User"]] = relationship("User", foreign_keys=[reviewed_by])

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def apartment_code(self) -> Optional[str]:
        if not self.household or not self.household.occupancies:
            return None
        active_occ = next((occ for occ in self.household.occupancies if occ.end_date is None), None)
        if active_occ and active_occ.apartment:
            return active_occ.apartment.code
        return None
