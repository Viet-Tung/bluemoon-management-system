"""Dịch vụ tổng hợp cảnh báo hết hạn & báo cáo nhân khẩu định kỳ Công an khu vực mẫu DOC-03 (US-09, US-11)."""

from datetime import date, timedelta
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.rbac_middleware import AppAPIException
from app.models.property import ApartmentOccupancy, Household, Resident
from app.models.residency import ResidencyEvent, TemporaryAbsence, TemporaryResidence
from app.schemas.report import ResidencyReport, ResidencyReportRow, ResidencyReportStatus
from app.schemas.residency import (
    ExpiringStay,
    ExpiringStayType,
    ResidencyEventType,
    TemporaryAbsenceStatus,
    TemporaryStayStatus,
)
from app.services.report_export import ExportColumn, build_tabular_pdf, build_tabular_xlsx, vn_now_str

_EXPIRING_WARNING_DAYS = 15
_ACTIVE_PERMANENT_STATUSES = ("THUONG_TRU", "TAM_VANG")
_INCREASE_EVENTS = ("CHUYEN_DEN", "SINH")
_DECREASE_EVENTS = ("CHUYEN_DI", "QUA_DOI")


def get_expiring_stays(db: Session, today: Optional[date] = None) -> List[ExpiringStay]:
    """Lấy danh sách tạm trú & tạm vắng sắp hết hạn (<= 15 ngày) hoặc đã quá hạn (US-09, US-43)."""
    ref_day = today or date.today()
    cutoff = ref_day + timedelta(days=_EXPIRING_WARNING_DAYS)
    expiring_items: List[ExpiringStay] = []

    stays = db.scalars(
        select(TemporaryResidence)
        .options(joinedload(TemporaryResidence.household))
        .where(
            TemporaryResidence.status.in_(
                (TemporaryStayStatus.ACTIVE.value, TemporaryStayStatus.EXPIRED.value)
            ),
            TemporaryResidence.end_date <= cutoff,
        )
    ).all()
    for s in stays:
        days_left = (s.end_date - ref_day).days
        expiring_items.append(
            ExpiringStay(
                stay_type=ExpiringStayType.TAM_TRU,
                record_id=s.id,
                household_id=s.household_id,
                household_code=s.household_code,
                full_name=s.full_name,
                end_date=s.end_date,
                days_left=days_left,
                is_overdue=days_left < 0,
                days_overdue=abs(days_left) if days_left < 0 else 0,
            )
        )

    absences = db.scalars(
        select(TemporaryAbsence)
        .join(Resident, Resident.id == TemporaryAbsence.resident_id)
        .options(joinedload(TemporaryAbsence.resident).joinedload(Resident.household))
        .where(
            TemporaryAbsence.status.in_(
                (TemporaryAbsenceStatus.ACTIVE.value, TemporaryAbsenceStatus.EXPIRED.value)
            ),
            TemporaryAbsence.end_date <= cutoff,
            Resident.is_deleted.is_(False),
        )
    ).all()
    for a in absences:
        if not a.resident:
            continue
        days_left = (a.end_date - ref_day).days
        expiring_items.append(
            ExpiringStay(
                stay_type=ExpiringStayType.TAM_VANG,
                record_id=a.id,
                household_id=a.resident.household_id,
                household_code=a.household_code,
                full_name=a.resident.full_name,
                end_date=a.end_date,
                days_left=days_left,
                is_overdue=days_left < 0,
                days_overdue=abs(days_left) if days_left < 0 else 0,
            )
        )

    expiring_items.sort(key=lambda item: (item.days_left, item.end_date, item.stay_type.value, item.record_id))
    return expiring_items


def _household_apt_code(household: Optional[Household]) -> Optional[str]:
    if not household or not household.occupancies:
        return None
    active_occ = next((occ for occ in household.occupancies if occ.end_date is None), None)
    if active_occ and active_occ.apartment:
        return active_occ.apartment.code
    latest = max(household.occupancies, key=lambda occ: (occ.start_date, occ.id))
    return latest.apartment.code if latest.apartment else None


