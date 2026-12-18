from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.payment import Payment, PaymentAllocation, generate_next_document_no
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, User
from app.models.utility import UtilityBill
from app.schemas.payment import (
    CashierHousehold,
    CreditEntry,
    DebtItem,
    HouseholdCredit,
    Payment as PaymentSchema,
    PaymentCancel,
    PaymentCreate,
    PaymentMethod,
    PaymentPage,
    PaymentStatus,
)
from app.schemas.utility import UtilityBill as UtilityBillSchema
from app.services.credit_allocation import compute_item_credit_breakdowns
from app.services.receipt_pdf import render_payment_receipt_pdf

router = APIRouter()

_CASHIER_SEARCH_LIMIT = 20
_ACTIVE_RESIDENT_STATUSES = ("THUONG_TRU", "TAM_VANG")
_VN_TZ = timezone(timedelta(hours=7))
_IDEMPOTENCY_MIN_LEN = 8
_IDEMPOTENCY_MAX_LEN = 100


def _escape_like_pattern(keyword: str) -> str:
    """Escape ký tự wildcard SQL LIKE (%, _, \\) để tra cứu an toàn."""
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _to_vnd_int(value: Any) -> int:
    if value is None:
        return 0
    return int(round(Decimal(str(value))))


def _write_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    old_value: Optional[Dict[str, Any]],
    new_value: Optional[Dict[str, Any]],
    reason: str,
) -> None:
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            old_value=old_value,
            new_value=new_value,
            reason=reason,
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )


def _payment_eager_options():
    """Bộ tùy chọn eager-load đồng nhất cho Payment, đảm bảo không phát sinh N+1 query."""
    return (
        joinedload(Payment.household)
        .selectinload(Household.occupancies)
        .joinedload(ApartmentOccupancy.apartment),
        joinedload(Payment.household).selectinload(Household.residents),
        joinedload(Payment.collector),
        selectinload(Payment.allocations),
    )


def _load_payment_with_relations(db: Session, payment_id: int) -> Optional[Payment]:
    return db.scalar(
        select(Payment)
        .options(*_payment_eager_options())
        .where(Payment.id == payment_id)
    )


def _load_payment_by_idempotency_key(db: Session, idempotency_key: str) -> Optional[Payment]:
    return db.scalar(
        select(Payment)
        .options(*_payment_eager_options())
        .where(Payment.idempotency_key == idempotency_key)
    )


def _payment_to_schema(payment: Payment) -> PaymentSchema:
    return PaymentSchema.model_validate(payment)


def _recompute_invoice_status(invoice: Invoice) -> None:
    """Tính lại paid_amount và trạng thái (UNPAID/PARTIAL/PAID) của hóa đơn theo các invoice_items."""
    items = invoice.items or []
    sum_paid = sum((Decimal(str(it.paid_amount)) for it in items), Decimal("0"))
    sum_credit_items = sum((Decimal(str(it.credit_applied)) for it in items), Decimal("0"))
    sum_net = sum((Decimal(str(it.net_amount)) for it in items), Decimal("0"))
    total_due = Decimal(str(invoice.total_due))

    invoice.paid_amount = sum_paid
    if total_due <= Decimal("0"):
        invoice.status = "PAID"
    elif items and (sum_paid + sum_credit_items) >= sum_net:
        invoice.status = "PAID"
    elif sum_paid >= total_due:
        invoice.status = "PAID"
    elif sum_paid > Decimal("0"):
        invoice.status = "PARTIAL"
    else:
        invoice.status = "UNPAID"


def _resolve_payment_allocation_mode(db: Session, payment_id: int) -> Optional[str]:
    """Lấy chế độ phân bổ (AUTO/MANUAL) đã lưu khi tạo biên lai để đối chiếu retry chính xác."""
    new_val = db.scalar(
        select(AuditLog.new_value).where(
            AuditLog.entity_type == "PAYMENT",
            AuditLog.entity_id == str(payment_id),
            AuditLog.action == "CREATE_PAYMENT",
        )
    )
    if isinstance(new_val, dict):
        mode = new_val.get("allocation_mode")
        if mode in ("AUTO", "MANUAL"):
            return mode
    return None


def _payload_matches_existing_payment(db: Session, existing: Payment, payload: PaymentCreate) -> bool:
    """
    Kiểm tra tính tương đương payload khi nhận lại request có cùng Idempotency-Key (US-19).
    Trả về True nếu cùng hộ, cùng số tiền, phương thức, mã tham chiếu, ghi chú và phân bổ gạch nợ.
    """
    if existing.household_id != payload.household_id:
        return False
    if _to_vnd_int(existing.amount) != payload.amount:
        return False
    if existing.method != payload.method.value:
        return False
    if (existing.reference_no or None) != (payload.reference_no or None):
        return False
    if (existing.note or None) != (payload.note or None):
        return False

    req_is_manual = bool(payload.allocations)
    req_allocs = sorted((a.invoice_item_id, a.amount) for a in (payload.allocations or []))
    existing_allocs = sorted(
        (a.invoice_item_id, _to_vnd_int(a.amount)) for a in (existing.allocations or [])
    )

    existing_mode = _resolve_payment_allocation_mode(db, existing.id)
    if existing_mode is not None:
        req_mode = "MANUAL" if req_is_manual else "AUTO"
        if req_mode != existing_mode:
            return False
        if req_mode == "MANUAL" and req_allocs != existing_allocs:
            return False
    else:
        if req_is_manual:
            if req_allocs != existing_allocs:
                return False
        elif existing_allocs:
            return False

    return True


