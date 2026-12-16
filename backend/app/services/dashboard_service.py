"""Dịch vụ tổng hợp Dashboard điều hành tổng quan phân tách vai trò BQT & ACCOUNTANT (US-43, NFR-011)."""

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rbac_middleware import AppAPIException
from app.models.billing import BillingPeriod
from app.models.portal import ProfileChangeRequest
from app.models.property import Household, Resident
from app.schemas.billing import BillingPeriod as BillingPeriodSchema
from app.schemas.report import Dashboard, RevenueGroupBy
from app.services.debt_report import build_debt_report
from app.services.residency_report import get_expiring_stays
from app.services.revenue_report import build_revenue_report, compute_period_collection_stats

_PERMANENT_STATUSES = ("THUONG_TRU", "TAM_VANG")


def build_dashboard(
    db: Session,
    billing_period_id: Optional[int] = None,
    include_residency_alerts: bool = False,
) -> Dashboard:
    """
    Tổng hợp KPI tài chính, biểu đồ doanh thu theo tháng và cảnh báo cư trú cho Dashboard.
    Ẩn hoàn toàn dữ liệu dân cư & cảnh báo (`None`) khi `include_residency_alerts=False` (`ACCOUNTANT`, NFR-011).
    """
    if billing_period_id is not None:
        period = db.get(BillingPeriod, billing_period_id)
        if period is None:
            raise AppAPIException(
                status_code=404,
                code="BILLING_PERIOD_NOT_FOUND",
                message=f"Không tìm thấy kỳ thu ID={billing_period_id}.",
            )
    else:
        period = db.scalar(
            select(BillingPeriod).order_by(BillingPeriod.period_month.desc(), BillingPeriod.id.desc())
        )

    if period is not None:
        stats = compute_period_collection_stats(db, period)
        current_period_schema: Optional[BillingPeriodSchema] = BillingPeriodSchema.model_validate(period)
        rec_cur = stats.receivable
        col_cur = stats.collected
        rate_cur = stats.collection_rate_pct
    else:
        current_period_schema = None
        rec_cur = 0
        col_cur = 0
        rate_cur = 0.0

    debt_report, _ = build_debt_report(db)
    monthly_report, _ = build_revenue_report(db, group_by=RevenueGroupBy.MONTH)

    total_households = None
    total_residents = None
    pending_change_requests = None
    expiring_stays = None
    expiring_stays_count = None

    if include_residency_alerts:
        total_households = int(
            db.scalar(select(func.count(Household.id)).where(Household.status == "ACTIVE")) or 0
        )
        total_residents = int(
            db.scalar(
                select(func.count(Resident.id)).where(
                    Resident.is_deleted.is_(False),
                    Resident.residence_status.in_(_PERMANENT_STATUSES),
                )
            )
            or 0
        )
        pending_change_requests = int(
            db.scalar(
                select(func.count(ProfileChangeRequest.id)).where(
                    ProfileChangeRequest.status == "PENDING"
                )
            )
            or 0
        )
        expiring_stays = get_expiring_stays(db)
        expiring_stays_count = len(expiring_stays)

    return Dashboard(
        total_households=total_households,
        total_residents=total_residents,
        current_period=current_period_schema,
        receivable_current_period=rec_cur,
        collected_current_period=col_cur,
        total_debt=debt_report.total_debt,
        expiring_stays_count=expiring_stays_count,
        pending_change_requests=pending_change_requests,
        collection_rate_pct=rate_cur,
        monthly_revenue=monthly_report.rows,
        expiring_stays=expiring_stays,
    )
