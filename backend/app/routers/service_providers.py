"""Router nhà cung cấp dịch vụ thu hộ và đối soát cuối tháng (US-39, AC-39.2)."""

from datetime import date, datetime, timezone
from decimal import Decimal
import io
from typing import Any, List, Optional

import openpyxl
from fastapi import APIRouter, Depends, Query, Request, Response, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.fee import ProviderSettlement, ServiceProvider
from app.models.user import AuditLog, User
from app.schemas.service_provider import (
    ProviderSettlement as ProviderSettlementSchema,
    ProviderSettlementCreate,
    ProviderSettlementPage,
    ProviderSettlementReconcile,
    ProviderSettlementStatus,
    ServiceProvider as ServiceProviderSchema,
    ServiceProviderCreate,
    ServiceProviderPage,
)
from app.services.receipt_pdf import format_vnd, get_vietnamese_fonts, _make_pdf_styles
from app.services.utility_service import compute_utility_collections

router = APIRouter(tags=["Service providers"])


def _write_audit_log(
    db: Session,
    request: Request,
    user_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    old_value: Optional[dict[str, Any]],
    new_value: Optional[dict[str, Any]],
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


def sync_provider_settlements(
    db: Session,
    provider_id: Optional[int] = None,
    billing_month: Optional[date] = None,
    actor_user_id: Optional[int] = None,
) -> None:
    """
    Đồng bộ các bản ghi provider_settlements đang PENDING theo tổng thu hộ thực tế từ
    utility_payments (`VALID`) nhóm theo `(provider_id, billing_month)` (US-39, AC-39.1).
    """
    collections = compute_utility_collections(
        db=db,
        provider_id=provider_id,
        billing_month=billing_month,
    )

    existing_stmt = select(ProviderSettlement)
    if provider_id is not None:
        existing_stmt = existing_stmt.where(ProviderSettlement.provider_id == provider_id)
    if billing_month is not None:
        existing_stmt = existing_stmt.where(ProviderSettlement.billing_month == billing_month)

    existing_map = {
        (row.provider_id, row.billing_month): row
        for row in db.scalars(existing_stmt).all()
    }
    if not collections and not existing_map:
        return

    dirty = False
    for (p_id, b_month), collected_raw in collections.items():
        collected = collected_raw.quantize(Decimal("0.01"))
        existing = existing_map.get((p_id, b_month))
        if existing is None:
            db.add(
                ProviderSettlement(
                    provider_id=p_id,
                    billing_month=b_month,
                    total_collected=collected,
                    amount_remitted=Decimal("0.00"),
                    status=ProviderSettlementStatus.PENDING.value,
                    created_by=actor_user_id,
                )
            )
            dirty = True
        elif existing.status == ProviderSettlementStatus.PENDING.value:
            current_val = Decimal(str(existing.total_collected or 0)).quantize(Decimal("0.01"))
            if current_val != collected:
                existing.total_collected = collected
                dirty = True

    # Reset PENDING settlements whose VALID collections dropped to 0 (e.g., all payments cancelled)
    for key, existing in existing_map.items():
        if key not in collections and existing.status == ProviderSettlementStatus.PENDING.value:
            current_val = Decimal(str(existing.total_collected or 0)).quantize(Decimal("0.01"))
            if current_val != Decimal("0.00"):
                existing.total_collected = Decimal("0.00")
                dirty = True

    if dirty:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()


def _export_settlements_xlsx(rows: List[ProviderSettlement]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DoiSoatThuHo"
    ws.append([
        "STT",
        "Nhà cung cấp",
        "Tháng đối soát",
        "Tổng đã thu (VNĐ)",
        "Đã chuyển NCC (VNĐ)",
        "Còn phải chuyển (VNĐ)",
        "Ngày chuyển",
        "Trạng thái",
        "Ghi chú",
    ])
    for idx, s in enumerate(rows, start=1):
        ws.append([
            idx,
            s.provider_name or f"NCC #{s.provider_id}",
            s.billing_month.strftime("%m/%Y") if s.billing_month else "",
            int(round(s.total_collected or 0)),
            int(round(s.amount_remitted or 0)),
            s.amount_to_remit,
            s.remitted_date.isoformat() if s.remitted_date else "",
            s.status,
            s.note or "",
        ])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _export_settlements_pdf(rows: List[ProviderSettlement]) -> bytes:
    font_regular, font_bold, font_italic = get_vietnamese_fonts()
    st = _make_pdf_styles(font_regular, font_bold, font_italic)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    story: List[Any] = [
        Paragraph("BÁO CÁO ĐỐI SOÁT THU HỘ NHÀ CUNG CẤP", st["title"]),
        Paragraph(f"Ngày kết xuất: {datetime.now(timezone.utc).strftime('%d/%m/%Y %H:%M UTC')}", st["subtitle"]),
        Spacer(1, 5 * mm),
    ]
    table_data: List[List[Any]] = [[
        Paragraph("STT", st["th_center"]),
        Paragraph("Nhà cung cấp", st["th"]),
        Paragraph("Tháng", st["th_center"]),
        Paragraph("Đã thu", st["th_right"]),
        Paragraph("Đã chuyển", st["th_right"]),
        Paragraph("Còn lại", st["th_right"]),
        Paragraph("Trạng thái", st["th_center"]),
    ]]
    for idx, s in enumerate(rows, start=1):
        table_data.append([
            Paragraph(str(idx), st["td_center"]),
            Paragraph(s.provider_name or f"NCC #{s.provider_id}", st["td"]),
            Paragraph(s.billing_month.strftime("%m/%Y") if s.billing_month else "—", st["td_center"]),
            Paragraph(format_vnd(int(round(s.total_collected or 0))), st["td_right"]),
            Paragraph(format_vnd(int(round(s.amount_remitted or 0))), st["td_right"]),
            Paragraph(format_vnd(s.amount_to_remit), st["td_right"]),
            Paragraph(s.status, st["td_center"]),
        ])
    tbl = Table(table_data, colWidths=[12 * mm, 46 * mm, 22 * mm, 28 * mm, 28 * mm, 26 * mm, 18 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94A3B8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tbl)
    doc.build(story)
    return buffer.getvalue()


@router.get(
    "/service-providers",
    response_model=ServiceProviderPage,
    status_code=status.HTTP_200_OK,
    summary="Danh sách nhà cung cấp (điện, nước, internet)",
    operation_id="listServiceProviders",
)
def list_service_providers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> ServiceProviderPage:
    query = select(ServiceProvider)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    providers = db.scalars(
        query.order_by(ServiceProvider.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ServiceProviderPage(
        items=[ServiceProviderSchema.model_validate(p) for p in providers],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post(
    "/service-providers",
    response_model=ServiceProviderSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Thêm nhà cung cấp",
    operation_id="createServiceProvider",
)
def create_service_provider(
    req: ServiceProviderCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> ServiceProviderSchema:
    normalized_name = req.name.strip()
    existing = db.scalar(
        select(ServiceProvider).where(func.lower(func.trim(ServiceProvider.name)) == normalized_name.lower())
    )
    if existing is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_PROVIDER",
            message=f"Nhà cung cấp '{normalized_name}' đã tồn tại trong hệ thống.",
            details=[{"field": "name", "message": f"Tên nhà cung cấp '{normalized_name}' đã được sử dụng."}],
        )

    provider = ServiceProvider(
        name=normalized_name,
        service_type=req.service_type.value,
        contact=req.contact,
        is_active=True,
    )
    db.add(provider)
    try:
        db.flush()
        _write_audit_log(
            db=db,
            request=request,
            user_id=current_user.id,
            action="CREATE_SERVICE_PROVIDER",
            entity_type="SERVICE_PROVIDER",
            entity_id=provider.id,
            old_value=None,
            new_value={
                "id": provider.id,
                "name": provider.name,
                "service_type": provider.service_type,
                "contact": provider.contact,
                "is_active": provider.is_active,
            },
            reason=f"Thêm nhà cung cấp dịch vụ '{provider.name}' ({provider.service_type}).",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_PROVIDER",
            message=f"Nhà cung cấp '{normalized_name}' đã tồn tại trong hệ thống.",
            details=[{"field": "name", "message": f"Tên nhà cung cấp '{normalized_name}' đã được sử dụng."}],
        ) from exc
    db.refresh(provider)
    return ServiceProviderSchema.model_validate(provider)


@router.get(
    "/provider-settlements",
    response_model=ProviderSettlementPage,
    status_code=status.HTTP_200_OK,
    summary="Đối soát thu hộ theo tháng (JSON / Excel / PDF)",
    operation_id="listProviderSettlements",
)
def list_provider_settlements(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    provider_id: Optional[int] = Query(default=None, ge=1),
    billing_month: Optional[date] = Query(default=None, description="Tháng đối soát (YYYY-MM-01)"),
    status_param: Optional[str] = Query(default=None, alias="status"),
    format_param: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> Any:
    fmt = format_param.strip().lower()
    if fmt not in ("json", "xlsx", "pdf"):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Tham số format chỉ hỗ trợ `json`, `xlsx` hoặc `pdf`.",
            details=[{"field": "format", "message": f"Giá trị không hợp lệ: {format_param}"}],
        )

    status_clean: Optional[str] = None
    if status_param is not None:
        status_clean = status_param.strip().upper()
        valid_statuses = {s.value for s in ProviderSettlementStatus}
        if status_clean not in valid_statuses:
            raise AppAPIException(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="VALIDATION_ERROR",
                message="Trạng thái đối soát chỉ có thể là PENDING hoặc RECONCILED.",
                details=[{"field": "status", "message": f"Giá trị không hợp lệ: {status_param}"}],
            )

    sync_provider_settlements(
        db=db,
        provider_id=provider_id,
        billing_month=billing_month,
        actor_user_id=current_user.id,
    )

    query = select(ProviderSettlement)
    if provider_id is not None:
        query = query.where(ProviderSettlement.provider_id == provider_id)
    if billing_month is not None:
        query = query.where(ProviderSettlement.billing_month == billing_month)
    if status_clean is not None:
        query = query.where(ProviderSettlement.status == status_clean)

    ordered_stmt = query.options(joinedload(ProviderSettlement.provider)).order_by(
        ProviderSettlement.billing_month.desc(),
        ProviderSettlement.provider_id.asc(),
    )

    if fmt in ("xlsx", "pdf"):
        all_rows = db.scalars(ordered_stmt.limit(1000)).all()
        if fmt == "xlsx":
            return Response(
                content=_export_settlements_xlsx(all_rows),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": 'attachment; filename="doi-soat-ncc.xlsx"'},
            )
        return Response(
            content=_export_settlements_pdf(all_rows),
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="doi-soat-ncc.pdf"'},
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(ordered_stmt.offset((page - 1) * page_size).limit(page_size)).all()

    return ProviderSettlementPage(
        items=[ProviderSettlementSchema.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.post(
    "/provider-settlements",
    response_model=ProviderSettlementSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Tổng hợp / lập bảng đối soát nhà cung cấp cuối tháng cho tháng thu hộ",
    operation_id="createProviderSettlement",
)
def create_provider_settlement(
    req: ProviderSettlementCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> ProviderSettlementSchema:
    provider = db.get(ServiceProvider, req.provider_id)
    if not provider:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy nhà cung cấp có ID {req.provider_id}.",
        )

    existing = db.scalar(
        select(ProviderSettlement.id).where(
            ProviderSettlement.provider_id == req.provider_id,
            ProviderSettlement.billing_month == req.billing_month,
        )
    )
    if existing is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_SETTLEMENT",
            message=f"Đã tồn tại bảng đối soát cho '{provider.name}' tháng {req.billing_month.strftime('%m/%Y')}.",
        )

    collections = compute_utility_collections(
        db=db,
        provider_id=req.provider_id,
        billing_month=req.billing_month,
    )
    total_collected = collections.get((req.provider_id, req.billing_month), Decimal("0")).quantize(Decimal("0.01"))

    settlement = ProviderSettlement(
        provider_id=req.provider_id,
        billing_month=req.billing_month,
        total_collected=total_collected,
        amount_remitted=Decimal("0.00"),
        status=ProviderSettlementStatus.PENDING.value,
        created_by=current_user.id,
    )
    db.add(settlement)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="DUPLICATE_SETTLEMENT",
            message="Bảng đối soát cho nhà cung cấp và tháng này đã tồn tại.",
        ) from exc

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="CREATE_PROVIDER_SETTLEMENT",
        entity_type="PROVIDER_SETTLEMENT",
        entity_id=settlement.id,
        old_value=None,
        new_value={
            "provider_id": req.provider_id,
            "billing_month": req.billing_month.isoformat(),
            "total_collected": int(round(total_collected)),
            "status": settlement.status,
        },
        reason=f"Lập bảng đối soát nhà cung cấp '{provider.name}' tháng {req.billing_month.strftime('%m/%Y')}.",
    )
    db.commit()

    loaded = db.scalar(
        select(ProviderSettlement)
        .options(joinedload(ProviderSettlement.provider))
        .where(ProviderSettlement.id == settlement.id)
    )
    return ProviderSettlementSchema.model_validate(loaded)


@router.post(
    "/provider-settlements/{id:int}/reconcile",
    response_model=ProviderSettlementSchema,
    status_code=status.HTTP_200_OK,
    summary="Ghi nhận đã nộp lại nhà cung cấp",
    operation_id="reconcileProviderSettlement",
)
def reconcile_provider_settlement(
    id: int,
    req: ProviderSettlementReconcile,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ACCOUNTANT")),
) -> ProviderSettlementSchema:
    settlement_id = id
    settlement = db.scalar(
        select(ProviderSettlement)
        .where(ProviderSettlement.id == settlement_id)
        .with_for_update()
    )
    if not settlement:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy bản ghi đối soát nhà cung cấp có ID {settlement_id}.",
        )

    if settlement.status == ProviderSettlementStatus.RECONCILED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_RECONCILED",
            message=f"Bản ghi đối soát ID {settlement_id} đã được xác nhận đối soát trước đó.",
        )

    latest_collections = compute_utility_collections(
        db=db,
        provider_id=settlement.provider_id,
        billing_month=settlement.billing_month,
    )
    latest_amt = latest_collections.get(
        (settlement.provider_id, settlement.billing_month), Decimal("0.00")
    )
    settlement.total_collected = latest_amt.quantize(Decimal("0.01"))

    old_val = {
        "total_collected": int(round(settlement.total_collected)),
        "amount_remitted": int(round(settlement.amount_remitted)),
        "remitted_date": settlement.remitted_date.isoformat() if settlement.remitted_date else None,
        "status": settlement.status,
        "note": settlement.note,
    }

    settlement.amount_remitted = Decimal(req.amount_remitted)
    settlement.remitted_date = req.remitted_date
    settlement.note = req.note
    settlement.status = ProviderSettlementStatus.RECONCILED.value

    _write_audit_log(
        db=db,
        request=request,
        user_id=current_user.id,
        action="RECONCILE_PROVIDER_SETTLEMENT",
        entity_type="PROVIDER_SETTLEMENT",
        entity_id=settlement.id,
        old_value=old_val,
        new_value={
            "total_collected": int(round(settlement.total_collected)),
            "amount_remitted": req.amount_remitted,
            "remitted_date": req.remitted_date.isoformat(),
            "status": settlement.status,
            "note": settlement.note,
        },
        reason=req.note or f"Xác nhận đối soát nộp lại tiền thu hộ (bản ghi ID {settlement.id}).",
    )
    db.commit()

    loaded = db.scalar(
        select(ProviderSettlement)
        .options(joinedload(ProviderSettlement.provider))
        .where(ProviderSettlement.id == settlement.id)
    )
    return ProviderSettlementSchema.model_validate(loaded)