def build_residency_report(db: Session, from_date: date, to_date: date) -> ResidencyReport:
    """Tổng hợp báo cáo nhân khẩu định kỳ Công an khu vực mẫu DOC-03 khớp danh sách chi tiết (AC-11.1)."""
    if from_date > to_date:
        raise AppAPIException(
            status_code=400,
            code="VALIDATION_ERROR",
            message="Khoảng thời gian báo cáo không hợp lệ: 'from' không được lớn hơn 'to'.",
            details=[{"field": "from", "message": "Ngày bắt đầu lớn hơn ngày kết thúc."}],
        )

    period_events = db.scalars(
        select(ResidencyEvent)
        .where(
            ResidencyEvent.effective_date >= from_date,
            ResidencyEvent.effective_date <= to_date,
            ResidencyEvent.resident_id.is_not(None),
        )
        .order_by(ResidencyEvent.effective_date.desc(), ResidencyEvent.id.desc())
    ).all()

    latest_event_by_resident: Dict[int, ResidencyEvent] = {}
    for ev in period_events:
        if ev.resident_id is not None and ev.resident_id not in latest_event_by_resident:
            latest_event_by_resident[ev.resident_id] = ev

    relevant_event_rids = set(latest_event_by_resident.keys())
    residents = db.scalars(
        select(Resident)
        .options(
            joinedload(Resident.household)
            .selectinload(Household.occupancies)
            .joinedload(ApartmentOccupancy.apartment)
        )
        .where(
            Resident.is_deleted.is_(False),
            (
                Resident.residence_status.in_(_ACTIVE_PERMANENT_STATUSES)
                | Resident.id.in_(relevant_event_rids)
            )
            if relevant_event_rids
            else Resident.residence_status.in_(_ACTIVE_PERMANENT_STATUSES),
        )
        .order_by(Resident.household_id.asc(), Resident.id.asc())
    ).all()

    items: List[ResidencyReportRow] = []
    for res in residents:
        ev = latest_event_by_resident.get(res.id)
        if res.residence_status in ("DA_CHUYEN_DI", "DA_QUA_DOI") and ev is None:
            continue
        hh = res.household
        items.append(
            ResidencyReportRow(
                resident_id=res.id,
                household_code=hh.household_code if hh else "",
                apartment_code=_household_apt_code(hh),
                full_name=res.full_name,
                date_of_birth=res.date_of_birth,
                gender=res.gender,
                cccd=res.cccd,
                relationship_to_head=res.relationship_to_head,
                residence_status=ResidencyReportStatus(res.residence_status),
                permanent_address=res.permanent_address,
                event_type=ResidencyEventType(ev.event_type) if ev else None,
                effective_date=ev.effective_date if ev else None,
            )
        )

    stays = db.scalars(
        select(TemporaryResidence)
        .options(
            joinedload(TemporaryResidence.household),
            joinedload(TemporaryResidence.apartment),
        )
        .where(
            TemporaryResidence.start_date <= to_date,
            TemporaryResidence.end_date >= from_date,
            TemporaryResidence.status.in_(
                (TemporaryStayStatus.ACTIVE.value, TemporaryStayStatus.EXPIRED.value)
            ),
        )
        .order_by(TemporaryResidence.household_id.asc(), TemporaryResidence.id.asc())
    ).all()

    for stay in stays:
        in_period = from_date <= stay.start_date <= to_date
        items.append(
            ResidencyReportRow(
                resident_id=None,
                household_code=stay.household.household_code if stay.household else "",
                apartment_code=stay.apartment.code if stay.apartment else None,
                full_name=stay.full_name,
                date_of_birth=stay.date_of_birth,
                gender=stay.gender,
                cccd=stay.cccd,
                relationship_to_head="Tạm trú",
                residence_status=ResidencyReportStatus.TAM_TRU,
                permanent_address=stay.permanent_address,
                event_type=ResidencyEventType.TAM_TRU if in_period else None,
                effective_date=stay.start_date if in_period else None,
            )
        )

    items.sort(key=lambda r: (r.apartment_code or "", r.household_code, r.full_name))

    permanent_count = sum(1 for r in items if r.residence_status == ResidencyReportStatus.THUONG_TRU)
    temporary_stay_count = sum(1 for r in items if r.residence_status == ResidencyReportStatus.TAM_TRU)
    temporary_absence_count = sum(1 for r in items if r.residence_status == ResidencyReportStatus.TAM_VANG)
    increase_count = sum(1 for r in items if r.event_type and r.event_type.value in _INCREASE_EVENTS)
    decrease_count = sum(1 for r in items if r.event_type and r.event_type.value in _DECREASE_EVENTS)

    return ResidencyReport(
        from_date=from_date,
        to_date=to_date,
        permanent_count=permanent_count,
        temporary_stay_count=temporary_stay_count,
        temporary_absence_count=temporary_absence_count,
        increase_count=increase_count,
        decrease_count=decrease_count,
        items=items,
    )


