from datetime import date, datetime
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.property import Apartment, Household, Resident
    from app.models.user import User


class TemporaryResidence(Base, TimestampMixin):
    """Bảng temporary_residences (US-08, US-09): Đăng ký tạm trú cho người thuê / khách ở dài ngày."""
    __tablename__ = "temporary_residences"

    __table_args__ = (
        CheckConstraint(
            "gender IS NULL OR gender IN ('NAM', 'NU', 'KHAC')",
            name="chk_temp_res_gender",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'EXPIRED', 'ENDED')",
            name="chk_temp_res_status",
        ),
        CheckConstraint(
            "end_date > start_date",
            name="chk_temp_res_end_gt_start",
        ),
        CheckConstraint(
            "(cccd IS NOT NULL AND trim(cccd) <> '') OR "
            "(no_cccd_reason IS NOT NULL AND trim(no_cccd_reason) <> '')",
            name="chk_temp_res_cccd_or_reason",
        ),
        Index(
            "ix_temp_res_expiry",
            "end_date",
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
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
    apartment_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("apartments.id"),
        nullable=False,
        index=True,
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # NAM, NU, KHAC
    cccd: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    no_cccd_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    permanent_address: Mapped[str] = mapped_column(Text, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        server_default="ACTIVE",
        nullable=False,
    )  # ACTIVE, EXPIRED, ENDED
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id])
    apartment: Mapped["Apartment"] = relationship("Apartment", foreign_keys=[apartment_id])
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])
    events: Mapped[List["ResidencyEvent"]] = relationship(
        "ResidencyEvent",
        back_populates="temporary_residence",
    )

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def apartment_code(self) -> Optional[str]:
        return self.apartment.code if self.apartment else None


class TemporaryAbsence(Base, TimestampMixin):
    """Bảng temporary_absences (US-09, US-10): Đăng ký tạm vắng có thời hạn cho nhân khẩu thường trú."""
    __tablename__ = "temporary_absences"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'EXPIRED', 'ENDED', 'RETURNED')",
            name="chk_temp_abs_status",
        ),
        CheckConstraint(
            "end_date >= start_date",
            name="chk_temp_abs_end_ge_start",
        ),
        Index(
            "ix_temp_abs_expiry",
            "end_date",
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    resident_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("residents.id"),
        nullable=False,
        index=True,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    destination: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        server_default="ACTIVE",
        nullable=False,
    )  # ACTIVE, EXPIRED, ENDED, RETURNED
    returned_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    resident: Mapped["Resident"] = relationship("Resident", foreign_keys=[resident_id])
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    @property
    def resident_name(self) -> Optional[str]:
        return self.resident.full_name if self.resident else None

    @property
    def household_id(self) -> Optional[int]:
        return self.resident.household_id if self.resident else None

    @property
    def household_code(self) -> Optional[str]:
        if self.resident and self.resident.household:
            return self.resident.household.household_code
        return None


class ResidencyEvent(Base):
    """Bảng residency_events (US-07, US-11): Lịch sử biến động cư trú kèm ngày hiệu lực."""
    __tablename__ = "residency_events"

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('CHUYEN_DEN', 'CHUYEN_DI', 'SINH', 'QUA_DOI', 'TAM_TRU', 'TAM_VANG', 'TRO_VE')",
            name="chk_residency_events_type",
        ),
        CheckConstraint(
            "(resident_id IS NOT NULL AND temporary_residence_id IS NULL) OR "
            "(resident_id IS NULL AND temporary_residence_id IS NOT NULL)",
            name="chk_residency_events_xor_subject",
        ),
        Index("ix_events_date", "effective_date", "event_type"),
        Index("ix_events_resident", "resident_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    resident_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("residents.id"),
        nullable=True,
    )
    temporary_residence_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("temporary_residences.id"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    resident: Mapped[Optional["Resident"]] = relationship(
        "Resident",
        foreign_keys=[resident_id],
        lazy="joined",
    )
    temporary_residence: Mapped[Optional["TemporaryResidence"]] = relationship(
        "TemporaryResidence",
        back_populates="events",
        foreign_keys=[temporary_residence_id],
        lazy="joined",
    )
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by], lazy="joined")

    @property
    def resident_name(self) -> Optional[str]:
        if self.resident:
            return self.resident.full_name
        if self.temporary_residence:
            return self.temporary_residence.full_name
        return None

    @property
    def created_by_name(self) -> Optional[str]:
        return self.creator.full_name if self.creator else None
