"""Unit tests cô lập cho xuất PDF (biên lai, giấy báo, thu hộ) và xuất Excel/PDF báo cáo."""

from datetime import date, datetime, timezone
from decimal import Decimal
import io
from types import SimpleNamespace

from openpyxl import load_workbook

from app.schemas.donation import DonationCampaignStatus
from app.schemas.report import (
    CountBucket,
    DebtReport,
    DebtRow,
    DebtStatus,
    DemographicsReport,
    DonationSettlementReport,
    DonationSettlementRow,
    ResidencyReport,
    ResidencyReportRow,
    ResidencyReportStatus,
    RevenueCategory,
    RevenueReport,
    RevenueRow,
)
from app.services.debt_report import export_debt_report_pdf, export_debt_report_xlsx
from app.services.demographics_report import export_demographics_pdf, export_demographics_xlsx
from app.services.donation_settlement import export_settlement_pdf, export_settlement_xlsx
from app.services.receipt_pdf import (
    amount_to_vietnamese_words,
    format_vnd,
    render_donation_receipt_pdf,
    render_invoice_notice_pdf,
    render_payment_receipt_pdf,
    render_utility_payment_receipt_pdf,
)
from app.services.residency_report import export_residency_doc03_pdf, export_residency_doc03_xlsx
from app.services.revenue_report import export_revenue_pdf, export_revenue_xlsx


def _assert_valid_pdf(raw: bytes) -> None:
    assert raw.startswith(b"%PDF-")
    assert b"%%EOF" in raw[-64:]
    assert len(raw) > 500


