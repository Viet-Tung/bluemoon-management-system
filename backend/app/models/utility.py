from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.billing import UtilityReading
    from app.models.fee import FeeType, ServiceProvider
    from app.models.property import Household
    from app.models.user import User


class UtilitySubscription(Base, TimestampMixin):
    """Bảng utility_subscriptions (US-38): Đăng ký gói cước dịch vụ cố định theo hộ (Internet/truyền hình)."""
    __tablename__ = "utility_subscriptions"

    __table_args__ = (
        UniqueConstraint(
            "household_id",
            "provider_id",
            "fee_type_id",
            "effective_from",
            name="uq_utility_subscriptions_hh_prov_fee_date",
        ),
        CheckConstraint("monthly_fee >= 0", name="chk_utility_subscriptions_fee_nonneg"),
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="chk_utility_subscriptions_status"),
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
    provider_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("service_providers.id"),
        nullable=False,
        index=True,
    )
    fee_type_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("fee_types.id"),
        nullable=False,
        index=True,
    )
    package_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    monthly_fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        server_default="ACTIVE",
        nullable=False,
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )

    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id], lazy="joined")
    provider: Mapped["ServiceProvider"] = relationship("ServiceProvider", foreign_keys=[provider_id], lazy="joined")
    fee_type: Mapped["FeeType"] = relationship("FeeType", foreign_keys=[fee_type_id], lazy="joined")
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def provider_name(self) -> Optional[str]:
        return self.provider.name if self.provider else None


class UtilityBill(Base, TimestampMixin):
    """Bảng utility_bills (US-38, US-39): Hóa đơn thu hộ tiện ích tách biệt hoàn toàn khỏi kỳ thu bắt buộc."""
    __tablename__ = "utility_bills"

    __table_args__ = (
        UniqueConstraint(
            "household_id",
            "provider_id",
            "fee_type_id",
            "billing_month",
            name="uq_utility_bills_hh_prov_fee_month",
        ),
        CheckConstraint(
            "service_type IN ('ELECTRIC', 'WATER', 'INTERNET', 'OTHER')",
            name="chk_utility_bills_service_type",
        ),
        CheckConstraint("amount >= 0", name="chk_utility_bills_amount_nonneg"),
        CheckConstraint("paid_amount >= 0 AND paid_amount <= amount", name="chk_utility_bills_paid_range"),
        CheckConstraint("status IN ('UNPAID', 'PARTIAL', 'PAID')", name="chk_utility_bills_status"),
        CheckConstraint(
            "NOT (reading_id IS NOT NULL AND subscription_id IS NOT NULL)",
            name="chk_utility_bills_xor_source",
        ),
        Index("ix_utility_bills_provider_month", "provider_id", "billing_month"),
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
    provider_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("service_providers.id"),
        nullable=False,
    )
    fee_type_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("fee_types.id"),
        nullable=False,
    )
    service_type: Mapped[str] = mapped_column(String(20), nullable=False)
    billing_month: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reading_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("utility_readings.id"),
        unique=True,
        nullable=True,
    )
    subscription_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("utility_subscriptions.id"),
        nullable=True,
    )
    package_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consumption: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    tier_breakdown: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql"),
        nullable=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="UNPAID",
        server_default="UNPAID",
        nullable=False,
    )
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id], lazy="joined")
    provider: Mapped["ServiceProvider"] = relationship("ServiceProvider", foreign_keys=[provider_id], lazy="joined")
    fee_type: Mapped["FeeType"] = relationship("FeeType", foreign_keys=[fee_type_id], lazy="joined")
    reading: Mapped[Optional["UtilityReading"]] = relationship("UtilityReading", foreign_keys=[reading_id])
    subscription: Mapped[Optional["UtilitySubscription"]] = relationship(
        "UtilitySubscription",
        foreign_keys=[subscription_id],
    )

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def apartment_code(self) -> Optional[str]:
        if not self.household or not self.household.occupancies:
            return None
        active_occ = next((occ for occ in self.household.occupancies if occ.end_date is None), None)
        return active_occ.apartment.code if (active_occ and active_occ.apartment) else None

    @property
    def provider_name(self) -> Optional[str]:
        return self.provider.name if self.provider else None

    @property
    def fee_name(self) -> Optional[str]:
        return self.fee_type.name if self.fee_type else None

    @property
    def outstanding(self) -> int:
        return max(0, int(round(self.amount or 0)) - int(round(self.paid_amount or 0)))


class UtilityPayment(Base):
    """Bảng utility_payments (US-39): Biên lai thu hộ tiện ích riêng (đầu số TH...)."""
    __tablename__ = "utility_payments"

    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_utility_payments_amount_pos"),
        CheckConstraint("method IN ('CASH', 'BANK_TRANSFER')", name="chk_utility_payments_method"),
        CheckConstraint("status IN ('VALID', 'CANCELLED')", name="chk_utility_payments_status"),
        CheckConstraint("print_count >= 0", name="chk_utility_payments_print_nonneg"),
        CheckConstraint(
            "status = 'VALID' OR (cancel_reason IS NOT NULL AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL)",
            name="chk_utility_payments_cancel_meta",
        ),
        Index("ix_utility_payments_household", "household_id", "paid_at"),
        Index(
            "ix_utility_payments_valid",
            "provider_id",
            "paid_at",
            postgresql_where=text("status = 'VALID'"),
            sqlite_where=text("status = 'VALID'"),
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    receipt_no: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    household_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("households.id"),
        nullable=False,
    )
    provider_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("service_providers.id"),
        nullable=False,
    )
    billing_month: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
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
    )
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    print_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id], lazy="joined")
    provider: Mapped["ServiceProvider"] = relationship("ServiceProvider", foreign_keys=[provider_id], lazy="joined")
    collector: Mapped["User"] = relationship("User", foreign_keys=[collected_by], lazy="joined")
    canceller: Mapped[Optional["User"]] = relationship("User", foreign_keys=[cancelled_by])
    allocations: Mapped[List["UtilityPaymentAllocation"]] = relationship(
        "UtilityPaymentAllocation",
        back_populates="utility_payment",
        cascade="all, delete-orphan",
        order_by="UtilityPaymentAllocation.utility_bill_id",
        lazy="selectin",
    )

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def apartment_code(self) -> Optional[str]:
        if not self.household or not self.household.occupancies:
            return None
        active_occ = next((occ for occ in self.household.occupancies if occ.end_date is None), None)
        return active_occ.apartment.code if (active_occ and active_occ.apartment) else None

    @property
    def provider_name(self) -> Optional[str]:
        return self.provider.name if self.provider else None

    @property
    def collector_name(self) -> Optional[str]:
        return self.collector.full_name if self.collector else None


class UtilityPaymentAllocation(Base):
    """Bảng utility_payment_allocations (US-39): Chi tiết phân bổ biên lai thu hộ vào hóa đơn tiện ích."""
    __tablename__ = "utility_payment_allocations"

    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_utility_payment_alloc_amount_pos"),
        Index("ix_utility_alloc_bill", "utility_bill_id"),
    )

    utility_payment_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("utility_payments.id"),
        primary_key=True,
    )
    utility_bill_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("utility_bills.id"),
        primary_key=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    utility_payment: Mapped["UtilityPayment"] = relationship("UtilityPayment", back_populates="allocations")
    utility_bill: Mapped["UtilityBill"] = relationship("UtilityBill", foreign_keys=[utility_bill_id], lazy="joined")