_DOC03_COLUMNS = [
    ExportColumn("STT", 6, 8, "center"),
    ExportColumn("Căn hộ", 11, 15, "center"),
    ExportColumn("Mã hộ", 14, 20, "left"),
    ExportColumn("Họ và tên", 24, 34, "left"),
    ExportColumn("Ngày sinh", 12, 19, "center"),
    ExportColumn("Giới", 8, 12, "center"),
    ExportColumn("CCCD", 15, 23, "center"),
    ExportColumn("Địa chỉ thường trú", 26, 40, "left"),
    ExportColumn("Quan hệ", 14, 19, "left"),
    ExportColumn("Cư trú", 15, 22, "center"),
    ExportColumn("Biến động", 14, 21, "center"),
    ExportColumn("Ngày HL", 12, 19, "center"),
]


def _doc03_rows(report: ResidencyReport) -> List[List[object]]:
    rows: List[List[object]] = []
    for idx, it in enumerate(report.items, start=1):
        rows.append([
            idx,
            it.apartment_code or "—",
            it.household_code,
            it.full_name,
            it.date_of_birth.strftime("%d/%m/%Y") if it.date_of_birth else "—",
            it.gender or "—",
            it.cccd or "—",
            it.permanent_address or "—",
            it.relationship_to_head or "—",
            it.residence_status.value,
            it.event_type.value if it.event_type else "—",
            it.effective_date.strftime("%d/%m/%Y") if it.effective_date else "—",
        ])
    return rows


def export_residency_doc03_xlsx(report: ResidencyReport) -> bytes:
    """Xuất báo cáo nhân khẩu định kỳ Công an mẫu DOC-03 ra Excel (.xlsx)."""
    subtitle = (
        f"Mẫu DOC-03   |   Kỳ báo cáo: {report.from_date.strftime('%d/%m/%Y')} - {report.to_date.strftime('%d/%m/%Y')}"
        f"   |   Xuất lúc: {vn_now_str()} (Giờ Việt Nam)"
    )
    summary = [
        f"Thường trú: {report.permanent_count}   |   Tạm trú: {report.temporary_stay_count}   |   "
        f"Tạm vắng: {report.temporary_absence_count}   |   Tăng: {report.increase_count}   |   Giảm: {report.decrease_count}"
    ]
    return build_tabular_xlsx(
        sheet_title="BaoCaoCongAn_DOC03",
        banner_title="BÁO CÁO NHÂN KHẨU ĐỊNH KỲ CÔNG AN KHU VỰC (MẪU DOC-03) — BLUEMOON",
        subtitle=subtitle,
        columns=_DOC03_COLUMNS,
        rows=_doc03_rows(report),
        summary_lines=summary,
        signature_notes=["TM. BAN QUẢN TRỊ CHUNG CƯ BLUEMOON (Ký, đóng dấu)"],
    )


def export_residency_doc03_pdf(report: ResidencyReport) -> bytes:
    """Xuất báo cáo nhân khẩu định kỳ Công an mẫu DOC-03 ra PDF (A4 ngang)."""
    subtitle = (
        f"Mẫu DOC-03   |   Kỳ: {report.from_date.strftime('%d/%m/%Y')} - {report.to_date.strftime('%d/%m/%Y')}"
        f"   |   Xuất lúc: {vn_now_str()}"
    )
    summary = [
        f"Thường trú: <b>{report.permanent_count}</b>   |   "
        f"Tạm trú: <b>{report.temporary_stay_count}</b>   |   "
        f"Tạm vắng: <b>{report.temporary_absence_count}</b>   |   "
        f"Tăng: <b>{report.increase_count}</b>   |   "
        f"Giảm: <b>{report.decrease_count}</b>"
    ]
    return build_tabular_pdf(
        doc_title="Báo cáo nhân khẩu định kỳ mẫu DOC-03 - BlueMoon",
        banner_title="BÁO CÁO NHÂN KHẨU ĐỊNH KỲ CÔNG AN KHU VỰC (MẪU DOC-03)",
        subtitle=subtitle,
        columns=_DOC03_COLUMNS,
        rows=_doc03_rows(report),
        summary_paragraphs=summary,
        landscape_mode=True,
        signature_headers=["NGƯỜI LẬP BIỂU", "TỔ DÂN PHỐ / BQT", "XÁC NHẬN CÔNG AN KHU VỰC"],
    )
