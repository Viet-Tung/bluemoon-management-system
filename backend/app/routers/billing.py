import calendar
import io
import math
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

import openpyxl
from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem, UtilityReading
from app.models.fee import FeeExemption, FeeRate, FeeType
from app.models.property import ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, User
from app.models.vehicle import Vehicle
from app.schemas.billing import (
    BillingPeriod as BillingPeriodSchema,
    BillingPeriodCreate,
    BillingPeriodPage,
    BillingPeriodStatus,
    GenerateResult,
    Invoice as InvoiceSchema,
    InvoiceDetail,
    InvoicePage,
    InvoiceStatus,
    UtilityReading as UtilityReadingSchema,
    UtilityReadingCreate,
    UtilityReadingPage,
    UtilityReadingUpdate,
)
from app.services.credit_allocation import resolve_invoice_status_and_overdue
from app.services.receipt_pdf import render_invoice_notice_pdf

router = APIRouter(tags=["Billing"])


# =====================================================================
# 1. KỲ THU PHÍ (BILLING PERIODS)
# =====================================================================

@router.get(
    "/billing-periods",
    response_model=BillingPeriodPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách kỳ thu",
    description="Tra cứu danh sách kỳ thu có phân trang và lọc theo trạng thái (US-17). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="listBillingPeriods",
)
def list_billing_periods(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Kích thước trang (1-100)"),
    status_filter: Optional[BillingPeriodStatus] = Query(
        default=None, alias="status", description="Lọc theo trạng thái (DRAFT, OPEN, CLOSED)"
    ),
    year: Optional[int] = Query(default=None, ge=2000, le=2100, description="Lọc theo năm (VD: 2026)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> BillingPeriodPage:
    """Danh sách kỳ thu phí có phân trang (US-17)."""
    stmt = select(BillingPeriod)
    if status_filter is not None:
        stmt = stmt.where(BillingPeriod.status == status_filter.value)

    if year is not None:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
        stmt = stmt.where(BillingPeriod.period_month >= start_date, BillingPeriod.period_month <= end_date)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size
    items = db.execute(
        stmt.order_by(BillingPeriod.period_month.desc(), BillingPeriod.id.desc())
        .offset(offset)
        .limit(page_size)
    ).scalars().all()

    return BillingPeriodPage(
        items=list(items),
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/billing-periods",
    response_model=BillingPeriodSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo kỳ thu mới",
    description="Tạo kỳ tính phí hàng tháng mới (ngày 1 của tháng) (US-17). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="createBillingPeriod",
)
def create_billing_period(
    req: BillingPeriodCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> BillingPeriodSchema:
    """Tạo kỳ thu mới (US-17)."""
    # 1. Kiểm tra trùng kỳ thu (tháng đã tồn tại)
    existing = db.execute(
        select(BillingPeriod).where(BillingPeriod.period_month == req.period_month)
    ).scalar_one_or_none()

    if existing:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_PERIOD",
            message=f"Kỳ thu phí tháng {req.period_month.strftime('%m/%Y')} đã tồn tại.",
            details=[
                {"field": "period_month", "message": f"Kỳ thu cho tháng {req.period_month} đã được tạo trước đó."}
            ],
        )

    # 2. Tạo bản ghi BillingPeriod
    period = BillingPeriod(
        period_month=req.period_month,
        name=req.name,
        cycle=req.cycle.value,
        due_date=req.due_date,
        status=BillingPeriodStatus.DRAFT.value,
        created_by=current_user.id,
    )
    db.add(period)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_PERIOD",
            message=f"Kỳ thu phí tháng {req.period_month.strftime('%m/%Y')} đã tồn tại.",
            details=[
                {"field": "period_month", "message": f"Kỳ thu cho tháng {req.period_month} đã được tạo trước đó."}
            ],
        )

    # 3. Ghi Audit Log (US-32)
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    audit = AuditLog(
        user_id=current_user.id,
        action="CREATE_BILLING_PERIOD",
        entity_type="BILLING_PERIOD",
        entity_id=str(period.id),
        old_value=None,
        new_value={
            "id": period.id,
            "period_month": str(period.period_month),
            "name": period.name,
            "cycle": period.cycle,
            "due_date": str(period.due_date),
            "status": period.status,
        },
        reason=f"Tạo kỳ thu phí mới '{period.name}' cho tháng {period.period_month.strftime('%m/%Y')}.",
        ip_address=client_ip,
        user_agent=user_agent,
    )
    db.add(audit)
    db.commit()
    db.refresh(period)

    return period


@router.get(
    "/billing-periods/{id}",
    response_model=BillingPeriodSchema,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết kỳ thu",
    description="Tra cứu chi tiết một kỳ thu phí theo ID (US-17). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="getBillingPeriod",
)
def get_billing_period(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> BillingPeriodSchema:
    """Chi tiết kỳ thu (US-17)."""
    period = db.get(BillingPeriod, id)
    if not period:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy kỳ thu phí.",
            details=[{"field": "id", "message": f"Kỳ thu với ID {id} không tồn tại."}],
        )
    return period


# =====================================================================
# 2. ĐỘNG CƠ TÍNH PHÍ GỬI XE & TỔNG HỢP (US-37, US-17)
# =====================================================================

def _is_fee_applicable_for_period(cycle: str, period_month: date) -> bool:
    """Kiểm tra chu kỳ khoản thu có phát sinh trong tháng kỳ thu hay không."""
    if cycle == "MONTHLY":
        return True
    if cycle == "QUARTERLY":
        return period_month.month in (1, 4, 7, 10)
    if cycle == "YEARLY":
        return period_month.month == 1
    return True


@router.post(
    "/billing-periods/{id}/generate",
    response_model=GenerateResult,
    status_code=status.HTTP_200_OK,
    summary="Chạy động cơ tính phí tự động cho toàn bộ hộ",
    description="Tự động tính phí gửi xe (US-37) và phí quản lý (US-17), snapshot đơn giá và lập giấy báo nộp tiền cho toàn bộ hộ. Quyền: ADMIN, ACCOUNTANT.",
    operation_id="generateInvoices",
)
def generate_invoices(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> GenerateResult:
    """Chạy động cơ tính phí gửi xe và lập giấy báo nộp phí (US-37, AC-37.1, US-17)."""
    # 1. Kiểm tra tồn tại của Kỳ thu
    period = db.get(BillingPeriod, id)
    if not period:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy kỳ thu phí.",
            details=[{"field": "id", "message": f"Kỳ thu với ID {id} không tồn tại."}],
        )

    # 2. Kiểm tra nếu kỳ thu đã chốt (CLOSED) -> chặn không cho tính lại (409 PERIOD_CLOSED)
    if period.status == BillingPeriodStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_CLOSED",
            message="Kỳ thu phí đã chốt, không thể tính lại phí.",
            details=[{"field": "status", "message": "Kỳ thu đang ở trạng thái CLOSED."}],
        )

    # 3. Kiểm tra xem kỳ này đã phát sinh biên lai thanh toán chưa -> chặn (409 PERIOD_HAS_PAYMENTS)
    has_payments = db.execute(
        select(Invoice.id).where(
            Invoice.billing_period_id == id,
            Invoice.paid_amount > Decimal("0"),
        )
    ).first()
    if has_payments:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_HAS_PAYMENTS",
            message="Kỳ thu phí đã có biên lai thanh toán, không thể tạo lại.",
            details=[
                {"field": "billing_period_id", "message": "Đã có hộ gia đình thanh toán phí trong kỳ thu này."}
            ],
        )

    # 4. Nếu đã có hóa đơn cũ trong kỳ (nhưng chưa có payment), xóa sạch để tái tạo lại (idempotent regeneration)
    old_inv_ids = select(Invoice.id).where(Invoice.billing_period_id == id)
    db.execute(
        delete(HouseholdCreditLedger).where(
            HouseholdCreditLedger.invoice_id.in_(old_inv_ids),
            HouseholdCreditLedger.entry_type == "APPLIED",
        )
    )
    db.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id.in_(old_inv_ids)))
    db.execute(delete(Invoice).where(Invoice.billing_period_id == id))
    db.flush()

    # 5. Lấy danh sách tất cả Hộ gia đình đang ACTIVE
    households = db.execute(
        select(Household).where(Household.status == "ACTIVE").order_by(Household.id)
    ).scalars().all()

    # 6. Chuẩn bị danh mục khoản thu BẮT BUỘC ACTIVE phù hợp chu kỳ (loại trừ quỹ tự nguyện và thu hộ tiện ích)
    fee_types = [
        ft
        for ft in db.execute(
            select(FeeType).where(
                FeeType.status == "ACTIVE",
                FeeType.is_mandatory.is_(True),
                FeeType.is_pass_through.is_(False),
                FeeType.calc_method != "METERED",
            )
        ).scalars().all()
        if _is_fee_applicable_for_period(ft.cycle, period.period_month)
    ]

    parking_fee_types: Dict[str, List[FeeType]] = {}
    area_fee_types: List[FeeType] = []
    household_fee_types: List[FeeType] = []
    person_fee_types: List[FeeType] = []
    for ft in fee_types:
        if ft.calc_method == "PER_VEHICLE" and ft.vehicle_type:
            parking_fee_types.setdefault(ft.vehicle_type, []).append(ft)
        elif ft.calc_method == "PER_M2":
            area_fee_types.append(ft)
        elif ft.calc_method == "PER_HOUSEHOLD":
            household_fee_types.append(ft)
        elif ft.calc_method == "PER_PERSON":
            person_fee_types.append(ft)

    # 7. Lấy đơn giá FeeRate có hiệu lực tại ngày period_month
    effective_rates: Dict[int, FeeRate] = {}
    for ft in fee_types:
        rate = db.execute(
            select(FeeRate)
            .where(
                FeeRate.fee_type_id == ft.id,
                FeeRate.effective_from <= period.period_month,
                or_(FeeRate.effective_to.is_(None), FeeRate.effective_to >= period.period_month),
            )
            .order_by(FeeRate.effective_from.desc(), FeeRate.id.desc())
        ).scalars().first()
        if rate:
            effective_rates[ft.id] = rate

    # 8. Tối ưu hóa truy vấn: Pre-fetch dữ liệu theo batch để tránh N+1 queries (NFR-005 <= 10s cho 1.000 hộ)
    # 8.1. Thông tin cư trú / căn hộ có hiệu lực trong kỳ
    last_day = calendar.monthrange(period.period_month.year, period.period_month.month)[1]
    period_end_date = date(period.period_month.year, period.period_month.month, last_day)
    all_occupancies = db.execute(
        select(ApartmentOccupancy)
        .where(
            ApartmentOccupancy.start_date <= period_end_date,
            or_(
                ApartmentOccupancy.end_date.is_(None),
                ApartmentOccupancy.end_date >= period.period_month,
            ),
        )
        .order_by(ApartmentOccupancy.start_date.desc(), ApartmentOccupancy.id.desc())
        .options(joinedload(ApartmentOccupancy.apartment))
    ).scalars().all()
    occupancy_by_household: Dict[int, ApartmentOccupancy] = {}
    for occ in all_occupancies:
        if occ.household_id not in occupancy_by_household:
            occupancy_by_household[occ.household_id] = occ

    # 8.2. Danh sách phương tiện ACTIVE
    all_vehicles = db.execute(
        select(Vehicle).where(Vehicle.status == "ACTIVE")
    ).scalars().all()
    vehicles_by_household: Dict[int, Counter] = {}
    for v in all_vehicles:
        if v.household_id not in vehicles_by_household:
            vehicles_by_household[v.household_id] = Counter()
        vehicles_by_household[v.household_id][v.vehicle_type] += 1

    # 8.3. Chính sách miễn giảm ACTIVE có hiệu lực trong kỳ
    all_exemptions = db.execute(
        select(FeeExemption).where(
            FeeExemption.status == "ACTIVE",
            FeeExemption.valid_from <= period.period_month,
            or_(FeeExemption.valid_to.is_(None), FeeExemption.valid_to >= period.period_month),
        )
    ).scalars().all()
    exemptions_by_household: Dict[int, Dict[int, FeeExemption]] = {}
    for ex in all_exemptions:
        if ex.household_id not in exemptions_by_household:
            exemptions_by_household[ex.household_id] = {}
        exemptions_by_household[ex.household_id][ex.fee_type_id] = ex

    # 8.4. Tính nợ cũ lũy kế từ các kỳ trước (period_month < period.period_month)
    prev_debt_rows = db.execute(
        select(
            Invoice.household_id,
            func.coalesce(
                func.sum(
                    Invoice.fee_amount
                    - Invoice.discount_amount
                    - Invoice.credit_applied
                    - Invoice.paid_amount
                ),
                0,
            ).label("total_debt"),
        )
        .join(BillingPeriod, Invoice.billing_period_id == BillingPeriod.id)
        .where(BillingPeriod.period_month < period.period_month)
        .group_by(Invoice.household_id)
    ).all()
    previous_debt_by_household: Dict[int, Decimal] = {
        row[0]: max(
            Decimal("0"),
            Decimal(str(row[1])).quantize(Decimal("1"), rounding=ROUND_HALF_UP),
        )
        for row in prev_debt_rows
    }

    # 8.5. Số dư có khả dụng (credit_balance) từ sổ cái household_credit_ledger (AC-17.1)
    credit_rows = db.execute(
        select(
            HouseholdCreditLedger.household_id,
            func.coalesce(func.sum(HouseholdCreditLedger.amount), 0),
        ).group_by(HouseholdCreditLedger.household_id)
    ).all()
    credit_by_household: Dict[int, Decimal] = {
        row[0]: max(
            Decimal("0"),
            Decimal(str(row[1])).quantize(Decimal("1"), rounding=ROUND_HALF_UP),
        )
        for row in credit_rows
    }

    # 8.7. Đếm số nhân khẩu đang cư trú (THUONG_TRU, TAM_VANG) cho khoản thu PER_PERSON
    resident_rows = db.execute(
        select(Resident.household_id, func.count(Resident.id))
        .where(
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(("THUONG_TRU", "TAM_VANG")),
        )
        .group_by(Resident.household_id)
    ).all()
    residents_by_household: Dict[int, int] = {row[0]: int(row[1]) for row in resident_rows}

    # Hàm trợ giúp tính số tiền miễn giảm an toàn
    def _calc_item_discount(gross: Decimal, exemption: Optional[FeeExemption]) -> Decimal:
        if not exemption:
            return Decimal("0")
        if exemption.discount_type == "PERCENT":
            pct = Decimal(str(exemption.discount_value))
            discount = (gross * pct / Decimal("100")).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
            return min(gross, discount)
        elif exemption.discount_type == "AMOUNT":
            discount = Decimal(str(exemption.discount_value)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
            return min(gross, discount)
        return Decimal("0")

    # 9. Vòng lặp tính toán chi tiết từng hộ
    created_invoices: List[Invoice] = []
    applied_credits: List[Tuple[Invoice, Decimal]] = []
    total_fee_amount = Decimal("0")

    for hh in households:
        occupancy = occupancy_by_household.get(hh.id)
        apartment_id: Optional[int] = None
        apartment_area = Decimal("0")
        has_apartment = False

        if occupancy and occupancy.apartment:
            apartment_id = occupancy.apartment_id
            apartment_area = Decimal(str(occupancy.apartment.area_m2))
            has_apartment = True

        # Tuân thủ CHECK (apartment_area > 0) trong 01_schema.sql: chỉ lập giấy báo cho hộ đang gắn căn hộ hợp lệ
        if not has_apartment or apartment_area <= Decimal("0"):
            continue

        vehicle_counts = vehicles_by_household.get(hh.id, Counter())
        exemptions_map = exemptions_by_household.get(hh.id, {})
        added_fee_types: set = set()
        invoice_items: List[InvoiceItem] = []

        def _append_mandatory_item(ft: FeeType, qty: Decimal, desc: str) -> None:
            rate = effective_rates.get(ft.id)
            if not rate or rate.unit_price is None or ft.id in added_fee_types:
                return
            added_fee_types.add(ft.id)
            price = Decimal(str(rate.unit_price))
            gross = (qty * price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            ex = exemptions_map.get(ft.id)
            discount = _calc_item_discount(gross, ex)
            net = gross - discount
            invoice_items.append(
                InvoiceItem(
                    fee_type_id=ft.id,
                    quantity=qty,
                    unit_price=price,
                    gross_amount=gross,
                    discount_amount=discount,
                    net_amount=net,
                    credit_applied=Decimal("0"),
                    paid_amount=Decimal("0"),
                    exemption_reason=ex.reason if (discount > Decimal("0") and ex is not None) else None,
                    description=desc,
                )
            )

        # A. Phí gửi xe theo từng loại xe (US-37)
        for v_type in ("MOTORBIKE", "CAR", "BICYCLE"):
            count = vehicle_counts.get(v_type, 0)
            if count > 0:
                for ft in parking_fee_types.get(v_type, []):
                    rate = effective_rates.get(ft.id)
                    if rate and rate.unit_price is not None:
                        _append_mandatory_item(ft, Decimal(str(count)), f"{count} {ft.name} × {int(rate.unit_price):,} đ")

        # B. Phí theo diện tích m² (US-17)
        if has_apartment and apartment_area > Decimal("0"):
            for area_ft in area_fee_types:
                rate = effective_rates.get(area_ft.id)
                if rate and rate.unit_price is not None:
                    _append_mandatory_item(area_ft, apartment_area, f"{apartment_area:g} m² × {int(rate.unit_price):,} đ")

        # C. Phí cố định theo hộ (PER_HOUSEHOLD)
        for hh_ft in household_fee_types:
            rate = effective_rates.get(hh_ft.id)
            if rate and rate.unit_price is not None:
                _append_mandatory_item(hh_ft, Decimal("1"), f"1 {hh_ft.unit_label} × {int(rate.unit_price):,} đ")

        # D. Phí theo đầu người (PER_PERSON - AC-14.6)
        member_count = residents_by_household.get(hh.id, 0)
        if member_count > 0:
            for person_ft in person_fee_types:
                rate = effective_rates.get(person_ft.id)
                if rate and rate.unit_price is not None:
                    _append_mandatory_item(person_ft, Decimal(str(member_count)), f"{member_count} {person_ft.unit_label} × {int(rate.unit_price):,} đ")

        # TỔNG HỢP HÓA ĐƠN & PHÂN BỔ CREDIT VÀO INVOICE_ITEMS (AC-17.1)
        hh_fee_amount = sum((it.gross_amount for it in invoice_items), Decimal("0"))
        hh_discount_amount = sum((it.discount_amount for it in invoice_items), Decimal("0"))
        hh_net_current = sum((it.net_amount for it in invoice_items), Decimal("0"))
        previous_debt = previous_debt_by_household.get(hh.id, Decimal("0"))
        gross_net_due = hh_fee_amount - hh_discount_amount + previous_debt
        available_credit = credit_by_household.get(hh.id, Decimal("0"))
        credit_applied = min(available_credit, max(Decimal("0"), gross_net_due))
        total_due = max(Decimal("0"), gross_net_due - credit_applied)

        # Phần credit sau khi bù nợ cũ được ghi trực tiếp vào InvoiceItem.credit_applied của kỳ hiện tại
        rem_item_credit = max(Decimal("0"), min(hh_net_current, credit_applied - previous_debt))
        for it in invoice_items:
            if rem_item_credit <= Decimal("0"):
                break
            take = min(rem_item_credit, it.net_amount)
            it.credit_applied = take
            rem_item_credit -= take

        current_unpaid = max(
            Decimal("0"),
            sum((it.net_amount - it.credit_applied for it in invoice_items), Decimal("0")),
        )
        status_val = "PAID" if (total_due == Decimal("0") or (invoice_items and current_unpaid == Decimal("0"))) else "UNPAID"

        inv = Invoice(
            billing_period_id=period.id,
            household_id=hh.id,
            apartment_id=apartment_id,
            apartment_area=apartment_area,
            fee_amount=hh_fee_amount,
            discount_amount=hh_discount_amount,
            previous_debt=previous_debt,
            credit_applied=credit_applied,
            total_due=total_due,
            paid_amount=Decimal("0"),
            status=status_val,
            items=invoice_items,
        )
        db.add(inv)
        created_invoices.append(inv)
        if credit_applied > Decimal("0"):
            applied_credits.append((inv, credit_applied))
        total_fee_amount += total_due

    if applied_credits:
        db.flush()
        for inv, credit_used in applied_credits:
            db.add(
                HouseholdCreditLedger(
                    household_id=inv.household_id,
                    entry_type="APPLIED",
                    amount=-credit_used,
                    invoice_id=inv.id,
                    note=f"Bù trừ số dư có vào kỳ thu {period.name}",
                    created_by=current_user.id,
                )
            )

    # 9. Cập nhật trạng thái Kỳ thu -> OPEN và ghi nhận thời điểm tính phí
    now = datetime.now(timezone.utc)
    period.status = BillingPeriodStatus.OPEN.value
    period.generated_at = now
    period.updated_at = now

    # 10. Ghi Audit Log (US-32)
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    audit = AuditLog(
        user_id=current_user.id,
        action="GENERATE_INVOICES",
        entity_type="BILLING_PERIOD",
        entity_id=str(period.id),
        old_value=None,
        new_value={
            "period_id": period.id,
            "period_month": str(period.period_month),
            "households_processed": len(households),
            "invoices_created": len(created_invoices),
            "total_fee_amount": int(total_fee_amount),
        },
        reason=f"Chạy động cơ tính phí kỳ '{period.name}': xử lý {len(households)} hộ, tạo {len(created_invoices)} giấy báo, tổng tiền {int(total_fee_amount):,} đ.",
        ip_address=client_ip,
        user_agent=user_agent,
    )
    db.add(audit)
    db.commit()

    return GenerateResult(
        households_processed=len(households),
        invoices_created=len(created_invoices),
        total_fee_amount=int(total_fee_amount),
    )


@router.post(
    "/billing-periods/{id}/close",
    response_model=BillingPeriodSchema,
    status_code=status.HTTP_200_OK,
    summary="Chốt kỳ thu",
    description="Chốt kỳ thu phí (sau khi chốt không thể sửa đổi hay chạy lại tính phí) (US-17). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="closeBillingPeriod",
)
def close_billing_period(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> BillingPeriodSchema:
    """Chốt kỳ thu phí (US-17)."""
    period = db.get(BillingPeriod, id)
    if not period:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy kỳ thu phí.",
            details=[{"field": "id", "message": f"Kỳ thu với ID {id} không tồn tại."}],
        )

    if period.status == BillingPeriodStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_CLOSED",
            message="Kỳ thu phí đã ở trạng thái chốt (CLOSED).",
            details=[{"field": "status", "message": "Kỳ thu này đã được chốt trước đó."}],
        )

    if period.status == BillingPeriodStatus.DRAFT.value or period.generated_at is None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_NOT_GENERATED",
            message="Kỳ thu chưa được chạy tính phí, không thể chốt kỳ.",
            details=[{"field": "status", "message": "Vui lòng chạy tính phí trước khi chốt kỳ thu."}],
        )

    old_status = period.status
    now = datetime.now(timezone.utc)
    period.status = BillingPeriodStatus.CLOSED.value
    period.closed_at = now
    period.updated_at = now

    # Ghi Audit Log (US-32)
    client_ip = sanitize_ip_address(request.client.host if request.client else None)
    user_agent = request.headers.get("user-agent")
    audit = AuditLog(
        user_id=current_user.id,
        action="CLOSE_BILLING_PERIOD",
        entity_type="BILLING_PERIOD",
        entity_id=str(period.id),
        old_value={"status": old_status},
        new_value={"status": period.status, "closed_at": now.isoformat()},
        reason=f"Chốt kỳ thu phí '{period.name}'.",
        ip_address=client_ip,
        user_agent=user_agent,
    )
    db.add(audit)
    db.commit()
    db.refresh(period)

    return period


