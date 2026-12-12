from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.billing import BillingPeriod
    from app.models.user import User


class ServiceProvider(Base):
    """Bảng service_providers (US-39): Nhà cung cấp dịch vụ thu hộ (điện, nước, internet...)."""
    __tablename__ = "service_providers"

    __table_args__ = (
        CheckConstraint(
            "service_type IN ('ELECTRIC', 'WATER', 'INTERNET', 'OTHER')",
            name="chk_service_providers_type",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    service_type: Mapped[str] = mapped_column(String(50), nullable=False)
    contact: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)


class FeeType(Base, TimestampMixin):
    """Bảng fee_types (US-12, US-13): Khoản thu bắt buộc trong danh mục phí."""
    __tablename__ = "fee_types"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True
    )
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    fee_group: Mapped[str] = mapped_column(String(50), nullable=False)  # MANAGEMENT, PARKING, UTILITY, OTHER
    calc_method: Mapped[str] = mapped_column(String(50), nullable=False)  # PER_M2, PER_HOUSEHOLD, PER_PERSON, PER_VEHICLE, METERED
    unit_label: Mapped[str] = mapped_column(String(50), nullable=False)  # m2, hộ, người, xe, kWh, m3...
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # MOTORBIKE, CAR, BICYCLE
    is_pass_through: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provider_id: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("service_providers.id"),
        nullable=True
    )
    cycle: Mapped[str] = mapped_column(String(50), default="MONTHLY", nullable=False)  # MONTHLY, QUARTERLY, YEARLY
    due_day: Mapped[Optional[int]] = mapped_column(SmallInteger, nullable=True)  # 1..31
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False)  # ACTIVE, INACTIVE
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True
    )

    rates: Mapped[List["FeeRate"]] = relationship(
        "FeeRate",
        back_populates="fee_type",
        cascade="all, delete-orphan",
        order_by="desc(FeeRate.effective_from)",
    )

    @property
    def current_unit_price(self) -> Optional[int]:
        return getattr(self, "_current_unit_price", None)

    @current_unit_price.setter
    def current_unit_price(self, val: Optional[int]):
        self._current_unit_price = val


class FeeRate(Base):
    """Bảng fee_rates (US-14): Lịch sử đơn giá theo ngày hiệu lực."""
    __tablename__ = "fee_rates"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    fee_type_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("fee_types.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    unit_price: Mapped[float] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )
    effective_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )
    effective_to: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        index=True,
    )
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

    fee_type: Mapped["FeeType"] = relationship("FeeType", back_populates="rates")


class FeeExemption(Base, TimestampMixin):
    """Bảng fee_exemptions (US-15, US-16): Chính sách miễn giảm theo hộ + khoản thu + thời hạn."""
    __tablename__ = "fee_exemptions"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    household_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fee_type_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("fee_types.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    discount_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )  # PERCENT, AMOUNT
    discount_value: Mapped[float] = mapped_column(
        Numeric(14, 2),
        nullable=False,
    )  # PERCENT: 0-100 (có thể lẻ). AMOUNT: số tiền VNĐ nguyên
    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    decision_no: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )  # số quyết định
    approved_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )  # AC-16.1
    valid_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )
    valid_to: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        nullable=False,
        index=True,
    )  # ACTIVE, REVOKED


class ProviderSettlement(Base, TimestampMixin):
    """Bảng provider_settlements (US-39): Đối soát thu hộ điện/nước/internet với nhà cung cấp theo kỳ."""
    __tablename__ = "provider_settlements"

    __table_args__ = (
        UniqueConstraint(
            "provider_id",
            "billing_period_id",
            name="uq_provider_settlements_provider_period",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'RECONCILED')",
            name="chk_provider_settlements_status",
        ),
        CheckConstraint(
            "total_collected >= 0",
            name="chk_provider_settlements_total_nonneg",
        ),
        CheckConstraint(
            "amount_remitted >= 0",
            name="chk_provider_settlements_remitted_nonneg",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    provider_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("service_providers.id"),
        nullable=False,
        index=True,
    )
    billing_period_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("billing_periods.id"),
        nullable=False,
        index=True,
    )
    total_collected: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    amount_remitted: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    remitted_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        default="PENDING",
        server_default="PENDING",
        nullable=False,
        index=True,
    )  # PENDING, RECONCILED
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    provider: Mapped["ServiceProvider"] = relationship(
        "ServiceProvider",
        foreign_keys=[provider_id],
    )
    billing_period: Mapped["BillingPeriod"] = relationship(
        "BillingPeriod",
        foreign_keys=[billing_period_id],
    )
    creator: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[created_by],
    )

    @property
    def provider_name(self) -> Optional[str]:
        return self.provider.name if self.provider else None

    @property
    def billing_period_name(self) -> Optional[str]:
        return self.billing_period.name if self.billing_period else None




