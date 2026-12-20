from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles
from app.models.user import User
from app.schemas.report import (
    Dashboard,
    DebtReport,
    DebtStatus,
    DemographicsReport,
    DonationSettlementReport,
    ReportFormat,
    ResidencyReport,
    RevenueGroupBy,
    RevenueReport,
)
from app.services.dashboard_service import build_dashboard
from app.services.debt_report import (
    build_debt_report,
    export_debt_report_pdf,
    export_debt_report_xlsx,
)
from app.services.demographics_report import (
    build_demographics_report,
    export_demographics_pdf,
    export_demographics_xlsx,
)
from app.services.donation_settlement import (
    build_donation_settlements,
    export_settlement_pdf,
    export_settlement_xlsx,
)
from app.services.residency_report import (
    build_residency_report,
    export_residency_doc03_pdf,
    export_residency_doc03_xlsx,
)
from app.services.revenue_report import (
    build_revenue_report,
    export_revenue_pdf,
    export_revenue_xlsx,
)

router = APIRouter(tags=["Search & Reports"])

_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_PDF_MEDIA_TYPE = "application/pdf"


def _normalize_format(fmt: str) -> str:
    normalized = fmt.strip().lower()
    if normalized not in (
        ReportFormat.JSON.value,
        ReportFormat.XLSX.value,
        ReportFormat.PDF.value,
    ):
        raise AppAPIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="VALIDATION_ERROR",
            message="Định dạng báo cáo không hợp lệ.",
            details=[
                {
                    "field": "format",
                    "message": "Tham số format chỉ chấp nhận một trong các giá trị: json, xlsx, pdf.",
                }
            ],
        )
    return normalized


def _binary_response(content: bytes, fmt: str, filename_stem: str) -> Response:
    if fmt == ReportFormat.XLSX.value:
        return Response(
            content=content,
            media_type=_XLSX_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{filename_stem}.xlsx"'},
        )
    return Response(
        content=content,
        media_type=_PDF_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename_stem}.pdf"'},
    )


