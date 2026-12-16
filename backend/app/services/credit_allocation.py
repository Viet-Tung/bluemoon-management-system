"""Tiện ích phân bổ khấu trừ số dư có (Invoice.credit_applied) theo FIFO thời gian (US-17, US-19, US-21, US-39)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.schemas.billing import InvoiceStatus


@dataclass(frozen=True)
class ItemCreditBreakdown:
    """Thông tin công nợ thực của một InvoiceItem sau khi tính cả tiền đã nộp và credit_applied."""

    invoice_item_id: int
    invoice_id: int
    household_id: int
    billing_period_id: Optional[int]
    fee_type_id: int
    net_amount: Decimal
    cash_paid_amount: Decimal
    credit_covered_amount: Decimal
    effective_paid_amount: Decimal
    effective_outstanding: Decimal
    due_date: Optional[date] = None


def compute_item_credit_breakdowns(
    db: Session,
    household_ids: Iterable[int],
) -> Dict[int, ItemCreditBreakdown]:
    """
    Tính công nợ thực tế của toàn bộ InvoiceItem thuộc tập hộ gia đình, tính đến `Invoice.credit_applied`.

    Quy tắc kế toán (`01_schema.sql` AC-17.1):
    - Hóa đơn kỳ k có thể trừ `credit_applied <= (fee - discount) + previous_debt`, tức khấu trừ lần lượt
      vào các dòng phí chưa được thanh toán bằng tiền mặt theo thứ tự FIFO thời gian (`period_month ASC,
      Invoice.id ASC, InvoiceItem.id ASC`) tính tới hết kỳ k.
    - `cash_paid_amount` luôn giữ nguyên `InvoiceItem.paid_amount` (tổng phân bổ từ biên lai `VALID`).
    - `effective_outstanding = max(0, net_amount - cash_paid_amount - credit_covered_amount)`.
    """
    unique_hh_ids = sorted({int(hid) for hid in household_ids if hid is not None})
    if not unique_hh_ids:
        return {}

    rows = db.execute(
        select(
            Invoice.id.label("invoice_id"),
            Invoice.household_id.label("household_id"),
            Invoice.billing_period_id.label("billing_period_id"),
            Invoice.credit_applied.label("credit_applied"),
            BillingPeriod.period_month.label("period_month"),
            BillingPeriod.due_date.label("due_date"),
            InvoiceItem.id.label("item_id"),
            InvoiceItem.fee_type_id.label("fee_type_id"),
            InvoiceItem.net_amount.label("net_amount"),
            InvoiceItem.credit_applied.label("item_credit_applied"),
            InvoiceItem.paid_amount.label("paid_amount"),
        )
        .outerjoin(BillingPeriod, BillingPeriod.id == Invoice.billing_period_id)
        .outerjoin(InvoiceItem, InvoiceItem.invoice_id == Invoice.id)
        .where(Invoice.household_id.in_(unique_hh_ids))
        .order_by(Invoice.id.asc(), InvoiceItem.id.asc())
    ).all()
    if not rows:
        return {}

    items_by_invoice: Dict[int, List[Dict[str, object]]] = {}
    invoices_by_hh: Dict[int, List[Dict[str, object]]] = {}
    seen_invoices: Dict[int, Dict[str, object]] = {}

    for row in rows:
        if row.invoice_id not in seen_invoices:
            inv_entry: Dict[str, object] = {
                "id": row.invoice_id,
                "household_id": row.household_id,
                "billing_period_id": row.billing_period_id,
                "credit_applied": row.credit_applied,
                "period_month": row.period_month,
                "due_date": row.due_date,
            }
            seen_invoices[row.invoice_id] = inv_entry
            invoices_by_hh.setdefault(row.household_id, []).append(inv_entry)

        if row.item_id is not None:
            net_val = max(Decimal("0"), Decimal(str(row.net_amount or 0)))
            paid_val = max(Decimal("0"), Decimal(str(row.paid_amount or 0)))
            persisted_credit = max(
                Decimal("0"),
                min(net_val - paid_val, Decimal(str(row.item_credit_applied or 0))),
            )
            items_by_invoice.setdefault(row.invoice_id, []).append(
                {
                    "invoice_item_id": row.item_id,
                    "invoice_id": row.invoice_id,
                    "fee_type_id": row.fee_type_id,
                    "net_amount": net_val,
                    "cash_paid_amount": paid_val,
                    "credit_covered_amount": persisted_credit,
                }
            )

    result: Dict[int, ItemCreditBreakdown] = {}
    fallback_date = date(1900, 1, 1)

    for hh_id, hh_invoices in invoices_by_hh.items():
        hh_invoices.sort(key=lambda r: (r["period_month"] or fallback_date, r["id"]))  # type: ignore[arg-type, return-value]
        fifo_candidates: List[Dict[str, object]] = []

        for inv_row in hh_invoices:
            inv_id: int = inv_row["id"]  # type: ignore[assignment]
            inv_period_id: Optional[int] = inv_row["billing_period_id"]  # type: ignore[assignment]
            inv_due_date: Optional[date] = inv_row["due_date"]  # type: ignore[assignment]
            persisted_on_inv = Decimal("0")
            for item_state in items_by_invoice.get(inv_id, []):
                item_state["household_id"] = hh_id
                item_state["billing_period_id"] = inv_period_id
                item_state["due_date"] = inv_due_date
                persisted_on_inv += item_state["credit_covered_amount"]  # type: ignore[operator]
                fifo_candidates.append(item_state)

            inv_credit_total = max(Decimal("0"), Decimal(str(inv_row["credit_applied"] or 0)))
            remaining_credit = max(Decimal("0"), inv_credit_total - persisted_on_inv)
            if remaining_credit > Decimal("0"):
                for cand in fifo_candidates:
                    if remaining_credit <= Decimal("0"):
                        break
                    uncovered = max(
                        Decimal("0"),
                        cand["net_amount"] - cand["cash_paid_amount"] - cand["credit_covered_amount"],  # type: ignore[operator]
                    )
                    if uncovered <= Decimal("0"):
                        continue
                    covered = min(remaining_credit, uncovered)
                    cand["credit_covered_amount"] = cand["credit_covered_amount"] + covered  # type: ignore[operator]
                    remaining_credit -= covered

        for cand in fifo_candidates:
            net_val: Decimal = cand["net_amount"]  # type: ignore[assignment]
            cash_paid: Decimal = cand["cash_paid_amount"]  # type: ignore[assignment]
            credit_cov: Decimal = cand["credit_covered_amount"]  # type: ignore[assignment]
            effective_paid = min(net_val, cash_paid + credit_cov)
            effective_out = max(Decimal("0"), net_val - cash_paid - credit_cov)
            item_id: int = cand["invoice_item_id"]  # type: ignore[assignment]
            result[item_id] = ItemCreditBreakdown(
                invoice_item_id=item_id,
                invoice_id=cand["invoice_id"],  # type: ignore[arg-type]
                household_id=hh_id,
                billing_period_id=cand["billing_period_id"],  # type: ignore[arg-type]
                fee_type_id=cand["fee_type_id"],  # type: ignore[arg-type]
                net_amount=net_val,
                cash_paid_amount=cash_paid,
                credit_covered_amount=credit_cov,
                effective_paid_amount=effective_paid,
                effective_outstanding=effective_out,
                due_date=cand.get("due_date"),  # type: ignore[arg-type]
            )

    return result


def resolve_invoice_status_and_overdue(
    invoice: Invoice,
    today: Optional[date] = None,
) -> Tuple[InvoiceStatus, Optional[date], int]:
    """Tính trạng thái hiển thị (gồm OVERDUE), hạn nộp và số ngày quá hạn của giấy báo."""
    ref_day = today or date.today()
    due_dt = invoice.billing_period.due_date if invoice.billing_period else None
    if invoice.status == "PAID":
        return InvoiceStatus.PAID, due_dt, 0
    if due_dt is not None and ref_day > due_dt:
        return InvoiceStatus.OVERDUE, due_dt, (ref_day - due_dt).days
    return InvoiceStatus(invoice.status), due_dt, 0