# =====================================================================
# 3. GIẤY BÁO NỘP PHÍ (INVOICES)
# =====================================================================

def _serialize_invoice(inv: Invoice) -> InvoiceSchema:
    eff_status, due_dt, days_over = resolve_invoice_status_and_overdue(inv)
    return InvoiceSchema.model_validate(inv).model_copy(
        update={"status": eff_status, "due_date": due_dt, "days_overdue": days_over}
    )


def _serialize_invoice_detail(inv: Invoice) -> InvoiceDetail:
    eff_status, due_dt, days_over = resolve_invoice_status_and_overdue(inv)
    return InvoiceDetail.model_validate(inv).model_copy(
        update={"status": eff_status, "due_date": due_dt, "days_overdue": days_over}
    )


@router.get(
    "/invoices",
    response_model=InvoicePage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách giấy báo nộp phí",
    description="Tra cứu danh sách giấy báo nộp phí có phân trang, bộ lọc theo kỳ, theo hộ, theo trạng thái (US-17, US-47). Quyền: BQT, ACCOUNTANT.",
    operation_id="listInvoices",
)
def list_invoices(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Kích thước trang (1-100)"),
    billing_period_id: Optional[int] = Query(default=None, description="Lọc theo ID kỳ thu"),
    household_id: Optional[int] = Query(default=None, description="Lọc theo ID hộ gia đình"),
    status_filter: Optional[InvoiceStatus] = Query(
        default=None, alias="status", description="Lọc theo trạng thái thanh toán (UNPAID, PARTIAL, PAID, OVERDUE)"
    ),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> InvoicePage:
    """Tra cứu danh sách giấy báo nộp phí (US-17, US-47)."""
    stmt = select(Invoice)

    if billing_period_id is not None:
        stmt = stmt.where(Invoice.billing_period_id == billing_period_id)

    if household_id is not None:
        stmt = stmt.where(Invoice.household_id == household_id)

    if status_filter is not None:
        today = date.today()
        if status_filter == InvoiceStatus.OVERDUE:
            stmt = stmt.join(BillingPeriod, BillingPeriod.id == Invoice.billing_period_id).where(
                Invoice.status != "PAID",
                BillingPeriod.due_date < today,
            )
        elif status_filter in (InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL):
            stmt = stmt.join(BillingPeriod, BillingPeriod.id == Invoice.billing_period_id).where(
                Invoice.status == status_filter.value,
                BillingPeriod.due_date >= today,
            )
        else:
            stmt = stmt.where(Invoice.status == InvoiceStatus.PAID.value)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size
    items = db.execute(
        stmt.options(
            joinedload(Invoice.billing_period),
            joinedload(Invoice.household),
            joinedload(Invoice.apartment),
        )
        .order_by(Invoice.id.desc())
        .offset(offset)
        .limit(page_size)
    ).scalars().all()

    return InvoicePage(
        items=[_serialize_invoice(inv) for inv in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/invoices/{id}",
    response_model=InvoiceDetail,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết giấy báo nộp phí (kèm từng khoản phí)",
    description="Tra cứu chi tiết một giấy báo nộp phí kèm danh sách từng dòng phí chi tiết (US-47, US-37). Quyền: BQT, ACCOUNTANT.",
    operation_id="getInvoice",
)
def get_invoice(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> InvoiceDetail:
    """Chi tiết giấy báo nộp phí kèm danh sách từng khoản phí (US-47)."""
    invoice = db.execute(
        select(Invoice)
        .where(Invoice.id == id)
        .options(
            joinedload(Invoice.billing_period),
            selectinload(Invoice.items).joinedload(InvoiceItem.fee_type),
            joinedload(Invoice.household),
            joinedload(Invoice.apartment),
        )
    ).scalar_one_or_none()

    if not invoice:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy giấy báo nộp phí.",
            details=[{"field": "id", "message": f"Giấy báo với ID {id} không tồn tại."}],
        )

    return _serialize_invoice_detail(invoice)


@router.get(
    "/invoices/{id}/notice",
    status_code=status.HTTP_200_OK,
    summary="Xuất PDF giấy báo nộp phí cho một hộ",
    description="Xuất giấy báo ghi rõ diện tích, đơn giá × số lượng từng khoản, miễn giảm, nợ cũ, số dư có, tổng phải nộp và hạn nộp (US-47, AC-47.1). Quyền: BQT, ACCOUNTANT.",
    operation_id="getInvoiceNoticePdf",
)
def get_invoice_notice_pdf(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> Response:
    invoice = db.execute(
        select(Invoice)
        .where(Invoice.id == id)
        .options(
            joinedload(Invoice.billing_period),
            joinedload(Invoice.household).selectinload(Household.residents),
            joinedload(Invoice.apartment),
            selectinload(Invoice.items).joinedload(InvoiceItem.fee_type),
        )
    ).scalar_one_or_none()
    if not invoice:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy giấy báo nộp phí.",
        )

    pdf_bytes = render_invoice_notice_pdf([invoice], invoice.billing_period)
    hh_code = invoice.household_code or f"hh-{invoice.household_id}"
    period_tag = invoice.billing_period.period_month.strftime("%Y-%m") if invoice.billing_period else "ky-thu"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="giay-bao-{hh_code}-{period_tag}.pdf"'},
    )


@router.get(
    "/billing-periods/{id}/notices",
    status_code=status.HTTP_200_OK,
    summary="In / xuất hàng loạt giấy báo nộp phí cho toàn bộ hộ trong kỳ thu",
    description="Kết xuất hàng loạt giấy báo nộp phí (tối đa 1.000 hộ) ra PDF gộp hoặc Excel bảng kê chi tiết theo AC-47.1. Quyền: BQT, ACCOUNTANT.",
    operation_id="exportBillingPeriodNotices",
)
def export_billing_period_notices(
    id: int,
    format_param: str = Query(default="pdf", alias="format", description="Định dạng xuất: pdf hoặc xlsx"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> Response:
    fmt = format_param.strip().lower()
    if fmt not in ("pdf", "xlsx"):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Định dạng xuất giấy báo chỉ hỗ trợ `pdf` hoặc `xlsx`.",
            details=[{"field": "format", "message": f"Giá trị không hợp lệ: {format_param}"}],
        )

    period = db.get(BillingPeriod, id)
    if not period:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy kỳ thu phí.",
        )

    invoices = db.scalars(
        select(Invoice)
        .where(Invoice.billing_period_id == id)
        .options(
            joinedload(Invoice.billing_period),
            joinedload(Invoice.household).selectinload(Household.residents),
            joinedload(Invoice.apartment),
            selectinload(Invoice.items).joinedload(InvoiceItem.fee_type),
        )
        .order_by(Invoice.id.asc())
        .limit(1000)
    ).all()

    period_tag = period.period_month.strftime("%Y-%m")
    if fmt == "pdf":
        pdf_bytes = render_invoice_notice_pdf(invoices, period)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="giay-bao-ky-{period_tag}.pdf"'},
        )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"GiayBao_{period_tag}"
    ws.append([
        "STT",
        "Mã hộ",
        "Căn hộ",
        "Diện tích (m²)",
        "Khoản thu",
        "Diễn giải",
        "Thành tiền",
        "Miễn giảm",
        "Lý do miễn giảm",
        "Số dư có dòng",
        "Nợ cũ kỳ trước",
        "Tổng phải nộp kỳ này",
        "Đã nộp",
        "Trạng thái",
        "Hạn nộp",
    ])
    row_no = 0
    for inv in invoices:
        eff_status, due_dt, _ = resolve_invoice_status_and_overdue(inv)
        due_str = due_dt.isoformat() if due_dt else ""
        inv_items = inv.items or []
        if not inv_items:
            row_no += 1
            ws.append([
                row_no,
                inv.household_code,
                inv.apartment_code,
                float(inv.apartment_area or 0),
                "—",
                "Không phát sinh phí mới",
                0,
                0,
                "",
                0,
                int(round(inv.previous_debt or 0)),
                int(round(inv.total_due or 0)),
                int(round(inv.paid_amount or 0)),
                eff_status.value,
                due_str,
            ])
        for it in inv_items:
            row_no += 1
            ws.append([
                row_no,
                inv.household_code,
                inv.apartment_code,
                float(inv.apartment_area or 0),
                it.fee_name,
                it.description or "",
                int(round(it.gross_amount or 0)),
                int(round(it.discount_amount or 0)),
                it.exemption_reason or "",
                int(round(it.credit_applied or 0)),
                int(round(inv.previous_debt or 0)),
                int(round(inv.total_due or 0)),
                int(round(inv.paid_amount or 0)),
                eff_status.value,
                due_str,
            ])

    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="giay-bao-ky-{period_tag}.xlsx"'},
    )