class TestReceiptAndExportPdfUnit:
    def test_currency_formatting_and_vietnamese_words(self) -> None:
        assert format_vnd(0) == "0 VNĐ"
        assert format_vnd(1250000) == "1.250.000 VNĐ"
        assert amount_to_vietnamese_words(0) == "Không đồng"
        assert "một trăm nghìn" in amount_to_vietnamese_words(100000).lower()
        assert "hai triệu" in amount_to_vietnamese_words(2505000).lower()

    def test_payment_receipt_pdf_first_and_copy(self) -> None:
        alloc = SimpleNamespace(
            amount=Decimal("500000"),
            invoice_item=SimpleNamespace(
                fee_name="Phí quản lý vận hành",
                description="Phí QLVH 03/2026",
                invoice=SimpleNamespace(
                    billing_period=SimpleNamespace(period_month=date(2026, 3, 1), name="Kỳ 03/2026")
                ),
            ),
        )
        pay = SimpleNamespace(
            receipt_no="PT-2026-0001",
            household_id=1,
            household_code="HH-A101",
            apartment_code="A-101",
            head_name="Nguyễn Văn A",
            collector_name="Thủ Quỹ",
            collected_by=6,
            paid_at=datetime(2026, 3, 5, 10, 0, tzinfo=timezone.utc),
            amount=Decimal("500000"),
            allocated_amount=Decimal("500000"),
            credit_amount=Decimal("0"),
            method="CASH",
            reference_no=None,
            note="Thu trực tiếp",
            status="VALID",
            cancel_reason=None,
            print_count=1,
            household=SimpleNamespace(residents=[]),
            allocations=[alloc],
        )
        pdf_orig = render_payment_receipt_pdf(pay, print_count_override=1)
        pdf_copy = render_payment_receipt_pdf(pay, print_count_override=2)
        _assert_valid_pdf(pdf_orig)
        _assert_valid_pdf(pdf_copy)
        assert b"copy=NO" in pdf_orig
        assert b"copy=YES" in pdf_copy

    def test_invoice_notice_donation_and_utility_pdfs(self) -> None:
        period = SimpleNamespace(
            period_month=date(2026, 4, 1),
            name="Kỳ 04/2026",
            due_date=date(2026, 4, 15),
        )
        inv = SimpleNamespace(
            household_id=1,
            household_code="HH-B202",
            apartment_code="B-202",
            apartment_area=80.0,
            fee_amount=Decimal("800000"),
            discount_amount=Decimal("0"),
            previous_debt=Decimal("0"),
            credit_applied=Decimal("100000"),
            total_due=Decimal("700000"),
            paid_amount=Decimal("0"),
            household=SimpleNamespace(residents=[]),
            items=[
                SimpleNamespace(
                    fee_name="Phí quản lý",
                    quantity=Decimal("80"),
                    unit_price=Decimal("10000"),
                    gross_amount=Decimal("800000"),
                    discount_amount=Decimal("0"),
                    net_amount=Decimal("800000"),
                    exemption_reason=None,
                )
            ],
        )
        _assert_valid_pdf(render_invoice_notice_pdf([inv], period))

        don = SimpleNamespace(
            voucher_no="DG-2026-0001",
            campaign_id=1,
            campaign_name="Quỹ Vì Người Nghèo",
            household_id=1,
            household_code="HH-B202",
            apartment_code="B-202",
            collector_name="Thủ Quỹ",
            collected_by=6,
            donated_at=datetime(2026, 4, 2, 8, 0, tzinfo=timezone.utc),
            amount=Decimal("200000"),
            method="CASH",
            reference_no=None,
            note="Ủng hộ",
            status="VALID",
            cancel_reason=None,
            print_count=1,
        )
        _assert_valid_pdf(render_donation_receipt_pdf(don, print_count_override=1))
        _assert_valid_pdf(render_donation_receipt_pdf(don, print_count_override=2))

        upay = SimpleNamespace(
            receipt_no="TH-2026-0001",
            provider_id=1,
            provider_name="EVN Hà Nội",
            household_id=1,
            household_code="HH-B202",
            apartment_code="B-202",
            collector_name="Kế Toán",
            collected_by=2,
            billing_month=date(2026, 4, 1),
            paid_at=datetime(2026, 4, 3, 9, 0, tzinfo=timezone.utc),
            amount=Decimal("350000"),
            method="BANK_TRANSFER",
            reference_no="FT123",
            note="CK điện",
            status="VALID",
            cancel_reason=None,
            print_count=1,
            allocations=[
                SimpleNamespace(
                    amount=Decimal("350000"),
                    utility_bill=SimpleNamespace(fee_name="Tiền điện", billing_month=date(2026, 4, 1)),
                )
            ],
        )
        _assert_valid_pdf(render_utility_payment_receipt_pdf(upay, print_count_override=1))
        _assert_valid_pdf(render_utility_payment_receipt_pdf(upay, print_count_override=2))

    def test_all_report_xlsx_and_pdf_exporters(self) -> None:
        debt = DebtReport(
            rows=[
                DebtRow(
                    household_id=1,
                    household_code="HH-01",
                    apartment_code="A101",
                    head_name="Nguyễn Văn A",
                    head_phone="0901",
                    total_debt=500000,
                    unpaid_periods=1,
                    paid_amount=100000,
                    due_date=date(2026, 1, 15),
                    days_overdue=10,
                    is_overdue=True,
                    status=DebtStatus.OVERDUE,
                )
            ],
            total_debt=500000,
        )
        assert load_workbook(io.BytesIO(export_debt_report_xlsx(debt))).active.title == "BaoCaoCongNo"
        _assert_valid_pdf(export_debt_report_pdf(debt))

        rev = RevenueReport(
            rows=[
                RevenueRow(
                    period_month=date(2026, 4, 1),
                    revenue_category=RevenueCategory.MANDATORY_FEE,
                    receivable=1000000,
                    collected=800000,
                )
            ],
            total_receivable=1000000,
            total_collected=800000,
            management_collected=800000,
            utility_collected=0,
            donation_collected=0,
        )
        assert load_workbook(io.BytesIO(export_revenue_xlsx(rev))).active.title == "BaoCaoTongThu"
        _assert_valid_pdf(export_revenue_pdf(rev))

        demo = DemographicsReport(
            total_households=1,
            total_residents=2,
            by_gender=[CountBucket(key="NAM", count=1), CountBucket(key="NU", count=1)],
            by_age_group=[CountBucket(key="18-59", count=2)],
            by_residence_status=[CountBucket(key="THUONG_TRU", count=2)],
        )
        assert load_workbook(io.BytesIO(export_demographics_xlsx(demo))).active.title == "CoCauNhanKhau"
        _assert_valid_pdf(export_demographics_pdf(demo))

        residency = ResidencyReport(
            from_date=date(2026, 4, 1),
            to_date=date(2026, 4, 30),
            permanent_count=1,
            temporary_stay_count=0,
            temporary_absence_count=0,
            increase_count=0,
            decrease_count=0,
            items=[
                ResidencyReportRow(
                    resident_id=1,
                    household_code="HH-01",
                    apartment_code="A101",
                    full_name="Nguyễn Văn A",
                    residence_status=ResidencyReportStatus.THUONG_TRU,
                )
            ],
        )
        assert load_workbook(io.BytesIO(export_residency_doc03_xlsx(residency))).active.title == "BaoCaoCongAn_DOC03"
        _assert_valid_pdf(export_residency_doc03_pdf(residency))

        settlement = DonationSettlementReport(
            rows=[
                DonationSettlementRow(
                    campaign_id=1,
                    campaign_code="Q1",
                    campaign_name="Quỹ khuyến học",
                    start_date=date(2026, 4, 1),
                    end_date=date(2026, 4, 30),
                    status=DonationCampaignStatus.CLOSED,
                    contributing_households=2,
                    valid_voucher_count=2,
                    total_collected=600000,
                )
            ],
            grand_total_collected=600000,
        )
        assert load_workbook(io.BytesIO(export_settlement_xlsx(settlement))).active.title == "QuyetToanQuyPhuong"
        _assert_valid_pdf(export_settlement_pdf(settlement))
