"""Router quản lý thu hộ tiện ích (US-38, US-39): chỉ số, gói cước, hóa đơn & biên lai thu hộ."""

import calendar
from datetime import date, datetime, timezone
from decimal import Decimal
import math
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.billing import UtilityReading
from app.models.fee import FeeRate, FeeType, ProviderSettlement, ServiceProvider
from app.models.payment import generate_next_document_no
from app.models.property import ApartmentOccupancy, Household
from app.models.user import AuditLog, User
from app.models.utility import (
    UtilityBill,
    UtilityPayment,
    UtilityPaymentAllocation,
    UtilitySubscription,
)
from app.schemas.common import PaymentMethod, PaymentStatus
from app.schemas.payment import PaymentCancel
from app.schemas.utility import (
    UtilityBill as UtilityBillSchema,
    UtilityBillGenerate,
    UtilityBillGenerateResult,
    UtilityBillPage,
    UtilityBillStatus,
    UtilityPayment as UtilityPaymentSchema,
    UtilityPaymentCreate,
    UtilityPaymentPage,
    UtilityReading as UtilityReadingSchema,
    UtilityReadingCreate,
    UtilityReadingPage,
    UtilityReadingUpdate,
    UtilitySubscription as UtilitySubscriptionSchema,
    UtilitySubscriptionCreate,
    UtilitySubscriptionPage,
    UtilitySubscriptionStatus,
)
from app.services.receipt_pdf import render_utility_payment_receipt_pdf
from app.services.utility_service import (
    compute_tiered_utility_charge,
    compute_utility_collections,
    resolve_utility_reading_charge,
)

router = APIRouter(tags=["Service providers"])

_IDEMPOTENCY_MIN_LEN = 8
_IDEMPOTENCY_MAX_LEN = 100