# =====================================================================
# 4. CHỈ SỐ TIÊU THỤ ĐIỆN / NƯỚC (UTILITY READINGS - US-38)
# =====================================================================

@router.get(
    "/utility-readings",
    response_model=UtilityReadingPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách chỉ số điện/nước",
    description="Tra cứu danh sách chỉ số điện/nước có phân trang và bộ lọc (US-38). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="listUtilityReadings",
)
def list_utility_readings(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Kích thước trang (1-100)"),
    billing_period_id: Optional[int] = Query(default=None, description="Lọc theo ID kỳ thu"),
    fee_type_id: Optional[int] = Query(default=None, description="Lọc theo ID khoản thu"),
    household_id: Optional[int] = Query(default=None, description="Lọc theo ID hộ gia đình"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> UtilityReadingPage:
    """Tra cứu danh sách chỉ số điện/nước có phân trang (US-38)."""
    stmt = select(UtilityReading)
    if billing_period_id is not None:
        stmt = stmt.where(UtilityReading.billing_period_id == billing_period_id)
    if fee_type_id is not None:
        stmt = stmt.where(UtilityReading.fee_type_id == fee_type_id)
    if household_id is not None:
        stmt = stmt.where(UtilityReading.household_id == household_id)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size
    items = db.execute(
        stmt.order_by(UtilityReading.id.desc())
        .offset(offset)
        .limit(page_size)
    ).scalars().all()

    return UtilityReadingPage(
        items=list(items),
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/utility-readings",
    response_model=UtilityReadingSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Nhập chỉ số điện/nước",
    description="Nhập chỉ số điện/nước mới cho hộ gia đình trong kỳ thu (US-38). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="createUtilityReading",
)
def create_utility_reading(
    req: UtilityReadingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityReadingSchema:
    """Nhập chỉ số điện/nước (US-38)."""
    # 1. Kiểm tra hộ gia đình tồn tại
    household = db.get(Household, req.household_id)
    if not household:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy hộ gia đình.",
            details=[{"field": "household_id", "message": f"Hộ gia đình với ID {req.household_id} không tồn tại."}],
        )

    # 2. Kiểm tra kỳ thu tồn tại và chưa đóng
    period = db.get(BillingPeriod, req.billing_period_id)
    if not period:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy kỳ thu phí.",
            details=[{"field": "billing_period_id", "message": f"Kỳ thu với ID {req.billing_period_id} không tồn tại."}],
        )
    if period.status == BillingPeriodStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_CLOSED",
            message="Kỳ thu phí đã đóng, không thể nhập chỉ số mới.",
            details=[{"field": "billing_period_id", "message": f"Kỳ thu {period.name} đã ở trạng thái CLOSED."}],
        )

    # 3. Kiểm tra khoản thu (fee_type) tồn tại và là loại tính theo chỉ số (METERED / PER_INDEX)
    fee_type = db.get(FeeType, req.fee_type_id)
    if not fee_type:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy loại phí.",
            details=[{"field": "fee_type_id", "message": f"Khoản thu với ID {req.fee_type_id} không tồn tại."}],
        )
    if fee_type.calc_method not in ("METERED", "PER_INDEX"):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Khoản thu '{fee_type.name}' có phương pháp tính '{fee_type.calc_method}', không hỗ trợ nhập chỉ số công tơ.",
            details=[{"field": "fee_type_id", "message": "Chỉ chấp nhận khoản thu có phương pháp tính theo chỉ số (METERED)."}],
        )

    # 4. Kiểm tra trùng lặp chỉ số (household_id, fee_type_id, billing_period_id)
    existing = db.execute(
        select(UtilityReading).where(
            UtilityReading.household_id == req.household_id,
            UtilityReading.fee_type_id == req.fee_type_id,
            UtilityReading.billing_period_id == req.billing_period_id,
        )
    ).scalar_one_or_none()
    if existing:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_READING",
            message="Chỉ số cho dịch vụ này của hộ trong kỳ đã tồn tại.",
            details=[
                {
                    "field": "fee_type_id",
                    "message": f"Hộ {household.household_code} đã có chỉ số {fee_type.name} trong kỳ {period.name}.",
                }
            ],
        )

    # 5. Xác định đơn giá (unit_price)
    if req.unit_price is not None:
        unit_price = Decimal(str(req.unit_price))
    else:
        # Lấy đơn giá hiệu lực tại ngày bắt đầu kỳ thu (period_month)
        fee_rate = db.execute(
            select(FeeRate)
            .where(
                FeeRate.fee_type_id == req.fee_type_id,
                FeeRate.effective_from <= period.period_month,
                or_(FeeRate.effective_to.is_(None), FeeRate.effective_to >= period.period_month),
            )
            .order_by(FeeRate.effective_from.desc(), FeeRate.id.desc())
        ).scalars().first()

        if not fee_rate:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message=f"Không tìm thấy biểu giá hiệu lực cho khoản thu '{fee_type.name}' tại kỳ {period.name}.",
                details=[{"field": "unit_price", "message": "Vui lòng nhập đơn giá hoặc cấu hình biểu giá cho khoản thu."}],
            )
        unit_price = Decimal(str(fee_rate.unit_price))

    # 6. Tính toán amount
    prev_idx = Decimal(str(req.previous_index))
    curr_idx = Decimal(str(req.current_index))
    consumption = curr_idx - prev_idx
    amount = (consumption * unit_price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    # 7. Tạo bản ghi UtilityReading
    # Lưu ý: Cột `consumption` là Computed trong model, DB tự tính nên KHÔNG truyền `consumption` vào constructor!
    reading = UtilityReading(
        household_id=req.household_id,
        fee_type_id=req.fee_type_id,
        billing_period_id=req.billing_period_id,
        previous_index=prev_idx,
        current_index=curr_idx,
        unit_price=unit_price,
        amount=amount,
        recorded_by=current_user.id,
    )
    db.add(reading)
    try:
        db.commit()
        db.refresh(reading)
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_READING",
            message="Chỉ số cho dịch vụ này của hộ trong kỳ đã tồn tại.",
        ) from exc

    # 8. Ghi nhận AuditLog
    audit = AuditLog(
        user_id=current_user.id,
        action="CREATE_UTILITY_READING",
        entity_type="UTILITY_READING",
        entity_id=str(reading.id),
        old_value=None,
        new_value={
            "household_id": reading.household_id,
            "fee_type_id": reading.fee_type_id,
            "billing_period_id": reading.billing_period_id,
            "previous_index": float(reading.previous_index),
            "current_index": float(reading.current_index),
            "consumption": float(reading.consumption),
            "unit_price": int(reading.unit_price),
            "amount": int(reading.amount),
        },
        ip_address=sanitize_ip_address(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(audit)
    db.commit()

    return reading


@router.patch(
    "/utility-readings/{id}",
    response_model=UtilityReadingSchema,
    status_code=status.HTTP_200_OK,
    summary="Sửa chỉ số điện/nước",
    description="Cập nhật chỉ số điện/nước và tính lại thành tiền (US-38). Quyền: ADMIN, ACCOUNTANT.",
    operation_id="updateUtilityReading",
)
def update_utility_reading(
    id: int,
    req: UtilityReadingUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityReadingSchema:
    """Cập nhật chỉ số điện/nước (US-38)."""
    # 1. Tìm bản ghi chỉ số
    reading = db.get(UtilityReading, id)
    if not reading:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message="Không tìm thấy bản ghi chỉ số điện/nước.",
            details=[{"field": "id", "message": f"Bản ghi chỉ số với ID {id} không tồn tại."}],
        )

    # 2. Kiểm tra kỳ thu đã đóng hay hóa đơn hộ này đã phát sinh thanh toán hay chưa
    period = db.get(BillingPeriod, reading.billing_period_id)
    if period and period.status == BillingPeriodStatus.CLOSED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_CLOSED",
            message="Kỳ thu phí đã đóng, không thể chỉnh sửa chỉ số.",
            details=[{"field": "billing_period_id", "message": f"Kỳ thu {period.name} đã ở trạng thái CLOSED."}],
        )

    paid_invoice = db.execute(
        select(Invoice.id).where(
            Invoice.billing_period_id == reading.billing_period_id,
            Invoice.household_id == reading.household_id,
            Invoice.paid_amount > Decimal("0"),
        )
    ).first()
    if paid_invoice:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PERIOD_HAS_PAYMENTS",
            message="Hóa đơn kỳ thu của hộ gia đình này đã phát sinh thanh toán, không thể sửa chỉ số.",
            details=[{"field": "id", "message": "Hóa đơn liên quan đã có thanh toán."}],
        )

    old_value = {
        "previous_index": float(reading.previous_index),
        "current_index": float(reading.current_index),
        "consumption": float(reading.consumption),
        "unit_price": int(reading.unit_price),
        "amount": int(reading.amount),
    }

    # 3. Tính toán các giá trị mới
    new_prev = Decimal(str(req.previous_index)) if req.previous_index is not None else reading.previous_index
    new_curr = Decimal(str(req.current_index)) if req.current_index is not None else reading.current_index
    new_unit_price = Decimal(str(req.unit_price)) if req.unit_price is not None else reading.unit_price

    # 4. Kiểm tra hợp lệ: current_index >= previous_index
    if new_curr < new_prev:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Chỉ số cuối kỳ (current_index) phải lớn hơn hoặc bằng chỉ số đầu kỳ (previous_index).",
            details=[
                {"field": "current_index", "message": f"Chỉ số cuối ({new_curr}) nhỏ hơn chỉ số đầu ({new_prev})."}
            ],
        )

    new_consumption = new_curr - new_prev
    new_amount = (new_consumption * new_unit_price).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    # 5. Cập nhật các trường
    # Lưu ý: Cột `consumption` là Computed trong model, DB tự cập nhật nên KHÔNG gán `reading.consumption = ...`!
    if req.previous_index is not None:
        reading.previous_index = new_prev
    if req.current_index is not None:
        reading.current_index = new_curr
    if req.unit_price is not None:
        reading.unit_price = new_unit_price
    reading.amount = new_amount

    db.commit()
    db.refresh(reading)

    # 6. Ghi nhận AuditLog
    new_value = {
        "previous_index": float(reading.previous_index),
        "current_index": float(reading.current_index),
        "consumption": float(reading.consumption),
        "unit_price": int(reading.unit_price),
        "amount": int(reading.amount),
    }
    audit = AuditLog(
        user_id=current_user.id,
        action="UPDATE_UTILITY_READING",
        entity_type="UTILITY_READING",
        entity_id=str(reading.id),
        old_value=old_value,
        new_value=new_value,
        ip_address=sanitize_ip_address(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(audit)
    db.commit()

    return reading