# =====================================================================
# US-43 / US-09: GET /dashboard — Dashboard điều hành tổng quan
# =====================================================================
@router.get(
    "/dashboard",
    response_model=Dashboard,
    status_code=status.HTTP_200_OK,
    summary="Dashboard điều hành tổng quan",
    description=(
        "Dashboard tổng quan theo kỳ thu chọn (AC-43.1). "
        "Trả đầy đủ KPI tài chính cho BQT & ACCOUNTANT; dữ liệu dân cư & cảnh báo tạm trú/tạm vắng chỉ trả cho BQT (AC-43.2, AC-43.3)."
    ),
    operation_id="getDashboard",
)
def get_dashboard(
    billing_period_id: Optional[int] = Query(
        default=None,
        ge=1,
        description="Chọn kỳ thu cần hiển thị (mặc định kỳ thu mới nhất)",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
) -> Dashboard:
    return build_dashboard(
        db,
        billing_period_id=billing_period_id,
        include_residency_alerts=bool(current_user.role and current_user.role.code == "BQT"),
    )


# =====================================================================
# US-24 / US-25 / US-26: GET /reports/revenue — Báo cáo tổng thu 3 luồng
# =====================================================================
@router.get(
    "/reports/revenue",
    response_model=RevenueReport,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo tổng thu theo tháng/khoản thu",
    description=(
        "Tổng hợp báo cáo tổng thu chỉ tính giao dịch VALID, tách biệt 3 luồng: "
        "MANDATORY_FEE, UTILITY_PASS_THROUGH và VOLUNTARY_DONATION (AC-24.1, AC-25.1). Hỗ trợ JSON/XLSX/PDF."
    ),
    operation_id="getRevenueReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file nhị phân.",
            "content": {
                "application/json": {"schema": RevenueReport.model_json_schema()},
                _XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
                _PDF_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def get_revenue_report(
    format: str = Query(default=ReportFormat.JSON.value, description="Định dạng: json, xlsx hoặc pdf"),
    from_date: Optional[date] = Query(default=None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: Optional[date] = Query(default=None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    group_by: RevenueGroupBy = Query(default=RevenueGroupBy.MONTH, description="Nhóm theo month/fee_type/fee_group/revenue_category"),
    billing_period_id: Optional[int] = Query(default=None, ge=1, description="Chọn kỳ thu để tính thống kê hộ & tỷ lệ hoàn thành"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
):
    normalized_fmt = _normalize_format(format)
    report, period = build_revenue_report(
        db,
        from_date=from_date,
        to_date=to_date,
        group_by=group_by,
        billing_period_id=billing_period_id,
    )
    suffix = f"ky-{period.period_month.strftime('%Y-%m')}" if period else "tong-hop"
    if normalized_fmt == ReportFormat.XLSX.value:
        return _binary_response(
            export_revenue_xlsx(report, from_date=from_date, to_date=to_date, period=period),
            normalized_fmt,
            f"bao-cao-tong-thu-{suffix}",
        )
    if normalized_fmt == ReportFormat.PDF.value:
        return _binary_response(
            export_revenue_pdf(report, from_date=from_date, to_date=to_date, period=period),
            normalized_fmt,
            f"bao-cao-tong-thu-{suffix}",
        )
    return report


# =====================================================================
# US-21 / US-26: GET /reports/debt — Báo cáo danh sách hộ nợ đọng
# =====================================================================
@router.get(
    "/reports/debt",
    response_model=DebtReport,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo danh sách hộ nợ đọng",
    description=(
        "Tổng hợp danh sách hộ gia đình còn công nợ sắp xếp giảm dần theo tổng nợ (US-21, US-26). "
        "`format=json` trả JSON; `format=xlsx` xuất Excel; `format=pdf` xuất PDF tiếng Việt. "
        "Phân quyền: BQT, ACCOUNTANT."
    ),
    operation_id="getDebtReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file nhị phân.",
            "content": {
                "application/json": {"schema": DebtReport.model_json_schema()},
                _XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
                _PDF_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def get_debt_report(
    format: str = Query(
        default=ReportFormat.JSON.value,
        description="Định dạng trả về: json, xlsx hoặc pdf",
    ),
    billing_period_id: Optional[int] = Query(
        default=None,
        ge=1,
        description="Lọc theo ID kỳ thu phí (bỏ trống để tổng hợp tất cả các kỳ)",
    ),
    fee_type_id: Optional[int] = Query(
        default=None,
        ge=1,
        description="Lọc công nợ theo khoản thu (AC-21.1)",
    ),
    overdue_only: bool = Query(
        default=False,
        description="Chỉ lấy các hộ/khoản đã quá hạn nộp (AC-21.2)",
    ),
    debt_status: Optional[DebtStatus] = Query(
        default=None,
        alias="status",
        description="Lọc theo trạng thái nợ: UNPAID, PARTIAL hoặc OVERDUE (AC-21.1)",
    ),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT", "ACCOUNTANT")),
):
    normalized_fmt = _normalize_format(format)
    report, period = build_debt_report(
        db,
        billing_period_id=billing_period_id,
        fee_type_id=fee_type_id,
        overdue_only=overdue_only,
        status_filter=debt_status,
    )
    period_name = period.name if period else None
    suffix = f"ky-{period.period_month.strftime('%Y-%m')}" if period else "tat-ca-ky"

    if normalized_fmt == ReportFormat.XLSX.value:
        return _binary_response(
            export_debt_report_xlsx(report, period_name=period_name),
            normalized_fmt,
            f"bao-cao-cong-no-{suffix}",
        )
    if normalized_fmt == ReportFormat.PDF.value:
        return _binary_response(
            export_debt_report_pdf(report, period_name=period_name),
            normalized_fmt,
            f"bao-cao-cong-no-{suffix}",
        )
    return report


# =====================================================================
# US-27: GET /reports/demographics — Báo cáo thống kê cơ cấu nhân khẩu
# =====================================================================
@router.get(
    "/reports/demographics",
    response_model=DemographicsReport,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo thống kê cơ cấu nhân khẩu",
    description=(
        "Thống kê nhân khẩu thường trú hiện tại theo giới tính và 4 nhóm tuổi (0-5, 6-17, 18-59, 60+). "
        "Phân quyền: chỉ BQT (NFR-011)."
    ),
    operation_id="getDemographicsReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file nhị phân.",
            "content": {
                "application/json": {"schema": DemographicsReport.model_json_schema()},
                _XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
                _PDF_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def get_demographics_report(
    format: str = Query(default=ReportFormat.JSON.value, description="Định dạng: json, xlsx hoặc pdf"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT")),
):
    normalized_fmt = _normalize_format(format)
    report = build_demographics_report(db)
    if normalized_fmt == ReportFormat.XLSX.value:
        return _binary_response(
            export_demographics_xlsx(report),
            normalized_fmt,
            "bao-cao-co-cau-nhan-khau",
        )
    if normalized_fmt == ReportFormat.PDF.value:
        return _binary_response(
            export_demographics_pdf(report),
            normalized_fmt,
            "bao-cao-co-cau-nhan-khau",
        )
    return report


# =====================================================================
# US-11: GET /reports/residency — Báo cáo nhân khẩu Công an mẫu DOC-03
# =====================================================================
@router.get(
    "/reports/residency",
    response_model=ResidencyReport,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo nhân khẩu định kỳ Công an khu vực (mẫu DOC-03)",
    description=(
        "Thống kê thường trú, tạm trú, tạm vắng, biến động tăng/giảm trong kỳ (from..to) "
        "khớp danh sách chi tiết và xuất Excel/PDF mẫu DOC-03 (AC-11.1, AC-11.2)."
    ),
    operation_id="getResidencyReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file nhị phân mẫu DOC-03.",
            "content": {
                "application/json": {"schema": ResidencyReport.model_json_schema()},
                _XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
                _PDF_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def get_residency_report(
    from_date: date = Query(..., alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: date = Query(..., alias="to", description="Đến ngày (YYYY-MM-DD)"),
    format: str = Query(default=ReportFormat.JSON.value, description="Định dạng: json, xlsx hoặc pdf"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("BQT")),
):
    normalized_fmt = _normalize_format(format)
    report = build_residency_report(db, from_date=from_date, to_date=to_date)
    stem = f"bao-cao-nhan-khau-doc03-{from_date.isoformat()}_{to_date.isoformat()}"
    if normalized_fmt == ReportFormat.XLSX.value:
        return _binary_response(export_residency_doc03_xlsx(report), normalized_fmt, stem)
    if normalized_fmt == ReportFormat.PDF.value:
        return _binary_response(export_residency_doc03_pdf(report), normalized_fmt, stem)
    return report


# =====================================================================
# US-42: GET /reports/donation-settlements — Quyết toán quỹ tự nguyện
# =====================================================================
@router.get(
    "/reports/donation-settlements",
    tags=["Donations", "Search & Reports"],
    response_model=DonationSettlementReport,
    status_code=status.HTTP_200_OK,
    summary="Báo cáo tổng hợp & quyết toán quỹ vận động tự nguyện theo mẫu phường",
    description=(
        "Tổng hợp từng đợt vận động (chỉ tính phiếu VALID chưa hủy, số hộ đóng góp khớp tổng giao dịch) "
        "và kết xuất Excel/PDF biểu mẫu Phường/MTTQ (US-42, AC-42.1)."
    ),
    operation_id="getDonationSettlementReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file biểu mẫu quyết toán phường.",
            "content": {
                "application/json": {"schema": DonationSettlementReport.model_json_schema()},
                _XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
                _PDF_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def get_donation_settlement_report(
    format: str = Query(default=ReportFormat.JSON.value, description="Định dạng: json, xlsx hoặc pdf"),
    campaign_id: Optional[int] = Query(default=None, ge=1, description="Lọc theo đợt vận động cụ thể"),
    from_date: Optional[date] = Query(default=None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: Optional[date] = Query(default=None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ACCOUNTANT", "BQT")),
):
    normalized_fmt = _normalize_format(format)
    report = build_donation_settlements(
        db,
        campaign_id=campaign_id,
        from_date=from_date,
        to_date=to_date,
    )
    stem = f"quyet-toan-quy-{campaign_id}" if campaign_id else "quyet-toan-quy-tong-hop"
    if normalized_fmt == ReportFormat.XLSX.value:
        return _binary_response(
            export_settlement_xlsx(report, from_date=from_date, to_date=to_date),
            normalized_fmt,
            stem,
        )
    if normalized_fmt == ReportFormat.PDF.value:
        return _binary_response(
            export_settlement_pdf(report, from_date=from_date, to_date=to_date),
            normalized_fmt,
            stem,
        )
    return report