def _resolve_existing_idempotent_payment(
    db: Session,
    idempotency_key: Optional[str],
    payload: PaymentCreate,
    response: Response,
) -> Optional[PaymentSchema]:
    """Trả lại biên lai đã tồn tại nếu trùng Idempotency-Key + payload, hoặc ném 409 IDEMPOTENCY_KEY_REUSED."""
    if idempotency_key is None:
        return None
    existing_payment = _load_payment_by_idempotency_key(db, idempotency_key)
    if existing_payment is None:
        return None
    if _payload_matches_existing_payment(db, existing_payment, payload):
        response.status_code = status.HTTP_200_OK
        return _payment_to_schema(existing_payment)
    raise AppAPIException(
        status_code=status.HTTP_409_CONFLICT,
        code="IDEMPOTENCY_KEY_REUSED",
        message="Idempotency-Key đã được sử dụng cho một giao dịch thu tiền khác.",
        details=[
            {
                "field": "Idempotency-Key",
                "message": f"Khóa '{idempotency_key}' gắn với biên lai {existing_payment.receipt_no} có nội dung khác.",
            }
        ],
    )


def _extract_household_display_info(
    household: Household,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Lấy (apartment_code, head_name, head_phone) từ dữ liệu đã eager-load của Household."""
    apartment_code: Optional[str] = None
    occupancies = household.occupancies or []
    active_occ = next((occ for occ in occupancies if occ.end_date is None), None)
    if active_occ and active_occ.apartment:
        apartment_code = active_occ.apartment.code
    elif occupancies:
        latest_occ = max(occupancies, key=lambda occ: (occ.start_date, occ.id))
        if latest_occ.apartment:
            apartment_code = latest_occ.apartment.code

    head = next(
        (
            r
            for r in (household.residents or [])
            if r.is_head and not r.is_deleted and r.residence_status in _ACTIVE_RESIDENT_STATUSES
        ),
        None,
    )
    head_name = head.full_name if head else None
    head_phone = (head.phone if head and head.phone else None) or household.contact_phone
    return apartment_code, head_name, head_phone


# =====================================================================
# US-18: GET /cashier/search — Tra cứu nhanh hộ & công nợ tại quầy thu ngân
# =====================================================================
@router.get(
    "/cashier/search",
    response_model=List[CashierHousehold],
    status_code=status.HTTP_200_OK,
    tags=["Cashier"],
    summary="Tìm kiếm nhanh hộ tại quầy thu ngân",
    description=(
        "Tìm kiếm nhanh hộ gia đình theo mã căn hộ, mã hộ hoặc tên chủ hộ, "
        "trả về tổng nợ, số dư có và danh sách các khoản phí chưa nộp đủ sắp xếp theo kỳ cũ nhất trước (US-18). "
        "Phân quyền: TREASURER, ACCOUNTANT."
    ),
    operation_id="cashierSearch",
)
def cashier_search(
    q: str = Query(..., min_length=1, max_length=255, description="Mã căn hộ hoặc tên chủ hộ"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> List[CashierHousehold]:
    keyword = q.strip()
    if not keyword:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Từ khóa tìm kiếm không được để trống.",
            details=[{"field": "q", "message": "Vui lòng nhập mã căn hộ, mã hộ hoặc tên chủ hộ."}],
        )

    pattern = f"%{_escape_like_pattern(keyword)}%"

    apt_match = exists(
        select(ApartmentOccupancy.id)
        .join(Apartment, Apartment.id == ApartmentOccupancy.apartment_id)
        .where(
            ApartmentOccupancy.household_id == Household.id,
            ApartmentOccupancy.end_date.is_(None),
            Apartment.code.ilike(pattern, escape="\\"),
        )
    )
    head_match = exists(
        select(Resident.id).where(
            Resident.household_id == Household.id,
            Resident.is_head.is_(True),
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(_ACTIVE_RESIDENT_STATUSES),
            Resident.full_name.ilike(pattern, escape="\\"),
        )
    )

    households = db.scalars(
        select(Household)
        .options(
            selectinload(Household.occupancies).joinedload(ApartmentOccupancy.apartment),
            selectinload(Household.residents),
        )
        .where(
            Household.status == "ACTIVE",
            or_(
                Household.household_code.ilike(pattern, escape="\\"),
                apt_match,
                head_match,
            ),
        )
        .order_by(Household.id.asc())
        .limit(_CASHIER_SEARCH_LIMIT)
    ).all()

    if not households:
        return []

    household_ids = [hh.id for hh in households]

    # Batch 1: Toàn bộ dòng khoản phí chưa thu đủ (net_amount > paid_amount + credit_applied), sắp xếp kỳ cũ nhất trước
    unpaid_rows = db.execute(
        select(
            Invoice.household_id,
            Invoice.id.label("invoice_id"),
            InvoiceItem.id.label("invoice_item_id"),
            Invoice.billing_period_id,
            BillingPeriod.period_month,
            BillingPeriod.due_date,
            InvoiceItem.fee_type_id,
            InvoiceItem.net_amount,
            InvoiceItem.credit_applied,
            InvoiceItem.paid_amount,
            InvoiceItem,
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(BillingPeriod, BillingPeriod.id == Invoice.billing_period_id)
        .options(joinedload(InvoiceItem.fee_type))
        .where(
            Invoice.household_id.in_(household_ids),
            InvoiceItem.net_amount > (InvoiceItem.paid_amount + InvoiceItem.credit_applied),
        )
        .order_by(
            BillingPeriod.period_month.asc(),
            Invoice.id.asc(),
            InvoiceItem.id.asc(),
        )
    ).all()

    breakdowns = compute_item_credit_breakdowns(db, household_ids)
    today = date.today()

    unpaid_by_hh: Dict[int, List[DebtItem]] = {hh_id: [] for hh_id in household_ids}
    for row in unpaid_rows:
        bd = breakdowns.get(row.invoice_item_id)
        net_val = _to_vnd_int(row.net_amount)
        if bd is not None:
            credit_val = _to_vnd_int(bd.credit_covered_amount)
            paid_val = _to_vnd_int(bd.cash_paid_amount)
            outstanding_val = max(0, _to_vnd_int(bd.effective_outstanding))
        else:
            credit_val = _to_vnd_int(row.credit_applied)
            paid_val = _to_vnd_int(row.paid_amount)
            outstanding_val = max(0, net_val - credit_val - paid_val)

        if outstanding_val <= 0:
            continue

        due_dt = row.due_date or row.period_month
        days_over = (today - due_dt).days if (due_dt and today > due_dt) else 0
        item_status = "OVERDUE" if days_over > 0 else ("PARTIAL" if (paid_val > 0 or credit_val > 0) else "UNPAID")

        item_obj: InvoiceItem = row.InvoiceItem
        unpaid_by_hh[row.household_id].append(
            DebtItem(
                invoice_id=row.invoice_id,
                invoice_item_id=row.invoice_item_id,
                billing_period_id=row.billing_period_id,
                period_month=row.period_month,
                fee_type_id=row.fee_type_id,
                fee_name=item_obj.fee_name,
                net_amount=net_val,
                credit_applied=credit_val,
                paid_amount=paid_val,
                outstanding=outstanding_val,
                status=item_status,
                due_date=due_dt,
                days_overdue=days_over,
            )
        )

    # Batch 2: Số dư có hiện tại của từng hộ từ sổ cái household_credit_ledger
    credit_rows = db.execute(
        select(
            HouseholdCreditLedger.household_id,
            func.coalesce(func.sum(HouseholdCreditLedger.amount), 0).label("credit_balance"),
        )
        .where(HouseholdCreditLedger.household_id.in_(household_ids))
        .group_by(HouseholdCreditLedger.household_id)
    ).all()
    credit_by_hh: Dict[int, int] = {
        row.household_id: max(0, _to_vnd_int(row.credit_balance))
        for row in credit_rows
    }

    # Batch 3: Công nợ thu hộ tiện ích tách biệt (UtilityBills chưa PAID, AC-39.1)
    unpaid_util_rows = db.scalars(
        select(UtilityBill)
        .options(
            joinedload(UtilityBill.provider),
            joinedload(UtilityBill.fee_type),
            joinedload(UtilityBill.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment),
        )
        .where(
            UtilityBill.household_id.in_(household_ids),
            UtilityBill.status != "PAID",
            UtilityBill.amount > UtilityBill.paid_amount,
        )
        .order_by(UtilityBill.billing_month.asc(), UtilityBill.id.asc())
    ).all()
    util_bills_by_hh: Dict[int, List[UtilityBillSchema]] = {hh_id: [] for hh_id in household_ids}
    for ub in unpaid_util_rows:
        util_bills_by_hh[ub.household_id].append(UtilityBillSchema.model_validate(ub))

    results: List[CashierHousehold] = []
    for hh in households:
        apartment_code, head_name, head_phone = _extract_household_display_info(hh)
        debt_items = unpaid_by_hh.get(hh.id, [])
        total_debt = sum(item.outstanding for item in debt_items)
        u_bills = util_bills_by_hh.get(hh.id, [])
        total_utility_debt = sum(b.outstanding for b in u_bills)
        results.append(
            CashierHousehold(
                household_id=hh.id,
                household_code=hh.household_code,
                apartment_code=apartment_code,
                head_name=head_name,
                head_phone=head_phone,
                total_debt=total_debt,
                credit_balance=credit_by_hh.get(hh.id, 0),
                unpaid_items=debt_items,
                total_utility_debt=total_utility_debt,
                unpaid_utility_bills=u_bills,
            )
        )

    return results


# =====================================================================
# US-19: GET /households/{id}/credit — Số dư có & sổ cái credit của hộ
# =====================================================================
@router.get(
    "/households/{id}/credit",
    response_model=HouseholdCredit,
    status_code=status.HTTP_200_OK,
    tags=["Households"],
    summary="Số dư có (nộp thừa) của hộ",
    description="Tra cứu số dư có hiện tại và lịch sử biến động credit của hộ gia đình (US-19). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="getHouseholdCredit",
)
def get_household_credit(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT", "TREASURER")),
) -> HouseholdCredit:
    household = db.get(Household, id)
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy hộ gia đình.",
            details=[{"field": "id", "message": f"Hộ gia đình với ID {id} không tồn tại."}],
        )

    entries = db.scalars(
        select(HouseholdCreditLedger)
        .where(HouseholdCreditLedger.household_id == id)
        .order_by(HouseholdCreditLedger.created_at.desc(), HouseholdCreditLedger.id.desc())
    ).all()

    total_balance = sum((Decimal(str(entry.amount)) for entry in entries), Decimal("0"))
    return HouseholdCredit(
        household_id=id,
        credit_balance=max(0, _to_vnd_int(total_balance)),
        entries=[CreditEntry.model_validate(entry) for entry in entries],
    )


# =====================================================================
# US-19: GET /payments — Danh sách biên lai có phân trang & bộ lọc
# =====================================================================
@router.get(
    "/payments",
    response_model=PaymentPage,
    status_code=status.HTTP_200_OK,
    tags=["Cashier"],
    summary="Danh sách biên lai",
    description="Tra cứu danh sách biên lai thu tiền có phân trang và lọc theo hộ, trạng thái, khoảng ngày (US-19). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="listPayments",
)
def list_payments(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số bản ghi mỗi trang (1-100)"),
    household_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo ID hộ gia đình"),
    status_filter: Optional[str] = Query(default=None, alias="status", description="Lọc theo trạng thái VALID hoặc CANCELLED"),
    date_from: Optional[date] = Query(default=None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(default=None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ACCOUNTANT", "TREASURER")),
) -> PaymentPage:
    if status_filter is not None:
        normalized_status = status_filter.strip().upper()
        if normalized_status not in (PaymentStatus.VALID.value, PaymentStatus.CANCELLED.value):
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái biên lai không hợp lệ.",
                details=[{"field": "status", "message": "Trạng thái phải là VALID hoặc CANCELLED."}],
            )
        status_filter = normalized_status

    if date_from and date_to and date_from > date_to:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Khoảng thời gian lọc không hợp lệ.",
            details=[{"field": "from", "message": "Ngày bắt đầu (from) không được lớn hơn ngày kết thúc (to)."}],
        )

    filters = []
    if household_id is not None:
        filters.append(Payment.household_id == household_id)
    if status_filter is not None:
        filters.append(Payment.status == status_filter)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=_VN_TZ).astimezone(timezone.utc)
        filters.append(Payment.paid_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=_VN_TZ).astimezone(timezone.utc)
        filters.append(Payment.paid_at < end_dt)

    total = db.scalar(select(func.count(Payment.id)).where(*filters)) or 0

    payments = db.scalars(
        select(Payment)
        .options(*_payment_eager_options())
        .where(*filters)
        .order_by(Payment.paid_at.desc(), Payment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaymentPage(
        items=[_payment_to_schema(p) for p in payments],
        page=page,
        page_size=page_size,
        total=total,
    )


# =====================================================================
# US-19: POST /payments — Ghi nhận thu tiền & gạch nợ ACID + Idempotency
# =====================================================================
@router.post(
    "/payments",
    response_model=PaymentSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Cashier"],
    summary="Ghi nhận thu tiền và gạch nợ",
    description=(
        "Người thu (`collected_by`) lấy từ token. Nếu bỏ `allocations`, server gạch nợ theo thứ tự kỳ cũ nhất trước; "
        "phần còn lại ghi vào số dư có của hộ (AC-19.5). Cùng `Idempotency-Key` và cùng nội dung sẽ trả lại biên lai đã tạo (`200`), "
        "khác nội dung trả `409 IDEMPOTENCY_KEY_REUSED`. Phân quyền: TREASURER, ACCOUNTANT."
    ),
    operation_id="createPayment",
)
def create_payment(
    payload: PaymentCreate,
    request: Request,
    response: Response,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> PaymentSchema:
    if idempotency_key is None or not idempotency_key.strip():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Header Idempotency-Key là bắt buộc khi ghi nhận thu tiền.",
            details=[{"field": "Idempotency-Key", "message": "Vui lòng truyền header Idempotency-Key (8-100 ký tự)."}],
        )
    cleaned_key = idempotency_key.strip()
    if len(cleaned_key) < _IDEMPOTENCY_MIN_LEN or len(cleaned_key) > _IDEMPOTENCY_MAX_LEN:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Header Idempotency-Key phải có độ dài từ {_IDEMPOTENCY_MIN_LEN} đến {_IDEMPOTENCY_MAX_LEN} ký tự.",
            details=[
                {
                    "field": "Idempotency-Key",
                    "message": f"Độ dài hợp lệ từ {_IDEMPOTENCY_MIN_LEN} đến {_IDEMPOTENCY_MAX_LEN} ký tự.",
                }
            ],
        )
    normalized_idem_key = cleaned_key

    # 0. Kiểm tra tách kênh thu ngân & kế toán (D-03, AC-19.8)
    if current_user.role.code == "ACCOUNTANT" and payload.method != PaymentMethod.BANK_TRANSFER:
        raise AppAPIException(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="Kế toán chỉ được ghi nhận giao dịch chuyển khoản ngân hàng (BANK_TRANSFER), không được thu tiền mặt tại quầy.",
        )

    if (payload.method == PaymentMethod.BANK_TRANSFER or current_user.role.code == "ACCOUNTANT") and not payload.note:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Giao dịch chuyển khoản hoặc do Kế toán ghi nhận bắt buộc phải có ghi chú (note, D-03).",
            details=[{"field": "note", "message": "Bắt buộc nhập ghi chú cho giao dịch BANK_TRANSFER / ACCOUNTANT."}],
        )

    # 1. Kiểm tra Idempotency-Key trước khi tạo giao dịch mới
    replayed = _resolve_existing_idempotent_payment(db, normalized_idem_key, payload, response)
    if replayed is not None:
        return replayed

    # 2. Khóa dòng hộ gia đình (FOR UPDATE) theo thứ tự khóa toàn cục Household -> InvoiceItem -> Invoice
    # nhằm tuần tự hóa các giao dịch đồng thời trên cùng 1 hộ và triệt tiêu deadlock PostgreSQL (BUG-S4-09).
    household = db.scalar(
        select(Household)
        .where(Household.id == payload.household_id)
        .with_for_update()
    )
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy hộ gia đình.",
            details=[{"field": "household_id", "message": f"Hộ gia đình với ID {payload.household_id} không tồn tại."}],
        )

    # Kiểm tra lại Idempotency-Key sau khi giành khóa hộ (chống race khi request song song vừa commit trước bước khóa)
    replayed = _resolve_existing_idempotent_payment(db, normalized_idem_key, payload, response)
    if replayed is not None:
        return replayed

    # 3. Lập kế hoạch phân bổ gạch nợ (Thủ công hoặc Tự động FIFO theo kỳ cũ nhất)
    # Khóa toàn bộ InvoiceItem của hộ đang giao dịch để tính đúng credit_applied và chống race condition đồng thời.
    alloc_plan: List[Tuple[InvoiceItem, Decimal]] = []

    if payload.allocations:
        # Chế độ thủ công: kiểm tra tổng phân bổ không vượt quá số tiền nộp
        total_requested_alloc = sum(a.amount for a in payload.allocations)
        if total_requested_alloc > payload.amount:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="ALLOCATION_EXCEEDS_AMOUNT",
                message="Tổng số tiền phân bổ gạch nợ vượt quá số tiền khách nộp.",
                details=[
                    {
                        "field": "allocations",
                        "message": f"Tổng phân bổ ({total_requested_alloc:,} đ) lớn hơn số tiền nộp ({payload.amount:,} đ).",
                    }
                ],
            )

        requested_ids = [a.invoice_item_id for a in payload.allocations]
        locked_items = db.scalars(
            select(InvoiceItem)
            .options(joinedload(InvoiceItem.invoice))
            .where(InvoiceItem.id.in_(requested_ids))
            .order_by(InvoiceItem.id.asc())
            .with_for_update(of=InvoiceItem)
        ).all()
        items_by_id: Dict[int, InvoiceItem] = {item.id: item for item in locked_items}

        missing_ids = [item_id for item_id in requested_ids if item_id not in items_by_id]
        if missing_ids:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Một hoặc nhiều khoản phí không tồn tại.",
                details=[
                    {
                        "field": "allocations",
                        "message": f"Không tìm thấy invoice_item_id: {missing_ids}.",
                    }
                ],
            )

        for alloc_req in payload.allocations:
            item = items_by_id[alloc_req.invoice_item_id]
            if not item.invoice or item.invoice.household_id != payload.household_id:
                raise AppAPIException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="VALIDATION_ERROR",
                    message="Khoản phí không thuộc hộ gia đình đang thu tiền.",
                    details=[
                        {
                            "field": "allocations",
                            "message": f"invoice_item_id={alloc_req.invoice_item_id} không thuộc hộ {payload.household_id}.",
                        }
                    ],
                )

        # Kiểm tra lại Idempotency-Key sau khi giành khóa (chống race khi request song song vừa commit trước bước khóa)
        replayed = _resolve_existing_idempotent_payment(db, normalized_idem_key, payload, response)
        if replayed is not None:
            return replayed

        breakdowns = compute_item_credit_breakdowns(db, [payload.household_id])
        for alloc_req in payload.allocations:
            item = items_by_id[alloc_req.invoice_item_id]
            bd = breakdowns.get(item.id)
            remaining_debt = (
                bd.effective_outstanding
                if bd is not None
                else max(Decimal("0"), Decimal(str(item.net_amount)) - Decimal(str(item.paid_amount)))
            )
            alloc_dec = Decimal(alloc_req.amount)
            if alloc_dec > remaining_debt:
                raise AppAPIException(
                    status_code=status.HTTP_409_CONFLICT,
                    code="ALLOCATION_EXCEEDS_DEBT",
                    message="Số tiền gạch nợ vượt quá số nợ còn lại của khoản phí.",
                    details=[
                        {
                            "field": "allocations",
                            "message": (
                                f"Khoản phí #{item.id} chỉ còn nợ {_to_vnd_int(remaining_debt):,} đ, "
                                f"không thể phân bổ {alloc_req.amount:,} đ."
                            ),
                        }
                    ],
                )

            alloc_plan.append((item, alloc_dec))
    else:
        # Chế độ tự động FIFO: ưu tiên kỳ cũ nhất trước (AC-19.5), có trừ phần credit_applied của hóa đơn
        unpaid_rows = db.execute(
            select(InvoiceItem, BillingPeriod.period_month)
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
            .outerjoin(BillingPeriod, BillingPeriod.id == Invoice.billing_period_id)
            .where(
                Invoice.household_id == payload.household_id,
                InvoiceItem.net_amount > (InvoiceItem.paid_amount + InvoiceItem.credit_applied),
            )
            .order_by(InvoiceItem.id.asc())
            .with_for_update(of=InvoiceItem)
        ).all()

        replayed = _resolve_existing_idempotent_payment(db, normalized_idem_key, payload, response)
        if replayed is not None:
            return replayed

        fallback_date = date(1900, 1, 1)
        unpaid_rows.sort(
            key=lambda r: (r[1] or fallback_date, r[0].invoice_id, r[0].id)
        )
        breakdowns = compute_item_credit_breakdowns(db, [payload.household_id])

        remaining_cash = Decimal(payload.amount)
        for item, _pm in unpaid_rows:
            if remaining_cash <= Decimal("0"):
                break
            bd = breakdowns.get(item.id)
            item_debt = (
                bd.effective_outstanding
                if bd is not None
                else max(Decimal("0"), Decimal(str(item.net_amount)) - Decimal(str(item.paid_amount)))
            )
            if item_debt <= Decimal("0"):
                continue
            take = min(remaining_cash, item_debt)
            alloc_plan.append((item, take))
            remaining_cash -= take

    amount_dec = Decimal(payload.amount)
    allocated_dec = sum((amt for _, amt in alloc_plan), Decimal("0"))
    credit_dec = amount_dec - allocated_dec

    if credit_dec > Decimal("0") and not payload.confirm_overpayment:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="OVERPAYMENT_CONFIRMATION_REQUIRED",
            message="Số tiền nộp vượt tổng công nợ hiện tại; vui lòng bật `confirm_overpayment=true` để xác nhận hạch toán phần dư vào Số dư có.",
            details=[
                {
                    "field": "confirm_overpayment",
                    "message": f"Phần nộp thừa dự kiến {_to_vnd_int(credit_dec):,} đ cần xác nhận trước khi ghi nhận số dư có.",
                }
            ],
        )

    # 4. Ghi nhận nguyên tử (ACID): sinh số biên lai, lưu Payment + Allocations, cập nhật công nợ & số dư có
    now = datetime.now(timezone.utc)
    receipt_no = generate_next_document_no(db, counter_code="RECEIPT", prefix="BL")

    payment = Payment(
        receipt_no=receipt_no,
        household_id=payload.household_id,
        paid_at=payload.paid_at or now,
        amount=amount_dec,
        allocated_amount=allocated_dec,
        credit_amount=credit_dec,
        method=payload.method.value,
        reference_no=payload.reference_no,
        collected_by=current_user.id,
        status=PaymentStatus.VALID.value,
        print_count=0,
        idempotency_key=normalized_idem_key,
        note=payload.note,
        created_at=now,
    )
    db.add(payment)

    try:
        db.flush()

        affected_invoice_ids: List[int] = []
        seen_invoice_ids = set()
        for item, alloc_dec in alloc_plan:
            db.add(
                PaymentAllocation(
                    payment_id=payment.id,
                    invoice_item_id=item.id,
                    amount=alloc_dec,
                )
            )
            item.paid_amount = Decimal(str(item.paid_amount)) + alloc_dec
            if item.invoice_id not in seen_invoice_ids:
                seen_invoice_ids.add(item.invoice_id)
                affected_invoice_ids.append(item.invoice_id)

        if affected_invoice_ids:
            db.flush()
            affected_invoices = db.scalars(
                select(Invoice)
                .options(selectinload(Invoice.items))
                .where(Invoice.id.in_(affected_invoice_ids))
                .order_by(Invoice.id.asc())
                .with_for_update(of=Invoice)
            ).all()
            for inv in affected_invoices:
                _recompute_invoice_status(inv)
                inv.updated_at = now

        if credit_dec > Decimal("0"):
            db.add(
                HouseholdCreditLedger(
                    household_id=payload.household_id,
                    entry_type="OVERPAYMENT",
                    amount=credit_dec,
                    payment_id=payment.id,
                    invoice_id=None,
                    note=f"Nộp thừa chuyển số dư có từ biên lai {receipt_no}",
                    created_by=current_user.id,
                    created_at=now,
                )
            )

        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="CREATE_PAYMENT",
            entity_type="PAYMENT",
            entity_id=payment.id,
            old_value=None,
            new_value={
                "receipt_no": receipt_no,
                "household_id": payload.household_id,
                "amount": payload.amount,
                "allocated_amount": _to_vnd_int(allocated_dec),
                "credit_amount": _to_vnd_int(credit_dec),
                "method": payload.method.value,
                "reference_no": payload.reference_no,
                "allocation_mode": "MANUAL" if payload.allocations else "AUTO",
                "allocations": [
                    {"invoice_item_id": item.id, "amount": _to_vnd_int(amt)}
                    for item, amt in alloc_plan
                ],
            },
            reason=payload.note or f"Thu tiền tại quầy cho hộ #{payload.household_id}",
        )

        db.commit()
    except IntegrityError as exc:
        db.rollback()
        replayed = _resolve_existing_idempotent_payment(db, normalized_idem_key, payload, response)
        if replayed is not None:
            return replayed
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message="Xung đột dữ liệu khi ghi nhận giao dịch thu tiền.",
            details=[{"field": "payment", "message": str(exc.orig) if exc.orig else "Vi phạm ràng buộc toàn vẹn."}],
        )

    created_payment = _load_payment_with_relations(db, payment.id)
    return _payment_to_schema(created_payment or payment)


# =====================================================================
# US-19: GET /payments/{id} — Chi tiết biên lai kèm phân bổ gạch nợ
# =====================================================================
@router.get(
    "/payments/{id}",
    response_model=PaymentSchema,
    status_code=status.HTTP_200_OK,
    tags=["Cashier"],
    summary="Chi tiết biên lai (kèm gạch nợ)",
    description="Xem chi tiết một biên lai thu tiền kèm danh sách các khoản phí đã gạch nợ (US-19). Phân quyền: ADMIN, ACCOUNTANT, TREASURER.",
    operation_id="getPayment",
)
def get_payment(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ACCOUNTANT", "TREASURER")),
) -> PaymentSchema:
    payment = _load_payment_with_relations(db, id)
    if not payment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )
    return _payment_to_schema(payment)


# =====================================================================
# US-22: POST /payments/{id}/cancel — Hủy biên lai thu sai & hoàn công nợ
# =====================================================================
@router.post(
    "/payments/{id}/cancel",
    response_model=PaymentSchema,
    status_code=status.HTTP_200_OK,
    tags=["Cashier"],
    summary="Hủy biên lai thu sai",
    description=(
        "Hủy biên lai thu sai, hoàn lại công nợ trên hóa đơn và trừ ngược số dư có (nếu có), "
        "giữ nguyên số biên lai (không xóa bản ghi, không nhảy số) và ghi Audit Log `CANCEL_RECEIPT` (US-22). "
        "Phân quyền: ADMIN, ACCOUNTANT."
    ),
    operation_id="cancelPayment",
)
def cancel_payment(
    id: int,
    payload: PaymentCancel,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> PaymentSchema:
    payment_household_id = db.scalar(select(Payment.household_id).where(Payment.id == id))
    if payment_household_id is None:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )

    # Tuân thủ thứ tự khóa toàn cục Household -> Payment -> InvoiceItem -> Invoice để chống deadlock với create_payment
    db.scalar(
        select(Household)
        .where(Household.id == payment_household_id)
        .with_for_update()
    )

    payment = db.scalar(
        select(Payment)
        .options(selectinload(Payment.allocations))
        .where(Payment.id == id)
        .with_for_update()
    )
    if not payment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )

    if payment.status == PaymentStatus.CANCELLED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_CANCELLED",
            message="Biên lai này đã được hủy trước đó.",
            details=[
                {
                    "field": "status",
                    "message": f"Biên lai {payment.receipt_no} đã ở trạng thái CANCELLED.",
                }
            ],
        )

    allocations = list(payment.allocations or [])
    locked_items_by_id: Dict[int, InvoiceItem] = {}
    affected_invoice_ids: List[int] = []

    if allocations:
        alloc_item_ids = [alloc.invoice_item_id for alloc in allocations]
        locked_items = db.scalars(
            select(InvoiceItem)
            .options(joinedload(InvoiceItem.invoice))
            .where(InvoiceItem.id.in_(alloc_item_ids))
            .order_by(InvoiceItem.id.asc())
            .with_for_update(of=InvoiceItem)
        ).all()
        locked_items_by_id = {item.id: item for item in locked_items}

        seen_invoice_ids = set()
        for item in locked_items:
            if item.invoice and item.invoice_id not in seen_invoice_ids:
                seen_invoice_ids.add(item.invoice_id)
                affected_invoice_ids.append(item.invoice_id)

    # Kiểm tra số dư có khả dụng trước khi hủy nếu biên lai có nộp thừa (Household đã được khóa ở đầu giao dịch)
    credit_dec = Decimal(str(payment.credit_amount))
    if credit_dec > Decimal("0"):
        available_credit = Decimal(
            str(
                db.scalar(
                    select(func.coalesce(func.sum(HouseholdCreditLedger.amount), 0)).where(
                        HouseholdCreditLedger.household_id == payment.household_id
                    )
                )
                or 0
            )
        )
        if available_credit < credit_dec:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="CREDIT_ALREADY_APPLIED",
                message="Không thể hủy biên lai vì số dư có từ biên lai này đã được khấu trừ vào kỳ thu khác.",
                details=[
                    {
                        "field": "credit_amount",
                        "message": (
                            f"Số dư có khả dụng hiện tại ({_to_vnd_int(available_credit):,} đ) "
                            f"nhỏ hơn phần cần hoàn trừ ({_to_vnd_int(credit_dec):,} đ)."
                        ),
                    }
                ],
            )

    old_value = {
        "receipt_no": payment.receipt_no,
        "status": payment.status,
        "amount": _to_vnd_int(payment.amount),
        "allocated_amount": _to_vnd_int(payment.allocated_amount),
        "credit_amount": _to_vnd_int(payment.credit_amount),
    }

    now = datetime.now(timezone.utc)
    payment.status = PaymentStatus.CANCELLED.value
    payment.cancel_reason = payload.cancel_reason
    payment.cancelled_by = current_user.id
    payment.cancelled_at = now

    # Hoàn lại công nợ trên từng invoice_item đã gạch
    for alloc in allocations:
        item = locked_items_by_id.get(alloc.invoice_item_id)
        if item is not None:
            new_paid = Decimal(str(item.paid_amount)) - Decimal(str(alloc.amount))
            item.paid_amount = max(Decimal("0"), new_paid)

    if affected_invoice_ids:
        db.flush()
        affected_invoices = db.scalars(
            select(Invoice)
            .options(selectinload(Invoice.items))
            .where(Invoice.id.in_(affected_invoice_ids))
            .order_by(Invoice.id.asc())
            .with_for_update(of=Invoice)
        ).all()
        for inv in affected_invoices:
            _recompute_invoice_status(inv)
            inv.updated_at = now

    # Hoàn trừ số dư có (REVERSAL) nếu biên lai trước đó có phần nộp thừa
    if credit_dec > Decimal("0"):
        db.add(
            HouseholdCreditLedger(
                household_id=payment.household_id,
                entry_type="REVERSAL",
                amount=-credit_dec,
                payment_id=payment.id,
                invoice_id=None,
                note=f"Hoàn trừ số dư có do hủy biên lai {payment.receipt_no}: {payload.cancel_reason}",
                created_by=current_user.id,
                created_at=now,
            )
        )

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CANCEL_RECEIPT",
        entity_type="PAYMENT",
        entity_id=payment.id,
        old_value=old_value,
        new_value={
            "receipt_no": payment.receipt_no,
            "status": payment.status,
            "cancel_reason": payment.cancel_reason,
            "cancelled_by": current_user.id,
            "cancelled_at": now.isoformat(),
            "reversed_allocations": [
                {"invoice_item_id": alloc.invoice_item_id, "amount": _to_vnd_int(alloc.amount)}
                for alloc in allocations
            ],
            "reversed_credit_amount": _to_vnd_int(credit_dec),
        },
        reason=payload.cancel_reason,
    )

    db.commit()

    cancelled_payment = _load_payment_with_relations(db, payment.id)
    return _payment_to_schema(cancelled_payment or payment)


def load_payment_for_receipt(db: Session, payment_id: int) -> Optional[Payment]:
    """Tải đầy đủ dữ liệu biên lai (hộ, căn hộ, chủ hộ, người thu, phân bổ & kỳ thu) để kết xuất PDF không N+1."""
    return db.scalar(
        select(Payment)
        .options(
            joinedload(Payment.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment),
            joinedload(Payment.household).selectinload(Household.residents),
            joinedload(Payment.collector),
            selectinload(Payment.allocations)
            .joinedload(PaymentAllocation.invoice_item)
            .joinedload(InvoiceItem.fee_type),
            selectinload(Payment.allocations)
            .joinedload(PaymentAllocation.invoice_item)
            .joinedload(InvoiceItem.invoice)
            .joinedload(Invoice.billing_period),
        )
        .where(Payment.id == payment_id)
    )


def build_receipt_pdf_response(
    payment: Payment,
    print_count_override: Optional[int] = None,
) -> Response:
    """Sinh HTTP Response chứa file PDF biên lai (DOC-02) kèm header Content-Disposition."""
    effective_count = (
        int(print_count_override)
        if print_count_override is not None
        else int(payment.print_count or 1)
    )
    pdf_bytes = render_payment_receipt_pdf(payment, print_count_override=effective_count)
    filename = f"bien-lai-{payment.receipt_no}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Receipt-Print-Count": str(effective_count),
        },
    )


# =====================================================================
# US-20: GET /payments/{id}/receipt — Xuất biên lai PDF (DOC-02)
# =====================================================================
@router.get(
    "/payments/{id}/receipt",
    status_code=status.HTTP_200_OK,
    tags=["Cashier"],
    summary="Xuất biên lai PDF",
    description=(
        "Xuất biên lai thu tiền điện tử định dạng PDF chuẩn tiếng Việt (DOC-02). "
        "Từ lần in thứ 2 trở đi, biên lai tự động đóng dấu chìm BẢN SAO (AC-20.2). "
        "Cư dân dùng `/portal/payments/{id}/receipt`. Phân quyền: TREASURER, ACCOUNTANT."
    ),
    operation_id="getPaymentReceipt",
    responses={
        200: {
            "description": "File PDF biên lai thu tiền",
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
def get_payment_receipt(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> Response:
    locked_payment = db.scalar(
        select(Payment).where(Payment.id == id).with_for_update()
    )
    if not locked_payment:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy biên lai thanh toán.",
            details=[{"field": "id", "message": f"Biên lai với ID {id} không tồn tại."}],
        )

    # Giữ khóa dòng FOR UPDATE xuyên suốt quá trình render PDF để bảo toàn snapshot print_count (BE-04)
    next_print_count = int(locked_payment.print_count or 0) + 1
    locked_payment.print_count = next_print_count
    db.flush()

    loaded_payment = load_payment_for_receipt(db, locked_payment.id)
    pdf_response = build_receipt_pdf_response(
        loaded_payment or locked_payment,
        print_count_override=next_print_count,
    )
    db.commit()
    return pdf_response