def _is_postgresql(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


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


def _reading_options():
    return (
        joinedload(UtilityReading.household)
        .selectinload(Household.occupancies)
        .joinedload(ApartmentOccupancy.apartment),
        joinedload(UtilityReading.fee_type),
        joinedload(UtilityReading.provider),
    )


def _bill_options():
    return (
        joinedload(UtilityBill.household)
        .selectinload(Household.occupancies)
        .joinedload(ApartmentOccupancy.apartment),
        joinedload(UtilityBill.provider),
        joinedload(UtilityBill.fee_type),
    )


def _utility_payment_options():
    return (
        joinedload(UtilityPayment.household)
        .selectinload(Household.occupancies)
        .joinedload(ApartmentOccupancy.apartment),
        joinedload(UtilityPayment.provider),
        joinedload(UtilityPayment.collector),
        selectinload(UtilityPayment.allocations)
        .joinedload(UtilityPaymentAllocation.utility_bill)
        .joinedload(UtilityBill.fee_type),
    )


# =====================================================================
# 1. CHỈ SỐ ĐIỆN / NƯỚC (UTILITY READINGS - US-38)
# =====================================================================
@router.get(
    "/utility-readings",
    response_model=UtilityReadingPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách chỉ số điện/nước (tách biệt kỳ thu bắt buộc)",
    description="Tra cứu chỉ số điện/nước theo tháng thu hộ (YYYY-MM-01), nhà cung cấp, khoản thu và hộ (US-38). Quyền: BQT, ACCOUNTANT.",
    operation_id="listUtilityReadings",
)
def list_utility_readings(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    billing_month: Optional[date] = Query(default=None, description="Tháng ghi chỉ số (YYYY-MM-01)"),
    provider_id: Optional[int] = Query(default=None, ge=1),
    fee_type_id: Optional[int] = Query(default=None, ge=1),
    household_id: Optional[int] = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> UtilityReadingPage:
    stmt = select(UtilityReading)
    if billing_month is not None:
        stmt = stmt.where(UtilityReading.billing_month == billing_month)
    if provider_id is not None:
        stmt = stmt.where(UtilityReading.provider_id == provider_id)
    if fee_type_id is not None:
        stmt = stmt.where(UtilityReading.fee_type_id == fee_type_id)
    if household_id is not None:
        stmt = stmt.where(UtilityReading.household_id == household_id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    rows = db.scalars(
        stmt.options(*_reading_options())
        .order_by(UtilityReading.billing_month.desc(), UtilityReading.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return UtilityReadingPage(
        items=[UtilityReadingSchema.model_validate(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.post(
    "/utility-readings",
    response_model=UtilityReadingSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Nhập chỉ số điện/nước",
    description=(
        "current_index phải >= previous_index (AC-38.2). Tự tính sản lượng và áp dụng biểu giá "
        "đồng giá hoặc bậc thang hiệu lực (AC-38.1, AC-38.3, D-15), tách biệt ngoài kỳ thu bắt buộc. "
        "Quyền: ACCOUNTANT."
    ),
    operation_id="createUtilityReading",
)
def create_utility_reading(
    req: UtilityReadingCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityReadingSchema:
    household = db.get(Household, req.household_id)
    if not household:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy hộ gia đình.")

    fee_type = db.get(FeeType, req.fee_type_id)
    if not fee_type:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy khoản thu.")

    if fee_type.calc_method != "METERED" or not fee_type.is_pass_through or not fee_type.is_mandatory:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="INVALID_FEE_TYPE_METHOD",
            message=f"Khoản thu '{fee_type.code}' phải có phương pháp METERED, is_mandatory=true và is_pass_through=true.",
        )

    dup = db.scalar(
        select(UtilityReading.id).where(
            UtilityReading.household_id == req.household_id,
            UtilityReading.fee_type_id == req.fee_type_id,
            UtilityReading.billing_month == req.billing_month,
        )
    )
    if dup is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_READING",
            message=f"Đã tồn tại chỉ số '{fee_type.name}' cho hộ {household.household_code} trong tháng {req.billing_month.strftime('%m/%Y')}.",
        )

    prev_dec = Decimal(str(req.previous_index))
    curr_dec = Decimal(str(req.current_index))
    consumption = curr_dec - prev_dec

    unit_price_dec, tier_breakdown, amount_dec = resolve_utility_reading_charge(
        db,
        fee_type_id=fee_type.id,
        billing_month=req.billing_month,
        consumption=consumption,
        override_unit_price=req.unit_price,
    )

    reading = UtilityReading(
        household_id=req.household_id,
        fee_type_id=req.fee_type_id,
        provider_id=fee_type.provider_id,
        billing_month=req.billing_month,
        previous_index=prev_dec,
        current_index=curr_dec,
        unit_price=unit_price_dec,
        tier_breakdown=tier_breakdown,
        amount=amount_dec,
        recorded_by=current_user.id,
    )
    db.add(reading)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_READING",
            message="Bản ghi chỉ số tiêu thụ cho hộ/khoản thu/tháng này đã tồn tại.",
        ) from exc

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_UTILITY_READING",
        entity_type="UTILITY_READING",
        entity_id=reading.id,
        old_value=None,
        new_value={
            "household_id": reading.household_id,
            "fee_type_id": reading.fee_type_id,
            "billing_month": reading.billing_month.isoformat(),
            "previous_index": float(prev_dec),
            "current_index": float(curr_dec),
            "unit_price": int(unit_price_dec) if unit_price_dec is not None else None,
            "tier_breakdown": tier_breakdown,
            "amount": int(amount_dec),
        },
        reason=f"Nhập chỉ số {fee_type.code} tháng {req.billing_month.strftime('%m/%Y')} cho hộ {household.household_code}.",
    )
    db.commit()

    loaded = db.scalar(select(UtilityReading).options(*_reading_options()).where(UtilityReading.id == reading.id))
    return UtilityReadingSchema.model_validate(loaded)


@router.patch(
    "/utility-readings/{id:int}",
    response_model=UtilityReadingSchema,
    status_code=status.HTTP_200_OK,
    summary="Sửa chỉ số điện/nước",
    description="Cập nhật chỉ số điện/nước khi hóa đơn thu hộ liên quan chưa thanh toán (409 UTILITY_BILL_ALREADY_PAID nếu đã thu). Quyền: ACCOUNTANT.",
    operation_id="updateUtilityReading",
)
def update_utility_reading(
    id: int,
    req: UtilityReadingUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityReadingSchema:
    reading = db.scalar(select(UtilityReading).where(UtilityReading.id == id).with_for_update(of=UtilityReading))
    if not reading:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy chỉ số điện/nước.")

    linked_bill = db.scalar(select(UtilityBill).where(UtilityBill.reading_id == reading.id))
    if linked_bill and (linked_bill.status != "UNPAID" or Decimal(str(linked_bill.paid_amount)) > Decimal("0")):
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="UTILITY_BILL_ALREADY_PAID",
            message=f"Hóa đơn thu hộ #{linked_bill.id} gắn với chỉ số này đã phát sinh thanh toán, không thể chỉnh sửa.",
        )

    old_val = {
        "previous_index": float(reading.previous_index),
        "current_index": float(reading.current_index),
        "unit_price": int(reading.unit_price) if reading.unit_price is not None else None,
        "tier_breakdown": reading.tier_breakdown,
        "amount": int(round(reading.amount)),
    }

    new_prev = Decimal(str(req.previous_index)) if req.previous_index is not None else reading.previous_index
    new_curr = Decimal(str(req.current_index)) if req.current_index is not None else reading.current_index
    if new_curr < new_prev:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Chỉ số cuối kỳ (current_index) phải lớn hơn hoặc bằng chỉ số đầu kỳ (previous_index).",
            details=[{"field": "current_index", "message": "Chỉ số cuối kỳ nhỏ hơn chỉ số đầu kỳ."}],
        )

    new_consumption = new_curr - new_prev
    if req.unit_price is not None:
        new_price_dec: Optional[Decimal] = Decimal(str(req.unit_price))
        new_breakdown: Optional[List[Dict[str, Any]]] = None
        new_amount_dec = (new_consumption * new_price_dec).quantize(Decimal("1"))
    elif reading.tier_breakdown is not None:
        new_price_dec, new_breakdown, new_amount_dec = resolve_utility_reading_charge(
            db,
            fee_type_id=reading.fee_type_id,
            billing_month=reading.billing_month,
            consumption=new_consumption,
            override_unit_price=None,
        )
    else:
        new_price_dec = reading.unit_price
        new_breakdown = None
        new_amount_dec = (new_consumption * Decimal(str(new_price_dec or 0))).quantize(Decimal("1"))

    reading.previous_index = new_prev
    reading.current_index = new_curr
    reading.unit_price = new_price_dec
    reading.tier_breakdown = new_breakdown
    reading.amount = new_amount_dec

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="UPDATE_UTILITY_READING",
        entity_type="UTILITY_READING",
        entity_id=reading.id,
        old_value=old_val,
        new_value={
            "previous_index": float(new_prev),
            "current_index": float(new_curr),
            "unit_price": int(new_price_dec) if new_price_dec is not None else None,
            "tier_breakdown": new_breakdown,
            "amount": int(new_amount_dec),
        },
        reason=f"Cập nhật chỉ số điện/nước ID {reading.id}.",
    )
    db.commit()

    loaded = db.scalar(select(UtilityReading).options(*_reading_options()).where(UtilityReading.id == reading.id))
    return UtilityReadingSchema.model_validate(loaded)


# =====================================================================
# 2. GÓI CƯỚC INTERNET / DỊCH VỤ CỐ ĐỊNH (UTILITY SUBSCRIPTIONS - AC-38.4)
# =====================================================================
@router.get(
    "/utility-subscriptions",
    response_model=UtilitySubscriptionPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách đăng ký dịch vụ tiện ích / gói cước cố định theo hộ",
    operation_id="listUtilitySubscriptions",
)
def list_utility_subscriptions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    household_id: Optional[int] = Query(default=None, ge=1),
    provider_id: Optional[int] = Query(default=None, ge=1),
    status_param: Optional[UtilitySubscriptionStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> UtilitySubscriptionPage:
    stmt = select(UtilitySubscription)
    if household_id is not None:
        stmt = stmt.where(UtilitySubscription.household_id == household_id)
    if provider_id is not None:
        stmt = stmt.where(UtilitySubscription.provider_id == provider_id)
    if status_param is not None:
        stmt = stmt.where(UtilitySubscription.status == status_param.value)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    rows = db.scalars(
        stmt.options(
            joinedload(UtilitySubscription.household),
            joinedload(UtilitySubscription.provider),
            joinedload(UtilitySubscription.fee_type),
        )
        .order_by(UtilitySubscription.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return UtilitySubscriptionPage(
        items=[UtilitySubscriptionSchema.model_validate(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.post(
    "/utility-subscriptions",
    response_model=UtilitySubscriptionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký gói cước Internet cố định hoặc dịch vụ thu hộ cho hộ",
    operation_id="createUtilitySubscription",
)
def create_utility_subscription(
    req: UtilitySubscriptionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilitySubscriptionSchema:
    household = db.get(Household, req.household_id)
    if not household:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy hộ gia đình.")
    if household.status != "ACTIVE":
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="HOUSEHOLD_INACTIVE",
            message=f"Hộ gia đình '{household.household_code}' đã ngừng hoạt động (INACTIVE).",
        )

    provider = db.get(ServiceProvider, req.provider_id)
    if not provider or not provider.is_active:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy nhà cung cấp đang hoạt động.")

    fee_type = db.get(FeeType, req.fee_type_id)
    if not fee_type:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy khoản thu.")
    if not fee_type.is_pass_through or not fee_type.is_mandatory:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Chỉ khoản thu hộ bắt buộc (is_pass_through=true, is_mandatory=true) mới được đăng ký gói thu hộ.",
            details=[{"field": "fee_type_id", "message": "Khoản thu không hợp lệ cho luồng thu hộ."}],
        )

    dup_active = db.scalar(
        select(UtilitySubscription.id).where(
            UtilitySubscription.household_id == req.household_id,
            UtilitySubscription.provider_id == req.provider_id,
            UtilitySubscription.fee_type_id == req.fee_type_id,
            or_(
                UtilitySubscription.status == UtilitySubscriptionStatus.ACTIVE.value,
                UtilitySubscription.effective_from == req.effective_from,
            ),
        )
    )
    if dup_active is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="SUBSCRIPTION_ALREADY_EXISTS",
            message="Hộ gia đình đã đăng ký gói dịch vụ đang hoạt động hoặc trùng ngày hiệu lực với nhà cung cấp này.",
        )

    monthly_fee = req.monthly_fee
    if monthly_fee is None:
        rate = db.scalar(
            select(FeeRate)
            .where(
                FeeRate.fee_type_id == fee_type.id,
                FeeRate.effective_from <= req.effective_from,
                or_(FeeRate.effective_to.is_(None), FeeRate.effective_to >= req.effective_from),
            )
            .order_by(FeeRate.effective_from.desc(), FeeRate.id.desc())
            .limit(1)
        )
        if rate is None or rate.unit_price is None:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Thiếu `monthly_fee` và khoản thu chưa cấu hình đơn giá mặc định hiệu lực.",
                details=[{"field": "monthly_fee", "message": "Vui lòng nhập mức cước tháng hoặc cấu hình đơn giá cho khoản thu."}],
            )
        monthly_fee = int(round(rate.unit_price))

    sub = UtilitySubscription(
        household_id=req.household_id,
        provider_id=req.provider_id,
        fee_type_id=req.fee_type_id,
        package_name=req.package_name or fee_type.name,
        monthly_fee=Decimal(monthly_fee),
        effective_from=req.effective_from,
        status=UtilitySubscriptionStatus.ACTIVE.value,
        created_by=current_user.id,
    )
    db.add(sub)
    db.flush()

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_UTILITY_SUBSCRIPTION",
        entity_type="UTILITY_SUBSCRIPTION",
        entity_id=sub.id,
        old_value=None,
        new_value={
            "household_id": sub.household_id,
            "provider_id": sub.provider_id,
            "fee_type_id": sub.fee_type_id,
            "package_name": sub.package_name,
            "monthly_fee": monthly_fee,
            "effective_from": sub.effective_from.isoformat(),
        },
        reason=f"Đăng ký gói '{sub.package_name}' cho hộ {household.household_code}.",
    )
    db.commit()

    loaded = db.scalar(
        select(UtilitySubscription)
        .options(
            joinedload(UtilitySubscription.household),
            joinedload(UtilitySubscription.provider),
            joinedload(UtilitySubscription.fee_type),
        )
        .where(UtilitySubscription.id == sub.id)
    )
    return UtilitySubscriptionSchema.model_validate(loaded)


@router.post(
    "/utility-subscriptions/{id:int}/deactivate",
    response_model=UtilitySubscriptionSchema,
    status_code=status.HTTP_200_OK,
    summary="Ngừng đăng ký gói cước tiện ích",
    operation_id="deactivateUtilitySubscription",
)
def deactivate_utility_subscription(
    id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilitySubscriptionSchema:
    sub = db.scalar(select(UtilitySubscription).where(UtilitySubscription.id == id).with_for_update(of=UtilitySubscription))
    if not sub:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy gói cước đăng ký.")
    if sub.status == UtilitySubscriptionStatus.INACTIVE.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_INACTIVE",
            message=f"Gói cước ID {id} đã ở trạng thái INACTIVE trước đó.",
        )

    sub.status = UtilitySubscriptionStatus.INACTIVE.value
    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="DEACTIVATE_UTILITY_SUBSCRIPTION",
        entity_type="UTILITY_SUBSCRIPTION",
        entity_id=sub.id,
        old_value={"status": "ACTIVE"},
        new_value={"status": "INACTIVE"},
        reason=f"Ngừng gói cước tiện ích ID {sub.id}.",
    )
    db.commit()

    loaded = db.scalar(
        select(UtilitySubscription)
        .options(
            joinedload(UtilitySubscription.household),
            joinedload(UtilitySubscription.provider),
            joinedload(UtilitySubscription.fee_type),
        )
        .where(UtilitySubscription.id == sub.id)
    )
    return UtilitySubscriptionSchema.model_validate(loaded)


# =====================================================================
# 3. HÓA ĐƠN THU HỘ TIỆN ÍCH (UTILITY BILLS - US-38, US-39)
# =====================================================================
@router.get(
    "/utility-bills",
    response_model=UtilityBillPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách khoản phải thu hộ tiện ích (điện, nước, internet)",
    operation_id="listUtilityBills",
)
def list_utility_bills(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    billing_month: Optional[date] = Query(default=None),
    provider_id: Optional[int] = Query(default=None, ge=1),
    household_id: Optional[int] = Query(default=None, ge=1),
    status_param: Optional[UtilityBillStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT", "TREASURER")),
) -> UtilityBillPage:
    stmt = select(UtilityBill)
    if billing_month is not None:
        stmt = stmt.where(UtilityBill.billing_month == billing_month)
    if provider_id is not None:
        stmt = stmt.where(UtilityBill.provider_id == provider_id)
    if household_id is not None:
        stmt = stmt.where(UtilityBill.household_id == household_id)
    if status_param is not None:
        stmt = stmt.where(UtilityBill.status == status_param.value)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    rows = db.scalars(
        stmt.options(*_bill_options())
        .order_by(UtilityBill.billing_month.desc(), UtilityBill.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return UtilityBillPage(
        items=[UtilityBillSchema.model_validate(b) for b in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.post(
    "/utility-bills/generate",
    response_model=UtilityBillGenerateResult,
    status_code=status.HTTP_200_OK,
    summary="Tổng hợp khoản phải thu hộ tiện ích theo tháng (điện, nước, internet)",
    operation_id="generateUtilityBills",
)
def generate_utility_bills(
    req: UtilityBillGenerate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityBillGenerateResult:
    if req.provider_id is not None:
        prov = db.get(ServiceProvider, req.provider_id)
        if not prov:
            raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy nhà cung cấp.")

    last_day = calendar.monthrange(req.billing_month.year, req.billing_month.month)[1]
    month_end = date(req.billing_month.year, req.billing_month.month, last_day)

    readings_stmt = (
        select(UtilityReading)
        .options(joinedload(UtilityReading.fee_type), joinedload(UtilityReading.provider))
        .where(UtilityReading.billing_month == req.billing_month)
        .order_by(UtilityReading.id.asc())
    )
    readings = db.scalars(readings_stmt).all()

    subs_stmt = (
        select(UtilitySubscription)
        .join(Household, Household.id == UtilitySubscription.household_id)
        .options(joinedload(UtilitySubscription.provider), joinedload(UtilitySubscription.fee_type))
        .where(
            UtilitySubscription.status == UtilitySubscriptionStatus.ACTIVE.value,
            UtilitySubscription.effective_from <= month_end,
            Household.status == "ACTIVE",
        )
        .order_by(UtilitySubscription.id.asc())
    )
    if req.provider_id is not None:
        subs_stmt = subs_stmt.where(UtilitySubscription.provider_id == req.provider_id)
    subscriptions = db.scalars(subs_stmt).all()

    providers_map = {p.id: p for p in db.scalars(select(ServiceProvider)).all()}
    pending_bills: List[UtilityBill] = []
    seen_keys: set[Tuple[int, int, int, date]] = set()
    total_amount = Decimal("0")

    def _register_bill(bill: UtilityBill) -> None:
        nonlocal total_amount
        key = (bill.household_id, bill.provider_id, bill.fee_type_id, bill.billing_month)
        existing = db.scalar(
            select(UtilityBill.id).where(
                UtilityBill.household_id == bill.household_id,
                UtilityBill.provider_id == bill.provider_id,
                UtilityBill.fee_type_id == bill.fee_type_id,
                UtilityBill.billing_month == bill.billing_month,
            )
        )
        if existing is not None or key in seen_keys:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_UTILITY_BILL",
                message=f"Hóa đơn thu hộ cho tháng {req.billing_month.strftime('%m/%Y')} đã được tổng hợp trước đó.",
            )
        seen_keys.add(key)
        pending_bills.append(bill)
        total_amount += Decimal(str(bill.amount))

    for r in readings:
        prov_id = r.provider_id or (r.fee_type.provider_id if r.fee_type else None)
        if req.provider_id is not None and prov_id != req.provider_id:
            continue
        if not prov_id or prov_id not in providers_map:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="TARIFF_NOT_CONFIGURED",
                message=f"Chỉ số ID {r.id} (khoản thu ID {r.fee_type_id}) chưa liên kết nhà cung cấp thu hộ.",
            )
        prov = providers_map[prov_id]
        amt_dec = Decimal(str(r.amount))
        _register_bill(
            UtilityBill(
                household_id=r.household_id,
                provider_id=prov_id,
                fee_type_id=r.fee_type_id,
                service_type=prov.service_type,
                billing_month=req.billing_month,
                reading_id=r.id,
                subscription_id=None,
                package_name=None,
                consumption=r.consumption,
                tier_breakdown=r.tier_breakdown if r.tier_breakdown else None,
                amount=amt_dec,
                paid_amount=Decimal("0"),
                status="PAID" if amt_dec == Decimal("0") else "UNPAID",
                due_date=req.due_date,
            )
        )

    for sub in subscriptions:
        prov = sub.provider or providers_map.get(sub.provider_id)
        if not prov:
            continue
        amt_dec = Decimal(str(sub.monthly_fee))
        _register_bill(
            UtilityBill(
                household_id=sub.household_id,
                provider_id=sub.provider_id,
                fee_type_id=sub.fee_type_id,
                service_type=prov.service_type,
                billing_month=req.billing_month,
                reading_id=None,
                subscription_id=sub.id,
                package_name=sub.package_name,
                consumption=None,
                tier_breakdown=None,
                amount=amt_dec,
                paid_amount=Decimal("0"),
                status="PAID" if amt_dec == Decimal("0") else "UNPAID",
                due_date=req.due_date,
            )
        )

    for bill in pending_bills:
        db.add(bill)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="GENERATE_UTILITY_BILLS",
        entity_type="UTILITY_BILL",
        entity_id=req.provider_id or 0,
        old_value=None,
        new_value={
            "billing_month": req.billing_month.isoformat(),
            "provider_id": req.provider_id,
            "bills_created": len(pending_bills),
            "total_amount": int(round(total_amount)),
        },
        reason=f"Tổng hợp {len(pending_bills)} hóa đơn thu hộ tháng {req.billing_month.strftime('%m/%Y')}.",
    )
    db.commit()

    return UtilityBillGenerateResult(
        bills_created=len(pending_bills),
        total_amount=int(round(total_amount)),
    )


@router.get(
    "/utility-bills/{id:int}",
    response_model=UtilityBillSchema,
    status_code=status.HTTP_200_OK,
    summary="Chi tiết khoản thu hộ tiện ích",
    operation_id="getUtilityBill",
)
def get_utility_bill(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT", "TREASURER")),
) -> UtilityBillSchema:
    bill = db.scalar(select(UtilityBill).options(*_bill_options()).where(UtilityBill.id == id))
    if not bill:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy hóa đơn thu hộ tiện ích.")
    return UtilityBillSchema.model_validate(bill)


# =====================================================================
# 4. THU HỘ TIỆN ÍCH & BIÊN LAI TH... (UTILITY PAYMENTS - US-39)
# =====================================================================
def _resolve_existing_idempotent_utility_payment(
    db: Session,
    idempotency_key: str,
    payload: UtilityPaymentCreate,
    response: Response,
) -> Optional[UtilityPaymentSchema]:
    existing = db.scalar(
        select(UtilityPayment)
        .options(*_utility_payment_options())
        .where(UtilityPayment.idempotency_key == idempotency_key)
    )
    if existing is None:
        return None

    req_allocs = sorted((a.utility_bill_id, a.amount) for a in payload.allocations)
    old_allocs = sorted((a.utility_bill_id, int(round(a.amount))) for a in existing.allocations)
    matches = (
        existing.household_id == payload.household_id
        and existing.provider_id == payload.provider_id
        and int(round(existing.amount)) == payload.amount
        and existing.method == payload.method.value
        and (existing.reference_no or None) == (payload.reference_no or None)
        and (existing.note or None) == (payload.note or None)
        and req_allocs == old_allocs
    )
    if matches:
        response.status_code = status.HTTP_200_OK
        return UtilityPaymentSchema.model_validate(existing)

    raise AppAPIException(
        status_code=status.HTTP_409_CONFLICT,
        code="IDEMPOTENCY_KEY_REUSED",
        message="Idempotency-Key đã được sử dụng cho giao dịch thu hộ tiện ích khác.",
        details=[{"field": "Idempotency-Key", "message": "Trùng Idempotency-Key nhưng khác nội dung."}],
    )


@router.get(
    "/utility-payments",
    response_model=UtilityPaymentPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách giao dịch thu hộ tiện ích",
    operation_id="listUtilityPayments",
)
def list_utility_payments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    household_id: Optional[int] = Query(default=None, ge=1),
    provider_id: Optional[int] = Query(default=None, ge=1),
    billing_month: Optional[date] = Query(default=None),
    status_param: Optional[PaymentStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ACCOUNTANT", "TREASURER")),
) -> UtilityPaymentPage:
    stmt = select(UtilityPayment)
    if household_id is not None:
        stmt = stmt.where(UtilityPayment.household_id == household_id)
    if provider_id is not None:
        stmt = stmt.where(UtilityPayment.provider_id == provider_id)
    if billing_month is not None:
        stmt = stmt.where(UtilityPayment.billing_month == billing_month)
    if status_param is not None:
        stmt = stmt.where(UtilityPayment.status == status_param.value)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    rows = db.scalars(
        stmt.options(*_utility_payment_options())
        .order_by(UtilityPayment.paid_at.desc(), UtilityPayment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return UtilityPaymentPage(
        items=[UtilityPaymentSchema.model_validate(p) for p in rows],
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


@router.post(
    "/utility-payments",
    response_model=UtilityPaymentSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận thu hộ tiện ích (tách biệt công nợ phí quản lý)",
    operation_id="createUtilityPayment",
)
def create_utility_payment(
    payload: UtilityPaymentCreate,
    request: Request,
    response: Response,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> UtilityPaymentSchema:
    if idempotency_key is None or not idempotency_key.strip():
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Header Idempotency-Key là bắt buộc khi ghi nhận thu hộ tiện ích.",
            details=[{"field": "Idempotency-Key", "message": "Vui lòng truyền header Idempotency-Key (8-100 ký tự)."}],
        )
    cleaned_key = idempotency_key.strip()
    if len(cleaned_key) < _IDEMPOTENCY_MIN_LEN or len(cleaned_key) > _IDEMPOTENCY_MAX_LEN:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message=f"Header Idempotency-Key phải có độ dài từ {_IDEMPOTENCY_MIN_LEN} đến {_IDEMPOTENCY_MAX_LEN} ký tự.",
        )

    if current_user.role.code == "ACCOUNTANT" and payload.method != PaymentMethod.BANK_TRANSFER:
        raise AppAPIException(
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            message="Kế toán chỉ được ghi nhận thu hộ chuyển khoản ngân hàng (BANK_TRANSFER).",
        )

    if (payload.method == PaymentMethod.BANK_TRANSFER or current_user.role.code == "ACCOUNTANT") and not payload.note:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Bắt buộc nhập ghi chú (note) khi thu hộ chuyển khoản hoặc do Kế toán ghi nhận (D-03).",
            details=[{"field": "note", "message": "Thiếu ghi chú giao dịch."}],
        )

    replayed = _resolve_existing_idempotent_utility_payment(db, cleaned_key, payload, response)
    if replayed is not None:
        return replayed

    household = db.get(Household, payload.household_id)
    if not household:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy hộ gia đình.")
    provider = db.get(ServiceProvider, payload.provider_id)
    if not provider:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy nhà cung cấp.")

    total_alloc = sum(a.amount for a in payload.allocations)
    if total_alloc > payload.amount:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALLOCATION_EXCEEDS_AMOUNT",
            message="Tổng số tiền phân bổ hóa đơn thu hộ vượt quá số tiền thu.",
        )
    if total_alloc != payload.amount:
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Tổng số tiền phân bổ các hóa đơn thu hộ phải bằng đúng số tiền thu (không chuyển số dư có phí quản lý, AC-39.1).",
            details=[{"field": "allocations", "message": "Tổng phân bổ phải bằng `amount`."}],
        )

    bill_ids = [a.utility_bill_id for a in payload.allocations]
    locked_bills = db.scalars(
        select(UtilityBill).where(UtilityBill.id.in_(bill_ids)).with_for_update(of=UtilityBill)
    ).all()
    bills_by_id = {b.id: b for b in locked_bills}

    missing = [bid for bid in bill_ids if bid not in bills_by_id]
    if missing:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy hóa đơn thu hộ ID: {missing}.",
        )

    replayed = _resolve_existing_idempotent_utility_payment(db, cleaned_key, payload, response)
    if replayed is not None:
        return replayed

    alloc_months = set()
    for alloc in payload.allocations:
        bill = bills_by_id[alloc.utility_bill_id]
        if bill.household_id != payload.household_id or bill.provider_id != payload.provider_id:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message=f"Hóa đơn thu hộ #{bill.id} không thuộc hộ #{payload.household_id} và nhà cung cấp #{payload.provider_id}.",
            )
        remaining = max(Decimal("0"), Decimal(str(bill.amount)) - Decimal(str(bill.paid_amount)))
        if bill.status == "PAID" or remaining == Decimal("0"):
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="UTILITY_BILL_ALREADY_PAID",
                message=f"Hóa đơn thu hộ #{bill.id} đã được thanh toán đủ trước đó.",
            )
        if Decimal(alloc.amount) > remaining:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="ALLOCATION_EXCEEDS_DEBT",
                message=f"Số tiền phân bổ cho hóa đơn thu hộ #{bill.id} vượt quá số còn phải nộp ({int(round(remaining)):,} đ).",
            )
        alloc_months.add(bill.billing_month)

    now = datetime.now(timezone.utc)
    receipt_no = generate_next_document_no(db, counter_code="UTILITY_RECEIPT", prefix="TH")
    common_month = next(iter(alloc_months)) if len(alloc_months) == 1 else None

    util_payment = UtilityPayment(
        receipt_no=receipt_no,
        household_id=payload.household_id,
        provider_id=payload.provider_id,
        billing_month=common_month,
        paid_at=payload.paid_at or now,
        amount=Decimal(payload.amount),
        method=payload.method.value,
        reference_no=payload.reference_no,
        collected_by=current_user.id,
        status=PaymentStatus.VALID.value,
        print_count=0,
        idempotency_key=cleaned_key,
        note=payload.note,
        created_at=now,
    )
    db.add(util_payment)

    try:
        db.flush()
        on_pg = _is_postgresql(db)
        for alloc in payload.allocations:
            db.add(
                UtilityPaymentAllocation(
                    utility_payment_id=util_payment.id,
                    utility_bill_id=alloc.utility_bill_id,
                    amount=Decimal(alloc.amount),
                )
            )
            bill = bills_by_id[alloc.utility_bill_id]
            if not on_pg:
                new_paid = Decimal(str(bill.paid_amount)) + Decimal(alloc.amount)
                bill.paid_amount = new_paid
                bill.status = "PAID" if new_paid >= Decimal(str(bill.amount)) else "PARTIAL"
                bill.updated_at = now
            else:
                db.expire(bill)

        # Cập nhật bảng đối soát PENDING nếu đã khởi tạo trước cho tháng thu hộ
        latest_map = None
        for b_month in alloc_months:
            pending_settlement = db.scalar(
                select(ProviderSettlement).where(
                    ProviderSettlement.provider_id == payload.provider_id,
                    ProviderSettlement.billing_month == b_month,
                    ProviderSettlement.status == "PENDING",
                )
            )
            if pending_settlement is not None:
                if latest_map is None:
                    db.flush()
                    latest_map = compute_utility_collections(db, provider_id=payload.provider_id)
                pending_settlement.total_collected = latest_map.get((payload.provider_id, b_month), Decimal("0")).quantize(Decimal("0.01"))

        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="CREATE_UTILITY_PAYMENT",
            entity_type="UTILITY_PAYMENT",
            entity_id=util_payment.id,
            old_value=None,
            new_value={
                "receipt_no": receipt_no,
                "household_id": payload.household_id,
                "provider_id": payload.provider_id,
                "amount": payload.amount,
                "method": payload.method.value,
                "allocations": [a.model_dump() for a in payload.allocations],
            },
            reason=payload.note or f"Thu hộ tiện ích ({receipt_no}) cho hộ #{payload.household_id}.",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        replayed = _resolve_existing_idempotent_utility_payment(db, cleaned_key, payload, response)
        if replayed is not None:
            return replayed
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            message="Xung đột dữ liệu khi ghi nhận thu hộ tiện ích.",
        ) from exc

    loaded = db.scalar(
        select(UtilityPayment).options(*_utility_payment_options()).where(UtilityPayment.id == util_payment.id)
    )
    return UtilityPaymentSchema.model_validate(loaded)


@router.post(
    "/utility-payments/{id:int}/cancel",
    response_model=UtilityPaymentSchema,
    status_code=status.HTTP_200_OK,
    summary="Hủy giao dịch thu hộ thu nhầm",
    operation_id="cancelUtilityPayment",
)
def cancel_utility_payment(
    id: int,
    payload: PaymentCancel,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> UtilityPaymentSchema:
    cancel_req = payload
    util_payment = db.scalar(
        select(UtilityPayment)
        .options(selectinload(UtilityPayment.allocations))
        .where(UtilityPayment.id == id)
        .with_for_update(of=UtilityPayment)
    )
    if not util_payment:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy biên lai thu hộ.")

    if util_payment.status == PaymentStatus.CANCELLED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_CANCELLED",
            message=f"Biên lai thu hộ {util_payment.receipt_no} đã được hủy trước đó.",
        )

    allocs = list(util_payment.allocations or [])
    bill_ids = [a.utility_bill_id for a in allocs]
    locked_bills = (
        db.scalars(select(UtilityBill).where(UtilityBill.id.in_(bill_ids)).with_for_update(of=UtilityBill)).all()
        if bill_ids
        else []
    )
    bills_by_id = {b.id: b for b in locked_bills}
    affected_months = {b.billing_month for b in locked_bills}

    if affected_months:
        reconciled = db.scalar(
            select(ProviderSettlement.id).where(
                ProviderSettlement.provider_id == util_payment.provider_id,
                ProviderSettlement.billing_month.in_(list(affected_months)),
                ProviderSettlement.status == "RECONCILED",
            )
        )
        if reconciled is not None:
            raise AppAPIException(
                status_code=status.HTTP_409_CONFLICT,
                code="ALREADY_RECONCILED",
                message="Không thể hủy biên lai thu hộ vì bảng đối soát nhà cung cấp của tháng tương ứng đã chốt (RECONCILED).",
            )

    now = datetime.now(timezone.utc)
    old_status = util_payment.status
    util_payment.status = PaymentStatus.CANCELLED.value
    util_payment.cancel_reason = cancel_req.cancel_reason
    util_payment.cancelled_by = current_user.id
    util_payment.cancelled_at = now

    on_pg = _is_postgresql(db)
    for alloc in allocs:
        bill = bills_by_id.get(alloc.utility_bill_id)
        if bill is None:
            continue
        if not on_pg:
            rem_paid = max(Decimal("0"), Decimal(str(bill.paid_amount)) - Decimal(str(alloc.amount)))
            bill.paid_amount = rem_paid
            bill.status = "UNPAID" if rem_paid == Decimal("0") else "PARTIAL"
            bill.updated_at = now
        else:
            db.expire(bill)

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CANCEL_UTILITY_PAYMENT",
        entity_type="UTILITY_PAYMENT",
        entity_id=util_payment.id,
        old_value={"status": old_status, "receipt_no": util_payment.receipt_no},
        new_value={
            "status": util_payment.status,
            "cancel_reason": util_payment.cancel_reason,
            "cancelled_by": current_user.id,
            "cancelled_at": now.isoformat(),
        },
        reason=cancel_req.cancel_reason,
    )
    db.commit()

    loaded = db.scalar(
        select(UtilityPayment).options(*_utility_payment_options()).where(UtilityPayment.id == util_payment.id)
    )
    return UtilityPaymentSchema.model_validate(loaded)


