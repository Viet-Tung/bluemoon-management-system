from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
    text,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.billing import InvoiceItem
    from app.models.property import Household
    from app.models.user import User


class DocumentCounter(Base):
    """Bảng document_counters: Bộ đếm sinh số chứng từ liên tục (RECEIPT, DONATION), không nhảy số khi rollback."""
    __tablename__ = "document_counters"

    counter_code: Mapped[str] = mapped_column(String(50), primary_key=True)
    last_no: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        default=0,
        server_default="0",
        nullable=False,
    )


def generate_next_document_no(
    db: Session,
    counter_code: str,
    prefix: str,
    width: int = 8,
) -> str:
    """
    Sinh mã chứng từ tăng dần liên tục trong cùng transaction hiện tại (VD: BL00000001, QD00000001).
    Khóa dòng bằng SELECT ... FOR UPDATE trên PostgreSQL; rollback giao dịch sẽ trả lại số để không bị hổng số.
    """
    counter = db.scalar(
        select(DocumentCounter)
        .where(DocumentCounter.counter_code == counter_code)
        .with_for_update()
    )
    if counter is None:
        counter = DocumentCounter(counter_code=counter_code, last_no=0)
        db.add(counter)
        db.flush()

    counter.last_no = int(counter.last_no) + 1
    db.flush()
    return f"{prefix}{counter.last_no:0{width}d}"


class Payment(Base):
    """Bảng payments (US-19, US-20, US-22): Biên lai thu tiền điện tử."""
    __tablename__ = "payments"

    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_payments_amount_pos"),
        CheckConstraint("allocated_amount >= 0", name="chk_payments_allocated_nonneg"),
        CheckConstraint("credit_amount >= 0", name="chk_payments_credit_nonneg"),
        CheckConstraint(
            "amount = allocated_amount + credit_amount",
            name="chk_payments_amount_balance",
        ),
        CheckConstraint("method IN ('CASH', 'BANK_TRANSFER')", name="chk_payments_method"),
        CheckConstraint("status IN ('VALID', 'CANCELLED')", name="chk_payments_status"),
        CheckConstraint(
            "status = 'VALID' OR (cancel_reason IS NOT NULL AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL)",
            name="chk_payments_cancel_meta",
        ),
        Index("ix_payments_household", "household_id", "paid_at"),
        Index(
            "ix_payments_paid_at",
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
    paid_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    allocated_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    credit_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2),
        default=Decimal("0"),
        server_default="0",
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
        String(255),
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
    household: Mapped["Household"] = relationship("Household", foreign_keys=[household_id])
    collector: Mapped["User"] = relationship("User", foreign_keys=[collected_by])
    canceller: Mapped[Optional["User"]] = relationship("User", foreign_keys=[cancelled_by])
    allocations: Mapped[List["PaymentAllocation"]] = relationship(
        "PaymentAllocation",
        back_populates="payment",
        cascade="all, delete-orphan",
        order_by="PaymentAllocation.id",
    )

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
    def head_name(self) -> Optional[str]:
        if not self.household or not self.household.residents:
            return None
        head = next(
            (
                r
                for r in self.household.residents
                if r.is_head and not r.is_deleted and r.residence_status in ("THUONG_TRU", "TAM_VANG")
            ),
            None,
        )
        return head.full_name if head else None

    @property
    def collector_name(self) -> Optional[str]:
        return self.collector.full_name if self.collector else None


class PaymentAllocation(Base):
    """Bảng payment_allocations (US-19, AC-19.2): Phân bổ gạch nợ theo từng khoản phí (invoice_item)."""
    __tablename__ = "payment_allocations"

    __table_args__ = (
        UniqueConstraint("payment_id", "invoice_item_id", name="uq_payment_allocations_payment_item"),
        CheckConstraint("amount > 0", name="chk_payment_allocations_amount_pos"),
        Index("ix_alloc_item", "invoice_item_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    payment_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("payments.id"),
        nullable=False,
    )
    invoice_item_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("invoice_items.id"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    # Relationships
    payment: Mapped["Payment"] = relationship("Payment", back_populates="allocations")
    invoice_item: Mapped["InvoiceItem"] = relationship("InvoiceItem", foreign_keys=[invoice_item_id])
