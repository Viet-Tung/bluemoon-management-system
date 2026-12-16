from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.property import Household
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
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    is_pass_through: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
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

    __table_args__ = (
        CheckConstraint(
            "(unit_price IS NOT NULL AND tier_rates IS NULL) OR "
            "(unit_price IS NULL AND tier_rates IS NOT NULL)",
            name="chk_fee_rates_price_or_tiers",
        ),
        CheckConstraint("unit_price IS NULL OR unit_price >= 0", name="chk_fee_rates_unit_price_nonneg"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from", name="chk_fee_rates_dates"),
    )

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
    unit_price: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )
    tier_rates: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql"),
        nullable=True,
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

    __table_args__ = (
        CheckConstraint("discount_type IN ('PERCENT', 'AMOUNT')", name="chk_fee_exemptions_type"),
        CheckConstraint("discount_value > 0", name="chk_fee_exemptions_value_pos"),
        CheckConstraint("discount_type <> 'PERCENT' OR discount_value <= 100", name="chk_fee_exemptions_percent_max"),
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="chk_fee_exemptions_dates"),
        CheckConstraint(
            "status IN ('PENDING', 'ACTIVE', 'EXPIRED', 'REVOKED')",
            name="chk_fee_exemptions_status",
        ),
    )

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
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    approved_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )  # AC-16.1 (BQT)
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoked_by: Mapped[Optional[int]] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("users.id"),
        nullable=True,
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    revoke_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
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
        default="PENDING",
        server_default="PENDING",
        nullable=False,
        index=True,
    )  # PENDING, ACTIVE, EXPIRED, REVOKED

    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id], lazy="joined")
    fee_type: Mapped["FeeType"] = relationship("FeeType", foreign_keys=[fee_type_id], lazy="joined")
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])
    approver: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by])
    revoker: Mapped[Optional["User"]] = relationship("User", foreign_keys=[revoked_by])

    @property
    def household_code(self) -> Optional[str]:
        return self.household.household_code if self.household else None

    @property
    def fee_name(self) -> Optional[str]:
        return self.fee_type.name if self.fee_type else None


class ProviderSettlement(Base, TimestampMixin):
    """Bảng provider_settlements (US-39): Đối soát thu hộ điện/nước/internet với nhà cung cấp theo tháng."""
    __tablename__ = "provider_settlements"

    __table_args__ = (
        UniqueConstraint(
            "provider_id",
            "billing_month",
            name="uq_provider_settlements_provider_month",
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
    billing_month: Mapped[date] = mapped_column(
        Date,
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
    creator: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[created_by],
    )

    @property
    def provider_name(self) -> Optional[str]:
        return self.provider.name if self.provider else None

    @property
    def amount_to_remit(self) -> int:
        return max(0, int(round(self.total_collected or 0)) - int(round(self.amount_remitted or 0)))




