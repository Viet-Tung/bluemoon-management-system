"""Integration tests toàn diện cho CR-BE-07: Báo cáo điều hành, DOC-03, Quyết toán quỹ & Cổng cư dân tài chính."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
import uuid

from openpyxl import load_workbook
from sqlalchemy import select

from app.core.security import create_access_token
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem, UtilityReading
from app.models.donation import Donation, DonationCampaign
from app.models.fee import FeeType, ServiceProvider
from app.models.payment import Payment, PaymentAllocation
from app.models.portal import ProfileChangeRequest
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.residency import ResidencyEvent, TemporaryAbsence, TemporaryResidence
from app.models.user import AuditLog, User
from app.models.utility import UtilityBill, UtilityPayment, UtilityPaymentAllocation
from tests.conftest import IS_POSTGRES_TEST


def _token_headers(user: User, role_code: str) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": str(user.id),
            "username": user.username,
            "role": role_code,
            "household_id": user.household_id,
            "must_change_password": False,
        }
    )
    return {"Authorization": f"Bearer {token}"}


def _seed_sprint4_world(db_session):
    today = date.today()
    month_cur = today.replace(day=1)

    apt1 = Apartment(code="S4-101", address="S4-101 BlueMoon", floor=1, area_m2=Decimal("80.00"), status="ACTIVE")
    apt2 = Apartment(code="S4-102", address="S4-102 BlueMoon", floor=1, area_m2=Decimal("65.00"), status="ACTIVE")
    db_session.add_all([apt1, apt2])
    db_session.flush()

    hh1 = Household(household_code="HH-S4-101", contact_phone="0911000101", status="ACTIVE")
    hh2 = Household(household_code="HH-S4-102", contact_phone="0911000102", status="ACTIVE")
    db_session.add_all([hh1, hh2])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2025, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2025, 1, 1)),
    ])

    # Nhân khẩu: 2 thường trú (hh1 adult NAM, hh2 adult NU), 1 trẻ em TAM_VANG (< 14), 1 tạm trú (S4-101), 1 đã chuyển đi
    r1 = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Văn An",
        date_of_birth=date(today.year - 35, 3, 10),
        gender="NAM",
        cccd="001090000101",
        permanent_address="101 BlueMoon",
        relationship_to_head="CHỦ HỘ",
        is_head=True,
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    r2 = Resident(
        household_id=hh2.id,
        full_name="Trần Thị Bình",
        date_of_birth=date(today.year - 65, 5, 12),
        gender="NU",
        cccd="001060000102",
        permanent_address="102 BlueMoon",
        relationship_to_head="CHỦ HỘ",
        is_head=True,
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    r_child = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Bé Con",
        date_of_birth=date(today.year - 4, 1, 1),
        gender="NAM",
        no_cccd_reason="Trẻ dưới 14 tuổi",
        permanent_address="101 BlueMoon",
        relationship_to_head="CON",
        is_head=False,
        residence_status="TAM_VANG",
        is_deleted=False,
    )
    r_moved = Resident(
        household_id=hh2.id,
        full_name="Lê Đã Chuyển",
        date_of_birth=date(today.year - 25, 8, 1),
        gender="NAM",
        cccd="001099000999",
        permanent_address="Nơi khác",
        relationship_to_head="EM",
        is_head=False,
        residence_status="DA_CHUYEN_DI",
        is_deleted=False,
    )
    db_session.add_all([r1, r2, r_child, r_moved])
    db_session.flush()

    stay = TemporaryResidence(
        household_id=hh1.id,
        apartment_id=apt1.id,
        full_name="Khách Tạm Trú 1",
        date_of_birth=date(1998, 2, 2),
        gender="NU",
        cccd="001098000111",
        permanent_address="Nam Định",
        start_date=today - timedelta(days=5),
        end_date=today + timedelta(days=5),
        status="ACTIVE",
    )
    absence = TemporaryAbsence(
        resident_id=r_child.id,
        start_date=today - timedelta(days=3),
        end_date=today + timedelta(days=7),
        destination="Về quê",
        reason="Nghỉ hè",
        status="ACTIVE",
    )
    db_session.add_all([stay, absence])
    db_session.flush()

    db_session.add_all([
        ResidencyEvent(
            resident_id=r1.id,
            event_type="CHUYEN_DEN",
            effective_date=today - timedelta(days=2),
            reason="Chuyển đến kỳ báo cáo",
        ),
        ResidencyEvent(
            resident_id=r_moved.id,
            event_type="CHUYEN_DI",
            effective_date=today - timedelta(days=1),
            reason="Chuyển đi kỳ báo cáo",
        ),
    ])

    u3 = db_session.get(User, 3)
    if u3:
        u3.household_id = hh1.id
    u4 = db_session.get(User, 4)
    if u4:
        u4.household_id = hh2.id

    db_session.add(
        ProfileChangeRequest(
            household_id=hh1.id,
            resident_id=r1.id,
            requested_by=3,
            request_type="UPDATE_RESIDENT",
            proposed_data={"phone": "0988777666"},
            evidence_files=[],
            status="PENDING",
        )
    )

    # Fee & Billing: HH1 paid in full (500k), HH2 unpaid overdue (400k, canceled payment shouldn't count!)
    ft_mgmt = FeeType(
        code="S4_MGMT",
        name="Phí quản lý S4",
        fee_group="MANAGEMENT",
        calc_method="PER_HOUSEHOLD",
        unit_label="hộ",
        is_mandatory=True,
        is_pass_through=False,
        status="ACTIVE",
    )
    ft_elec = FeeType(
        code="S4_ELEC",
        name="Tiền điện S4",
        fee_group="UTILITY",
        calc_method="METERED",
        unit_label="kWh",
        is_mandatory=True,
        is_pass_through=True,
        status="ACTIVE",
    )
    prov = ServiceProvider(name="EVN S4", service_type="ELECTRIC", is_active=True)
    db_session.add_all([ft_mgmt, ft_elec, prov])
    db_session.flush()

    bp = BillingPeriod(
        period_month=month_cur,
        name=f"Kỳ {month_cur.strftime('%m/%Y')}",
        cycle="MONTHLY",
        due_date=today - timedelta(days=3),  # quá hạn 3 ngày cho HH2 chưa nộp
        status="OPEN",
    )
    db_session.add(bp)
    db_session.flush()

    inv1 = Invoice(
        billing_period_id=bp.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("80"),
        fee_amount=Decimal("500000"),
        discount_amount=Decimal("0"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("500000"),
        paid_amount=Decimal("500000"),
        status="PAID",
    )
    inv2 = Invoice(
        billing_period_id=bp.id,
        household_id=hh2.id,
        apartment_id=apt2.id,
        apartment_area=Decimal("65"),
        fee_amount=Decimal("400000"),
        discount_amount=Decimal("0"),
        previous_debt=Decimal("0"),
        credit_applied=Decimal("0"),
        total_due=Decimal("400000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    db_session.add_all([inv1, inv2])
    db_session.flush()

    item1 = InvoiceItem(
        invoice_id=inv1.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("1"),
        unit_price=Decimal("500000"),
        gross_amount=Decimal("500000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("500000"),
        credit_applied=Decimal("0"),
        paid_amount=Decimal("500000"),
    )
    item2 = InvoiceItem(
        invoice_id=inv2.id,
        fee_type_id=ft_mgmt.id,
        quantity=Decimal("1"),
        unit_price=Decimal("400000"),
        gross_amount=Decimal("400000"),
        discount_amount=Decimal("0"),
        net_amount=Decimal("400000"),
        credit_applied=Decimal("0"),
        paid_amount=Decimal("0"),
    )
    db_session.add_all([item1, item2])
    db_session.flush()

    now_utc = datetime.now(timezone.utc)
    p1_valid = Payment(
        receipt_no="PT-S4-001",
        household_id=hh1.id,
        paid_at=now_utc,
        amount=Decimal("500000"),
        allocated_amount=Decimal("500000"),
        credit_amount=Decimal("0"),
        method="CASH",
        collected_by=6,
        status="VALID",
        print_count=0,
    )
    p2_cancelled = Payment(
        receipt_no="PT-S4-CANCEL",
        household_id=hh2.id,
        paid_at=now_utc,
        amount=Decimal("999000"),
        allocated_amount=Decimal("999000"),
        credit_amount=Decimal("0"),
        method="CASH",
        collected_by=6,
        status="CANCELLED",
        cancel_reason="Nhập nhầm",
        cancelled_by=2,
        cancelled_at=now_utc,
        print_count=0,
    )
    db_session.add_all([p1_valid, p2_cancelled])
    db_session.flush()
    db_session.add(PaymentAllocation(payment_id=p1_valid.id, invoice_item_id=item1.id, amount=Decimal("500000")))

    db_session.add(
        HouseholdCreditLedger(
            household_id=hh1.id,
            entry_type="OVERPAYMENT",
            amount=Decimal("50000"),
            note="Dư đầu kỳ",
        )
    )

    # Utility stream
    ur1 = UtilityReading(
        household_id=hh1.id,
        fee_type_id=ft_elec.id,
        provider_id=prov.id,
        billing_month=month_cur,
        previous_index=Decimal("100"),
        current_index=Decimal("200"),
        unit_price=Decimal("2000"),
        amount=Decimal("200000"),
        recorded_by=2,
    )
    db_session.add(ur1)
    db_session.flush()

    ub1 = UtilityBill(
        household_id=hh1.id,
        provider_id=prov.id,
        fee_type_id=ft_elec.id,
        service_type="ELECTRIC",
        reading_id=ur1.id,
        billing_month=month_cur,
        consumption=Decimal("100"),
        amount=Decimal("200000"),
        paid_amount=Decimal("0") if IS_POSTGRES_TEST else Decimal("200000"),
        status="UNPAID" if IS_POSTGRES_TEST else "PAID",
    )
    ub2_cancel = UtilityBill(
        household_id=hh2.id,
        provider_id=prov.id,
        fee_type_id=ft_elec.id,
        service_type="ELECTRIC",
        billing_month=month_cur,
        consumption=Decimal("75"),
        amount=Decimal("150000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    db_session.add_all([ub1, ub2_cancel])
    db_session.flush()

    up1 = UtilityPayment(
        receipt_no="TH-S4-001",
        household_id=hh1.id,
        provider_id=prov.id,
        billing_month=month_cur,
        paid_at=now_utc,
        amount=Decimal("200000"),
        method="BANK_TRANSFER",
        reference_no="VCB-S4",
        collected_by=2,
        status="VALID",
        print_count=0,
    )
    up2_cancel = UtilityPayment(
        receipt_no="TH-S4-CANCEL",
        household_id=hh2.id,
        provider_id=prov.id,
        billing_month=month_cur,
        paid_at=now_utc,
        amount=Decimal("150000"),
        method="CASH",
        collected_by=6,
        status="VALID" if IS_POSTGRES_TEST else "CANCELLED",
        cancel_reason=None if IS_POSTGRES_TEST else "Hủy thử",
        cancelled_by=None if IS_POSTGRES_TEST else 2,
        cancelled_at=None if IS_POSTGRES_TEST else now_utc,
        print_count=0,
    )
    db_session.add_all([up1, up2_cancel])
    db_session.flush()
    db_session.add_all([
        UtilityPaymentAllocation(utility_payment_id=up1.id, utility_bill_id=ub1.id, amount=Decimal("200000")),
        UtilityPaymentAllocation(utility_payment_id=up2_cancel.id, utility_bill_id=ub2_cancel.id, amount=Decimal("150000")),
    ])
    db_session.flush()
    if IS_POSTGRES_TEST:
        up2_cancel.status = "CANCELLED"
        up2_cancel.cancel_reason = "Hủy thử"
        up2_cancel.cancelled_by = 2
        up2_cancel.cancelled_at = now_utc
        db_session.flush()

    # Donations stream
    camp = DonationCampaign(
        code="CAMP-S4",
        name="Quỹ Bão Lụt S4",
        start_date=today - timedelta(days=10),
        end_date=today + timedelta(days=10),
        status="CLOSED",
        created_by=2,
    )
    db_session.add(camp)
    db_session.flush()

    d1_valid = Donation(
        voucher_no="DG-S4-001",
        campaign_id=camp.id,
        household_id=hh1.id,
        amount=Decimal("300000"),
        method="CASH",
        collected_by=6,
        donated_at=now_utc,
        status="VALID",
        print_count=0,
    )
    d2_cancel = Donation(
        voucher_no="DG-S4-CANCEL",
        campaign_id=camp.id,
        household_id=hh2.id,
        amount=Decimal("800000"),
        method="CASH",
        collected_by=6,
        donated_at=now_utc,
        status="CANCELLED",
        cancel_reason="Sai hộ",
        cancelled_by=2,
        cancelled_at=now_utc,
        print_count=0,
    )
    db_session.add_all([d1_valid, d2_cancel])
    db_session.commit()

    return {
        "hh1": hh1,
        "hh2": hh2,
        "r1": r1,
        "r2": r2,
        "bp": bp,
        "inv1": inv1,
        "inv2": inv2,
        "p1": p1_valid,
        "p2_cancel": p2_cancelled,
        "up1": up1,
        "up2_cancel": up2_cancel,
        "camp": camp,
        "d1": d1_valid,
        "d2_cancel": d2_cancel,
        "ft_mgmt": ft_mgmt,
        "month_cur": month_cur,
    }


class TestReportsAndDashboardSprint4:
    def test_dashboard_role_isolation_and_kpis(
        self,
        client,
        db_session,
        auth_headers_bqt,
        auth_headers_accountant,
        auth_headers_admin,
        auth_headers_treasurer,
        auth_headers_resident_101,
    ) -> None:
        env = _seed_sprint4_world(db_session)

        for blocked in (auth_headers_admin, auth_headers_treasurer, auth_headers_resident_101):
            assert client.get("/api/v1/dashboard", headers=blocked).status_code == 403

        r_bqt = client.get("/api/v1/dashboard", params={"billing_period_id": env["bp"].id}, headers=auth_headers_bqt)
        assert r_bqt.status_code == 200
        bqt_body = r_bqt.json()
        assert bqt_body["total_households"] == 2
        assert bqt_body["total_residents"] == 3  # 2 THUONG_TRU + 1 TAM_VANG (excludes guest & DA_CHUYEN_DI)
        assert bqt_body["pending_change_requests"] == 1
        assert bqt_body["expiring_stays_count"] == 2
        assert bqt_body["receivable_current_period"] == 900000
        assert bqt_body["collected_current_period"] == 500000
        assert bqt_body["total_debt"] == 400000
        assert bqt_body["collection_rate_pct"] == 55.56

        # NFR-011: ACCOUNTANT sees financial KPIs only, residency fields must be null
        r_acc = client.get("/api/v1/dashboard", params={"billing_period_id": env["bp"].id}, headers=auth_headers_accountant)
        assert r_acc.status_code == 200
        acc_body = r_acc.json()
        assert acc_body["receivable_current_period"] == 900000
        assert acc_body["collected_current_period"] == 500000
        assert acc_body["total_debt"] == 400000
        assert acc_body["total_households"] is None
        assert acc_body["total_residents"] is None
        assert acc_body["expiring_stays_count"] is None
        assert acc_body["expiring_stays"] is None
        assert acc_body["pending_change_requests"] is None

        # Unknown period -> 404
        assert client.get("/api/v1/dashboard", params={"billing_period_id": 999999}, headers=auth_headers_bqt).status_code == 404

    def test_revenue_report_3_streams_period_stats_and_exports(
        self, client, db_session, auth_headers_bqt, auth_headers_accountant, auth_headers_admin
    ) -> None:
        env = _seed_sprint4_world(db_session)

        assert client.get("/api/v1/reports/revenue", headers=auth_headers_admin).status_code == 403
        assert (
            client.get(
                "/api/v1/reports/revenue",
                params={"from": "2026-05-10", "to": "2026-05-01"},
                headers=auth_headers_accountant,
            ).status_code
            == 400
        )

        # Whole 3-stream check (cancelled receipts excluded!)
        r_all = client.get("/api/v1/reports/revenue", headers=auth_headers_accountant)
        assert r_all.status_code == 200
        data_all = r_all.json()
        assert data_all["management_collected"] == 500000
        assert data_all["utility_collected"] == 200000
        assert data_all["donation_collected"] == 300000
        assert data_all["total_collected"] == 1000000
        assert data_all["paid_households_count"] is None

        # Period filter check (AC-25.1)
        r_bp = client.get(
            "/api/v1/reports/revenue",
            params={"billing_period_id": env["bp"].id, "group_by": "fee_type"},
            headers=auth_headers_bqt,
        )
        assert r_bp.status_code == 200
        bp_data = r_bp.json()
        assert bp_data["paid_households_count"] == 1
        assert bp_data["partial_households_count"] == 0
        assert bp_data["unpaid_households_count"] == 1
        assert bp_data["total_debt"] == 400000
        assert bp_data["collection_rate_pct"] == 55.56

        # XLSX + PDF exports
        rx = client.get("/api/v1/reports/revenue", params={"format": "xlsx"}, headers=auth_headers_accountant)
        assert rx.status_code == 200 and load_workbook(io.BytesIO(rx.content)).active.title == "BaoCaoTongThu"
        rp = client.get("/api/v1/reports/revenue", params={"format": "pdf"}, headers=auth_headers_accountant)
        assert rp.status_code == 200 and rp.content.startswith(b"%PDF-")

    def test_demographics_and_residency_doc03_reports_bqt_only(
        self, client, db_session, auth_headers_bqt, auth_headers_accountant, auth_headers_admin
    ) -> None:
        _seed_sprint4_world(db_session)
        today = date.today()

        for role_hdr in (auth_headers_accountant, auth_headers_admin):
            assert client.get("/api/v1/reports/demographics", headers=role_hdr).status_code == 403
            assert (
                client.get(
                    "/api/v1/reports/residency",
                    params={"from": "2026-01-01", "to": "2026-12-31"},
                    headers=role_hdr,
                ).status_code
                == 403
            )

        r_demo = client.get("/api/v1/reports/demographics", headers=auth_headers_bqt)
        assert r_demo.status_code == 200
        demo = r_demo.json()
        assert demo["total_households"] == 2
        assert demo["total_residents"] == 3
        age_map = {b["key"]: b["count"] for b in demo["by_age_group"]}
        assert age_map == {"0-5": 1, "6-17": 0, "18-59": 1, "60+": 1}
        assert client.get("/api/v1/reports/demographics", params={"format": "xlsx"}, headers=auth_headers_bqt).status_code == 200
        assert client.get("/api/v1/reports/demographics", params={"format": "pdf"}, headers=auth_headers_bqt).content.startswith(b"%PDF-")

        # DOC-03 Residency Report
        r_res = client.get(
            "/api/v1/reports/residency",
            params={"from": (today - timedelta(days=10)).isoformat(), "to": (today + timedelta(days=10)).isoformat()},
            headers=auth_headers_bqt,
        )
        assert r_res.status_code == 200
        res_data = r_res.json()
        assert res_data["permanent_count"] == 2
        assert res_data["temporary_stay_count"] == 1
        assert res_data["temporary_absence_count"] == 1
        assert res_data["increase_count"] == 1
        assert res_data["decrease_count"] == 1
        assert len(res_data["items"]) == 5  # 2 THUONG_TRU + 1 TAM_VANG + 1 TAM_TRU + 1 DA_CHUYEN_DI event row

        rx = client.get(
            "/api/v1/reports/residency",
            params={"from": (today - timedelta(days=10)).isoformat(), "to": (today + timedelta(days=10)).isoformat(), "format": "xlsx"},
            headers=auth_headers_bqt,
        )
        assert rx.status_code == 200 and load_workbook(io.BytesIO(rx.content)).active.title == "BaoCaoCongAn_DOC03"
        rp = client.get(
            "/api/v1/reports/residency",
            params={"from": (today - timedelta(days=10)).isoformat(), "to": (today + timedelta(days=10)).isoformat(), "format": "pdf"},
            headers=auth_headers_bqt,
        )
        assert rp.status_code == 200 and rp.content.startswith(b"%PDF-")

    def test_donation_settlements_and_debt_filters(
        self, client, db_session, auth_headers_bqt, auth_headers_accountant, auth_headers_treasurer
    ) -> None:
        env = _seed_sprint4_world(db_session)

        assert client.get("/api/v1/reports/donation-settlements", headers=auth_headers_treasurer).status_code == 403
        r_set = client.get(
            "/api/v1/reports/donation-settlements",
            params={"campaign_id": env["camp"].id},
            headers=auth_headers_accountant,
        )
        assert r_set.status_code == 200
        body = r_set.json()
        assert body["grand_total_collected"] == 300000
        assert body["rows"][0]["contributing_households"] == 1
        assert body["rows"][0]["valid_voucher_count"] == 1

        assert client.get("/api/v1/reports/donation-settlements", params={"format": "xlsx"}, headers=auth_headers_bqt).status_code == 200
        assert client.get("/api/v1/reports/donation-settlements", params={"format": "pdf"}, headers=auth_headers_bqt).content.startswith(b"%PDF-")

        # /reports/debt overdue_only & status filters
        r_debt = client.get(
            "/api/v1/reports/debt",
            params={"overdue_only": "true", "status": "OVERDUE", "fee_type_id": env["ft_mgmt"].id},
            headers=auth_headers_accountant,
        )
        assert r_debt.status_code == 200
        debt_body = r_debt.json()
        assert debt_body["total_debt"] == 400000
        assert len(debt_body["rows"]) == 1
        assert debt_body["rows"][0]["is_overdue"] is True
        assert debt_body["rows"][0]["status"] == "OVERDUE"
        assert debt_body["rows"][0]["days_overdue"] == 3


class TestResidentPortalFinanceSprint4:
    def test_portal_household_expanded_evidence_and_financial_endpoints(
        self, client, db_session, auth_headers_resident_101, auth_headers_resident_102, auth_headers_accountant
    ) -> None:
        env = _seed_sprint4_world(db_session)

        # 1. Expanded /portal/household
        r_hh = client.get("/api/v1/portal/household", headers=auth_headers_resident_101)
        assert r_hh.status_code == 200
        hh_data = r_hh.json()
        assert len(hh_data["residents"]) == 2
        assert len(hh_data["temporary_stays"]) == 1
        assert len(hh_data["temporary_absences"]) == 1
        assert len(hh_data["residency_events"]) == 1

        # 2. Evidence upload
        r_up = client.post(
            "/api/v1/portal/change-requests/evidence",
            files={"file": ("cmnd.png", b"\x89PNG\r\n\x1a\n1234", "image/png")},
            headers=auth_headers_resident_101,
        )
        assert r_up.status_code == 201
        assert r_up.json()["file_name"] == "cmnd.png"
        assert f"/uploads/evidence/hh_{env['hh1'].id}/" in r_up.json()["file_url"]

        r_bad_up = client.post(
            "/api/v1/portal/change-requests/evidence",
            files={"file": ("script.exe", b"MZ", "application/octet-stream")},
            headers=auth_headers_resident_101,
        )
        assert r_bad_up.status_code == 400

        # 3. Portal Invoices, Detail, Notice PDF (HH1 = PAID & 0 debt & 50k credit; HH2 = OVERDUE & 400k debt)
        r_inv1 = client.get("/api/v1/portal/invoices", headers=auth_headers_resident_101)
        assert r_inv1.status_code == 200
        assert r_inv1.json()["total_debt"] == 0
        assert r_inv1.json()["credit_balance"] == 50000

        r_inv2 = client.get("/api/v1/portal/invoices", headers=auth_headers_resident_102)
        assert r_inv2.status_code == 200
        assert r_inv2.json()["total_debt"] == 400000
        assert r_inv2.json()["items"][0]["status"] == "OVERDUE"

        assert client.get(f"/api/v1/portal/invoices/{env['inv1'].id}", headers=auth_headers_resident_101).status_code == 200
        r_notice = client.get(f"/api/v1/portal/invoices/{env['inv1'].id}/notice", headers=auth_headers_resident_101)
        assert r_notice.status_code == 200 and r_notice.content.startswith(b"%PDF-")

        # 4. Portal Payments, Donations & Utilities + Receipts
        assert client.get("/api/v1/portal/payments", headers=auth_headers_resident_101).json()["total"] == 1
        assert client.get(f"/api/v1/portal/payments/{env['p1'].id}/receipt", headers=auth_headers_resident_101).content.startswith(b"%PDF-")

        r_dons = client.get("/api/v1/portal/donations", params={"campaign_id": env["camp"].id}, headers=auth_headers_resident_101)
        assert r_dons.status_code == 200 and r_dons.json()["total"] == 1
        assert client.get(f"/api/v1/portal/donations/{env['d1'].id}/receipt", headers=auth_headers_resident_101).content.startswith(b"%PDF-")

        # Cancelled receipts -> 409 PAYMENT_CANCELLED / DONATION_CANCELLED
        assert client.get(f"/api/v1/portal/payments/{env['p2_cancel'].id}/receipt", headers=auth_headers_resident_102).json()["code"] == "PAYMENT_CANCELLED"
        assert client.get(f"/api/v1/portal/donations/{env['d2_cancel'].id}/receipt", headers=auth_headers_resident_102).json()["code"] == "DONATION_CANCELLED"
        assert client.get(f"/api/v1/portal/utility-payments/{env['up2_cancel'].id}/receipt", headers=auth_headers_resident_102).json()["code"] == "PAYMENT_CANCELLED"

        assert client.get("/api/v1/portal/utility-readings", headers=auth_headers_resident_101).json()["total"] == 1
        assert client.get("/api/v1/portal/utility-bills", params={"status": "PAID"}, headers=auth_headers_resident_101).json()["total"] == 1
        assert client.get("/api/v1/portal/utility-payments", headers=auth_headers_resident_101).json()["total"] == 1
        assert client.get(f"/api/v1/portal/utility-payments/{env['up1'].id}/receipt", headers=auth_headers_resident_101).content.startswith(b"%PDF-")

        # Non-resident blocked
        assert client.get("/api/v1/portal/invoices", headers=auth_headers_accountant).status_code == 403

    def test_portal_idor_returns_403_and_logs_access_denied(self, client, db_session, auth_headers_resident_101) -> None:
        env = _seed_sprint4_world(db_session)

        # Resident 101 tries accessing HH2 resources -> 403 FORBIDDEN + AuditLog(ACCESS_DENIED)
        for url, entity_type, entity_id in (
            (f"/api/v1/portal/invoices/{env['inv2'].id}", "INVOICE", str(env["inv2"].id)),
            (f"/api/v1/portal/invoices/{env['inv2'].id}/notice", "INVOICE", str(env["inv2"].id)),
            (f"/api/v1/portal/payments/{env['p2_cancel'].id}/receipt", "PAYMENT", str(env["p2_cancel"].id)),
            (f"/api/v1/portal/donations/{env['d2_cancel'].id}/receipt", "DONATION", str(env["d2_cancel"].id)),
            (f"/api/v1/portal/utility-payments/{env['up2_cancel'].id}/receipt", "UTILITY_PAYMENT", str(env["up2_cancel"].id)),
        ):
            r = client.get(url, headers=auth_headers_resident_101)
            assert r.status_code == 403, f"Expected 403 for IDOR {url}, got {r.status_code}"
            assert r.json()["code"] == "FORBIDDEN"
            log = db_session.scalar(
                select(AuditLog).where(
                    AuditLog.action == "ACCESS_DENIED",
                    AuditLog.entity_type == entity_type,
                    AuditLog.entity_id == entity_id,
                )
            )
            assert log is not None

        # Truly missing ID -> 404 NOT_FOUND
        assert client.get("/api/v1/portal/invoices/999999", headers=auth_headers_resident_101).status_code == 404
        assert client.get("/api/v1/portal/donations/999999/receipt", headers=auth_headers_resident_101).status_code == 404
        assert client.get("/api/v1/portal/utility-payments/999999/receipt", headers=auth_headers_resident_101).status_code == 404