@router.get(
    "/utility-payments/{id:int}/receipt",
    status_code=status.HTTP_200_OK,
    summary="Xuất biên lai thu hộ tiện ích (PDF)",
    operation_id="getUtilityPaymentReceipt",
)
def get_utility_payment_receipt(
    id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("TREASURER", "ACCOUNTANT")),
) -> Response:
    locked = db.scalar(select(UtilityPayment).where(UtilityPayment.id == id).with_for_update(of=UtilityPayment))
    if not locked:
        raise AppAPIException(status_code=status.HTTP_404_NOT_FOUND, code="NOT_FOUND", message="Không tìm thấy biên lai thu hộ.")

    if locked.status == PaymentStatus.CANCELLED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="PAYMENT_CANCELLED",
            message=f"Biên lai thu hộ {locked.receipt_no} đã bị hủy, không thể xuất biên lai.",
        )

    next_print = int(locked.print_count or 0) + 1
    locked.print_count = next_print
    db.flush()

    loaded = db.scalar(
        select(UtilityPayment).options(*_utility_payment_options()).where(UtilityPayment.id == locked.id)
    )
    pdf_bytes = render_utility_payment_receipt_pdf(loaded or locked, print_count_override=next_print)
    db.commit()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="bien-lai-thu-ho-{locked.receipt_no}.pdf"',
            "X-Receipt-Print-Count": str(next_print),
        },
    )
