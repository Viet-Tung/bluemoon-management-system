from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.property import Household
    from app.models.user import User


class DonationCampaign(Base, TimestampMixin):
    """Bảng donation_campaigns (US-40): Đợt vận động đóng góp tự nguyện (tách biệt công nợ bắt buộc)."""
    __tablename__ = "donation_campaigns"

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'CLOSED')",
            name="chk_donation_campaigns_status",
        ),
        CheckConstraint(
            "end_date >= start_date",
            name="chk_donation_campaigns_date_range",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        server_default="ACTIVE",
        nullable=False,
    )  # ACTIVE, CLOSED
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])
    donations: Mapped[List["Donation"]] = relationship(
        "Donation",
        back_populates="campaign",
        cascade="all, delete-orphan",
    )


class Donation(Base):
    """Bảng donations (US-41, AC-40.1, WL-026): Ghi nhận khoản đóng góp tự nguyện của hộ gia đình."""
    __tablename__ = "donations"

    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_donations_amount_pos"),
        CheckConstraint("method IN ('CASH', 'BANK_TRANSFER')", name="chk_donations_method"),
        CheckConstraint("status IN ('VALID', 'CANCELLED')", name="chk_donations_status"),
        CheckConstraint(
            "status = 'VALID' OR (cancel_reason IS NOT NULL AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL)",
            name="chk_donations_cancel_meta",
        ),
        CheckConstraint("print_count >= 0", name="chk_donations_print_count_nonneg"),
        Index(
            "ix_donations_campaign",
            "campaign_id",
            postgresql_where=text("status = 'VALID'"),
            sqlite_where=text("status = 'VALID'"),
        ),
        Index("ix_donations_household", "household_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    campaign_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("donation_campaigns.id"),
        nullable=False,
    )
    household_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("households.id"),
        nullable=False,
    )
    voucher_no: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    donated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    method: Mapped[str] = mapped_column(String(20), nullable=False)  # CASH, BANK_TRANSFER
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    collected_by: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="VALID",
        server_default="VALID",
        nullable=False,
    )  # VALID, CANCELLED
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    print_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
    )
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    campaign: Mapped["DonationCampaign"] = relationship(
        "DonationCampaign",
        back_populates="donations",
    )
    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id])
    collector: Mapped["User"] = relationship("User", foreign_keys=[collected_by])
    canceller: Mapped[Optional["User"]] = relationship("User", foreign_keys=[cancelled_by])

    @property
    def campaign_name(self) -> Optional[str]:
        return self.campaign.name if self.campaign else None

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

    @property
    def collector_name(self) -> Optional[str]:
        return self.collector.full_name if self.collector else None
