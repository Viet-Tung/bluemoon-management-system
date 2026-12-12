from typing import Optional
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles
from app.models.user import User
from app.schemas.report import DebtReport, ReportFormat
from app.services.debt_report import (
    build_debt_report,
    export_debt_report_pdf,
    export_debt_report_xlsx,
)

router = APIRouter(tags=["Search & Reports"])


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
        "Phân quyền: ADMIN, ACCOUNTANT."
    ),
    operation_id="getDebtReport",
    responses={
        200: {
            "description": "OK. `format=json` trả JSON; `xlsx` / `pdf` trả file nhị phân.",
            "content": {
                "application/json": {"schema": DebtReport.model_json_schema()},
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {
                    "schema": {"type": "string", "format": "binary"}
                },
                "application/pdf": {
                    "schema": {"type": "string", "format": "binary"}
                },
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
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles("ADMIN", "ACCOUNTANT")),
):
    normalized_fmt = format.strip().lower()
    if normalized_fmt not in (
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

    report, period = build_debt_report(db, billing_period_id=billing_period_id)
    period_name = period.name if period else None
    suffix = f"ky-{period.period_month.strftime('%Y-%m')}" if period else "tat-ca-ky"

    if normalized_fmt == ReportFormat.XLSX.value:
        xlsx_bytes = export_debt_report_xlsx(report, period_name=period_name)
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="bao-cao-cong-no-{suffix}.xlsx"',
            },
        )

    if normalized_fmt == ReportFormat.PDF.value:
        pdf_bytes = export_debt_report_pdf(report, period_name=period_name)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="bao-cao-cong-no-{suffix}.pdf"',
            },
        )

    return report
