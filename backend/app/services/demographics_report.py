"""Dịch vụ thống kê cơ cấu nhân khẩu thường trú hiện tại & xuất Excel/PDF (US-27)."""

from datetime import date
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.property import Household, Resident
from app.schemas.report import CountBucket, DemographicsReport
from app.services.report_export import ExportColumn, build_tabular_pdf, build_tabular_xlsx, vn_now_str
from app.services.validators import calculate_age

_PERMANENT_STATUSES = ("THUONG_TRU", "TAM_VANG")
_AGE_ORDER = ("0-5", "6-17", "18-59", "60+")
_GENDER_ORDER = ("NAM", "NU", "KHAC")


def _age_group_key(age: int) -> str:
    if age <= 5:
        return "0-5"
    if age <= 17:
        return "6-17"
    if age <= 59:
        return "18-59"
    return "60+"


def build_demographics_report(db: Session, ref_date: date | None = None) -> DemographicsReport:
    """
    Thống kê cơ cấu nhân khẩu thường trú hiện tại theo giới tính và 4 nhóm tuổi chuẩn AC-27.1.
    Loại trừ nhân khẩu đã xóa mềm, đã chuyển đi, đã qua đời và khách tạm trú.
    """
    today = ref_date or date.today()
    total_households = (
        db.scalar(select(func.count(Household.id)).where(Household.status == "ACTIVE")) or 0
    )

    residents = db.execute(
        select(Resident.gender, Resident.date_of_birth, Resident.residence_status).where(
            Resident.is_deleted.is_(False),
            Resident.residence_status.in_(_PERMANENT_STATUSES),
        )
    ).all()

    gender_counts: Dict[str, int] = {k: 0 for k in _GENDER_ORDER}
    age_counts: Dict[str, int] = {k: 0 for k in _AGE_ORDER}
    status_counts: Dict[str, int] = {k: 0 for k in _PERMANENT_STATUSES}

    for gender, dob, r_status in residents:
        g_key = gender if gender in gender_counts else "KHAC"
        gender_counts[g_key] += 1

        age = max(0, calculate_age(dob, today)) if dob is not None else 0
        age_counts[_age_group_key(age)] += 1

        if r_status in status_counts:
            status_counts[r_status] += 1

    return DemographicsReport(
        total_households=int(total_households),
        total_residents=len(residents),
        by_gender=[CountBucket(key=k, count=gender_counts[k]) for k in _GENDER_ORDER],
        by_age_group=[CountBucket(key=k, count=age_counts[k]) for k in _AGE_ORDER],
        by_residence_status=[CountBucket(key=k, count=status_counts[k]) for k in _PERMANENT_STATUSES],
    )


_DEMO_COLUMNS = [
    ExportColumn("STT", 8, 12, "center"),
    ExportColumn("Tiêu chí phân loại", 28, 50, "left"),
    ExportColumn("Nhóm chi tiết", 28, 52, "left"),
    ExportColumn("Số lượng (người)", 20, 34, "right"),
]

_KEY_LABELS = {
    "NAM": "Nam",
    "NU": "Nữ",
    "KHAC": "Khác",
    "0-5": "0 - 5 tuổi (Mầm non)",
    "6-17": "6 - 17 tuổi (Học sinh)",
    "18-59": "18 - 59 tuổi (Lao động)",
    "60+": "60+ tuổi (Cao tuổi)",
    "THUONG_TRU": "Thường trú tại căn hộ",
    "TAM_VANG": "Đang tạm vắng có đăng ký",
}


def _demographics_rows(report: DemographicsReport) -> List[List[object]]:
    rows: List[List[object]] = []
    idx = 1
    for group_title, buckets in (
        ("Giới tính", report.by_gender),
        ("Nhóm tuổi", report.by_age_group),
        ("Trạng thái cư trú", report.by_residence_status),
    ):
        for b in buckets:
            rows.append([idx, group_title, _KEY_LABELS.get(b.key, b.key), b.count])
            idx += 1
    return rows


def export_demographics_xlsx(report: DemographicsReport) -> bytes:
    """Xuất báo cáo cơ cấu nhân khẩu ra Excel (.xlsx)."""
    subtitle = f"Xuất lúc: {vn_now_str()} (Giờ Việt Nam)"
    summary = [
        f"Tổng hộ gia đình đang cư trú: {report.total_households} hộ   |   "
        f"Tổng nhân khẩu thường trú hiện tại: {report.total_residents} người"
    ]
    return build_tabular_xlsx(
        sheet_title="CoCauNhanKhau",
        banner_title="BÁO CÁO THỐNG KÊ CƠ CẤU NHÂN KHẨU THƯỜNG TRÚ — CHUNG CƯ BLUEMOON",
        subtitle=subtitle,
        columns=_DEMO_COLUMNS,
        rows=_demographics_rows(report),
        summary_lines=summary,
    )


def export_demographics_pdf(report: DemographicsReport) -> bytes:
    """Xuất báo cáo cơ cấu nhân khẩu ra PDF Unicode tiếng Việt."""
    subtitle = f"Chung cư BlueMoon — Xuất lúc: {vn_now_str()} (Giờ Việt Nam)"
    summary = [
        f"Tổng số hộ đang cư trú: <b>{report.total_households}</b> hộ   |   "
        f"Tổng nhân khẩu thường trú hiện tại: <b>{report.total_residents}</b> người"
    ]
    return build_tabular_pdf(
        doc_title="Báo cáo thống kê cơ cấu nhân khẩu - BlueMoon",
        banner_title="BÁO CÁO THỐNG KÊ CƠ CẤU NHÂN KHẨU THƯỜNG TRÚ",
        subtitle=subtitle,
        columns=_DEMO_COLUMNS,
        rows=_demographics_rows(report),
        summary_paragraphs=summary,
        signature_headers=["NGƯỜI LẬP BIỂU", "BAN QUẢN TRỊ"],
    )
