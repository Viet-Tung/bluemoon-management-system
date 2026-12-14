"""
Test Suite for Sprint 3 (US-20, US-21):
- US-20: Xuất biên lai thu tiền điện tử PDF (DOC-02) với dấu BẢN SAO từ lần in thứ 2,
         dấu ĐÃ HỦY cho biên lai đã hủy, và cổng cư dân tải biên lai chống IDOR.
- US-21: Báo cáo danh sách hộ nợ đọng hỗ trợ 3 định dạng (json, xlsx, pdf) & lọc theo kỳ thu.

Specification & Standards:
- docs/openapi.yaml:
  - GET /payments/{id}/receipt         (getPaymentReceipt, US-20: TREASURER, ACCOUNTANT)
  - GET /portal/payments/{id}/receipt  (getPortalPaymentReceipt, US-20: RESIDENT)
  - GET /reports/debt                  (getDebtReport, US-21/US-26: ADMIN, ACCOUNTANT)
- docs/PRODUCT_BACKLOG.md (US-20, AC-20.2, US-21, AC-44.2)
"""

from datetime import date
from decimal import Decimal
import io
import uuid
import pytest
from openpyxl import load_workbook
from sqlalchemy import delete, event, select

from app.core.security import create_access_token, get_password_hash
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.fee import FeeType
from app.models.payment import Payment, PaymentAllocation
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User
from app.services.receipt_pdf import amount_to_vietnamese_words


# ==============================================================================
# Auth Helpers & Fixtures
# ==============================================================================

def make_headers(
    role: str,
    sub: str,
    username: str,
    must_change_password: bool = False,
):
    token = create_access_token({
        "sub": str(sub),
        "username": username,
        "role": role,
        "must_change_password": must_change_password,
    })
    return {"Authorization": f"Bearer {token}"}


def _with_idem(headers: dict, key: str | None = None) -> dict:
    return {**headers, "Idempotency-Key": key or f"rpt-{uuid.uuid4().hex[:12]}"}


@pytest.fixture
def admin_headers():
    return make_headers(role="ADMIN", sub="1", username="admin_test")


@pytest.fixture
def accountant_headers():
    return make_headers(role="ACCOUNTANT", sub="2", username="accountant_test")


@pytest.fixture
def treasurer_headers(db_session):
    role = db_session.scalar(select(Role).where(Role.code == "TREASURER"))
    if not role:
        role = Role(id=3, code="TREASURER", name="Thủ quỹ")
        db_session.add(role)
        db_session.commit()

    user = db_session.scalar(select(User).where(User.username == "treasurer_us20_21"))
    if not user:
        user = User(
            username="treasurer_us20_21",
            password_hash=get_password_hash("TreasurerPass123!"),
            full_name="Thủ Quỹ US20-21",
            email="treasurer_us20_21@bluemoon.local",
            role_id=role.id,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="TREASURER", sub=str(user.id), username=user.username)


@pytest.fixture
def must_change_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_us20_21"))
    if not user:
        user = User(
            username="must_change_us20_21",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Đổi Mật Khẩu US20-21",
            email="must_change_us20_21@bluemoon.local",
            role_id=3,
            is_active=True,
            must_change_password=True,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(
        role="TREASURER",
        sub=str(user.id),
        username=user.username,
        must_change_password=True,
    )


# ==============================================================================
# Isolated Data Fixture with Strict FK-Ordered Cleanup
# ==============================================================================

@pytest.fixture
def receipt_debt_env(db_session):
    """Seed isolated households, residents, resident users, periods, invoices, and items for US-20 & US-21."""
    ft_mgmt = FeeType(
        code="PQL_RPT2021",
        name="Phí quản lý (Test US20-21)",
        fee_group="MANDATORY",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        is_pass_through=False,
        status="ACTIVE",
    )
    ft_park = FeeType(
        code="PGX_RPT2021",
        name="Phí gửi xe (Test US20-21)",
        fee_group="MANDATORY",
        calc_method="PER_VEHICLE",
        vehicle_type="MOTORBIKE",
        unit_label="xe",
        cycle="MONTHLY",
        is_pass_through=False,
        status="ACTIVE",
    )
    db_session.add_all([ft_mgmt, ft_park])
    db_session.flush()

    bp_jan = BillingPeriod(
        name="Kỳ 01/2032 (Test US20-21)",
        period_month=date(2032, 1, 1),
        due_date=date(2032, 1, 25),
        status="OPEN",
        created_by=2,
    )
    bp_feb = BillingPeriod(
        name="Kỳ 02/2032 (Test US20-21)",
        period_month=date(2032, 2, 1),
        due_date=date(2032, 2, 25),
        status="OPEN",
        created_by=2,
    )
    db_session.add_all([bp_jan, bp_feb])
    db_session.flush()

    # Household 1: owes 2 periods (Jan: 300k + 100k = 400k, Feb: 300k) -> 700k total
    # Household 2: owes 1 period  (Jan: 200k, Feb: paid)              -> 200k total
    # Household 3: 0 debt         (Jan: paid, Feb: paid)              -> excluded from debt report
    apt1 = Apartment(code="RPT2021-A1", floor=1, area_m2=Decimal("75"), status="ACTIVE")
    apt2 = Apartment(code="RPT2021-A2", floor=1, area_m2=Decimal("80"), status="ACTIVE")
    apt3 = Apartment(code="RPT2021-A3", floor=1, area_m2=Decimal("65"), status="ACTIVE")
    hh1 = Household(household_code="HH-RPT2021-A1", status="ACTIVE", contact_phone="0903201001")
    hh2 = Household(household_code="HH-RPT2021-A2", status="ACTIVE", contact_phone="0903201002")
    hh3 = Household(household_code="HH-RPT2021-A3", status="ACTIVE", contact_phone="0903201003")
    db_session.add_all([apt1, apt2, apt3, hh1, hh2, hh3])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2031, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2031, 1, 1)),
        ApartmentOccupancy(apartment_id=apt3.id, household_id=hh3.id, start_date=date(2031, 1, 1)),
        Resident(
            household_id=hh1.id,
            full_name="Nguyễn Hoàng Nam",
            date_of_birth=date(1985, 6, 15),
            gender="NAM",
            is_head=True,
            phone="0913201001",
            residence_status="THUONG_TRU",
            is_deleted=False,
        ),
        Resident(
            household_id=hh2.id,
            full_name="Trần Thị Minh Châu",
            date_of_birth=date(1988, 9, 20),
            gender="NU",
            is_head=True,
            phone="0913201002",
            residence_status="THUONG_TRU",
            is_deleted=False,
        ),
        Resident(
            household_id=hh3.id,
            full_name="Phạm Văn An",
            date_of_birth=date(1990, 2, 10),
            gender="NAM",
            is_head=True,
            phone="0913201003",
            residence_status="THUONG_TRU",
            is_deleted=False,
        ),
    ])

    # Resident portal users bound to HH1, HH2, and unlinked
    pw = get_password_hash("ResidentPass123!")
    res_role = db_session.scalar(select(Role).where(Role.code == "RESIDENT"))
    u_res1 = User(
        username="res_us20_hh1",
        password_hash=pw,
        full_name="Cư Dân US20 Hộ 1",
        email="res_us20_hh1@bluemoon.local",
        role_id=res_role.id,
        household_id=hh1.id,
        is_active=True,
        must_change_password=False,
    )
    u_res_unlinked = User(
        username="res_us20_unlinked",
        password_hash=pw,
        full_name="Cư Dân Chưa Gắn Hộ",
        email="res_us20_unlinked@bluemoon.local",
        role_id=res_role.id,
        household_id=None,
        is_active=True,
        must_change_password=False,
    )
    db_session.add_all([u_res1, u_res_unlinked])
    db_session.flush()

    # Invoices & Items
    inv1_jan = Invoice(
        billing_period_id=bp_jan.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("75"),
        fee_amount=Decimal("400000"),
        total_due=Decimal("400000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    inv1_feb = Invoice(
        billing_period_id=bp_feb.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("75"),
        fee_amount=Decimal("300000"),
        total_due=Decimal("300000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    inv2_jan = Invoice(
        billing_period_id=bp_jan.id,
        household_id=hh2.id,
        apartment_id=apt2.id,
        apartment_area=Decimal("80"),
        fee_amount=Decimal("200000"),
        total_due=Decimal("200000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    inv2_feb = Invoice(
        billing_period_id=bp_feb.id,
        household_id=hh2.id,
        apartment_id=apt2.id,
        apartment_area=Decimal("80"),
        fee_amount=Decimal("320000"),
        total_due=Decimal("320000"),
        paid_amount=Decimal("320000"),
        status="PAID",
    )
    inv3_jan = Invoice(
        billing_period_id=bp_jan.id,
        household_id=hh3.id,
        apartment_id=apt3.id,
        apartment_area=Decimal("65"),
        fee_amount=Decimal("260000"),
        total_due=Decimal("260000"),
        paid_amount=Decimal("260000"),
        status="PAID",
    )
    db_session.add_all([inv1_jan, inv1_feb, inv2_jan, inv2_feb, inv3_jan])
    db_session.flush()

    db_session.add_all([
        InvoiceItem(
            invoice_id=inv1_jan.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("75"),
            unit_price=Decimal("4000"),
            gross_amount=Decimal("300000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("300000"),
            paid_amount=Decimal("0"),
            description="75 m2 x 4,000 đ",
        ),
        InvoiceItem(
            invoice_id=inv1_jan.id,
            fee_type_id=ft_park.id,
            quantity=Decimal("1"),
            unit_price=Decimal("100000"),
            gross_amount=Decimal("100000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("100000"),
            paid_amount=Decimal("0"),
            description="1 xe máy x 100,000 đ",
        ),
        InvoiceItem(
            invoice_id=inv1_feb.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("75"),
            unit_price=Decimal("4000"),
            gross_amount=Decimal("300000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("300000"),
            paid_amount=Decimal("0"),
            description="75 m2 x 4,000 đ",
        ),
        InvoiceItem(
            invoice_id=inv2_jan.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("50"),
            unit_price=Decimal("4000"),
            gross_amount=Decimal("200000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("200000"),
            paid_amount=Decimal("0"),
        ),
        InvoiceItem(
            invoice_id=inv2_feb.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("80"),
            unit_price=Decimal("4000"),
            gross_amount=Decimal("320000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("320000"),
            paid_amount=Decimal("320000"),
        ),
        InvoiceItem(
            invoice_id=inv3_jan.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("65"),
            unit_price=Decimal("4000"),
            gross_amount=Decimal("260000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("260000"),
            paid_amount=Decimal("260000"),
        ),
    ])
    db_session.commit()

    env = {
        "ft_mgmt_id": ft_mgmt.id,
        "ft_park_id": ft_park.id,
        "bp_jan_id": bp_jan.id,
        "bp_feb_id": bp_feb.id,
        "hh1_id": hh1.id,
        "hh2_id": hh2.id,
        "hh3_id": hh3.id,
        "res1_user_id": u_res1.id,
        "res1_headers": make_headers(role="RESIDENT", sub=str(u_res1.id), username=u_res1.username),
        "res_unlinked_headers": make_headers(
            role="RESIDENT", sub=str(u_res_unlinked.id), username=u_res_unlinked.username
        ),
        "extra_hh_ids": [],
        "extra_apt_ids": [],
    }

    yield env

    # Strict FK-ordered cleanup
    db_session.rollback()
    all_hh_ids = [hh1.id, hh2.id, hh3.id] + env["extra_hh_ids"]
    all_apt_ids = [apt1.id, apt2.id, apt3.id] + env["extra_apt_ids"]
    all_bp_ids = [bp_jan.id, bp_feb.id]
    all_ft_ids = [ft_mgmt.id, ft_park.id]
    created_user_ids = [u_res1.id, u_res_unlinked.id]

    pay_ids = list(
        db_session.scalars(select(Payment.id).where(Payment.household_id.in_(all_hh_ids))).all()
    )
    inv_ids = list(
        db_session.scalars(
            select(Invoice.id).where(
                (Invoice.household_id.in_(all_hh_ids)) | (Invoice.billing_period_id.in_(all_bp_ids))
            )
        ).all()
    )

    if pay_ids:
        db_session.execute(
            delete(AuditLog).where(
                AuditLog.entity_type == "PAYMENT",
                AuditLog.entity_id.in_([str(pid) for pid in pay_ids]),
            )
        )
        db_session.execute(delete(PaymentAllocation).where(PaymentAllocation.payment_id.in_(pay_ids)))

    db_session.execute(delete(AuditLog).where(AuditLog.user_id.in_(created_user_ids)))
    db_session.execute(
        delete(HouseholdCreditLedger).where(HouseholdCreditLedger.household_id.in_(all_hh_ids))
    )
    if pay_ids:
        db_session.execute(delete(Payment).where(Payment.id.in_(pay_ids)))
    if inv_ids:
        db_session.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id.in_(inv_ids)))
        db_session.execute(delete(Invoice).where(Invoice.id.in_(inv_ids)))

    db_session.execute(delete(BillingPeriod).where(BillingPeriod.id.in_(all_bp_ids)))
    db_session.execute(delete(FeeType).where(FeeType.id.in_(all_ft_ids)))
    db_session.execute(delete(User).where(User.id.in_(created_user_ids)))
    db_session.execute(delete(Resident).where(Resident.household_id.in_(all_hh_ids)))
    db_session.execute(delete(ApartmentOccupancy).where(ApartmentOccupancy.household_id.in_(all_hh_ids)))
    db_session.execute(delete(Household).where(Household.id.in_(all_hh_ids)))
    db_session.execute(delete(Apartment).where(Apartment.id.in_(all_apt_ids)))
    db_session.commit()


# ==============================================================================
# 1. Unit Tests: Vietnamese Currency Words Helper
# ==============================================================================

class TestReceiptPdfUnitHelpers:
    @pytest.mark.parametrize(
        "amount,expected",
        [
            (0, "Không đồng"),
            (15000, "Mười lăm nghìn đồng"),
            (25000, "Hai mươi lăm nghìn đồng"),
            (105000, "Một trăm linh năm nghìn đồng"),
            (1250000, "Một triệu hai trăm năm mươi nghìn đồng"),
            (21000000, "Hai mươi mốt triệu đồng"),
            (1005000000, "Một tỷ không trăm linh năm triệu đồng"),
        ],
    )
    def test_amount_to_vietnamese_words(self, amount, expected):
        assert amount_to_vietnamese_words(amount) == expected


# ==============================================================================
# 2. US-20: GET /payments/{id}/receipt (Cashier & Accountant)
# ==============================================================================

class TestCashierReceiptPdfUS20:
    def test_rbac_and_404_on_payment_receipt(
        self,
        client,
        receipt_debt_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
        must_change_headers,
    ):
        p = client.post(
            "/api/v1/payments",
            json={"household_id": receipt_debt_env["hh1_id"], "amount": 200000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        pid = p["id"]

        assert client.get(f"/api/v1/payments/{pid}/receipt").status_code == 401
        assert client.get(f"/api/v1/payments/{pid}/receipt", headers=admin_headers).status_code == 403
        assert client.get(f"/api/v1/payments/{pid}/receipt", headers=receipt_debt_env["res1_headers"]).status_code == 403
        assert client.get(f"/api/v1/payments/{pid}/receipt", headers=must_change_headers).json()["code"] == "PASSWORD_CHANGE_REQUIRED"
        assert client.get("/api/v1/payments/99999999/receipt", headers=treasurer_headers).status_code == 404
        assert client.get(f"/api/v1/payments/{pid}/receipt", headers=accountant_headers).status_code == 200

    def test_print_count_watermark_ban_sao_cancelled_and_zero_n_plus_one(
        self,
        client,
        db_session,
        receipt_debt_env,
        accountant_headers,
        treasurer_headers,
    ):
        # Create payment covering 3 items (700k) + 150k overpayment = 850k
        p = client.post(
            "/api/v1/payments",
            json={
                "household_id": receipt_debt_env["hh1_id"],
                "amount": 850000,
                "method": "BANK_TRANSFER",
                "reference_no": "VCB-US20-01",
                "note": "Thanh toán 2 kỳ và nộp trước",
            },
            headers=_with_idem(treasurer_headers),
        ).json()
        pid = p["id"]
        assert p["print_count"] == 0

        # Print #1 (Original: print_count=1, copy=NO) + Zero N+1 check
        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r1 = client.get(f"/api/v1/payments/{pid}/receipt", headers=treasurer_headers)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)

        assert r1.status_code == 200
        assert r1.headers["content-type"] == "application/pdf"
        assert f'filename="bien-lai-{p["receipt_no"]}.pdf"' in r1.headers["content-disposition"]
        assert r1.headers["x-receipt-print-count"] == "1"
        assert r1.content.startswith(b"%PDF-") and b"%%EOF" in r1.content[-64:]
        assert b"print_count=1 | copy=NO | status=VALID" in r1.content
        assert len(queries) <= 10, f"N+1 detected on receipt PDF: {len(queries)} queries"

        # Print #2 (Copy: print_count=2, BẢN SAO watermark — AC-20.2)
        r2 = client.get(f"/api/v1/payments/{pid}/receipt", headers=treasurer_headers)
        assert r2.status_code == 200
        assert r2.headers["x-receipt-print-count"] == "2"
        assert b"print_count=2 | copy=YES | status=VALID" in r2.content

        # Print #3 via root alias without /api/v1
        r3 = client.get(f"/payments/{pid}/receipt", headers=accountant_headers)
        assert r3.status_code == 200
        assert r3.headers["x-receipt-print-count"] == "3"
        assert b"print_count=3 | copy=YES | status=VALID" in r3.content

        db_session.expire_all()
        assert db_session.get(Payment, pid).print_count == 3

        # Cancel receipt then download PDF -> ĐÃ HỦY + BẢN SAO
        assert client.post(
            f"/api/v1/payments/{pid}/cancel",
            json={"cancel_reason": "Nhập sai số tiền chuyển khoản"},
            headers=accountant_headers,
        ).status_code == 200

        r4 = client.get(f"/api/v1/payments/{pid}/receipt", headers=accountant_headers)
        assert r4.status_code == 200
        assert r4.headers["x-receipt-print-count"] == "4"
        assert b"print_count=4 | copy=YES | status=CANCELLED" in r4.content


# ==============================================================================
# 3. US-20: GET /portal/payments/{id}/receipt (Resident + Anti-IDOR AC-44.2)
# ==============================================================================

class TestPortalReceiptPdfAndIdorUS20:
    def test_portal_receipt_rbac_own_download_and_idor_block(
        self,
        client,
        db_session,
        receipt_debt_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        p_hh1 = client.post(
            "/api/v1/payments",
            json={"household_id": receipt_debt_env["hh1_id"], "amount": 250000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        p_hh2 = client.post(
            "/api/v1/payments",
            json={"household_id": receipt_debt_env["hh2_id"], "amount": 200000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()

        res1_headers = receipt_debt_env["res1_headers"]
        res_unlinked_headers = receipt_debt_env["res_unlinked_headers"]

        # RBAC checks
        assert client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt").status_code == 401
        assert client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt", headers=admin_headers).status_code == 403
        assert client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt", headers=accountant_headers).status_code == 403
        assert client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt", headers=treasurer_headers).status_code == 403
        assert client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt", headers=res_unlinked_headers).status_code == 403

        # Resident 1 downloads own receipt: 1st = Original, 2nd = BẢN SAO (via root alias too)
        r1 = client.get(f"/api/v1/portal/payments/{p_hh1['id']}/receipt", headers=res1_headers)
        assert r1.status_code == 200
        assert r1.headers["content-type"] == "application/pdf"
        assert r1.headers["x-receipt-print-count"] == "1"
        assert r1.content.startswith(b"%PDF-") and b"print_count=1 | copy=NO" in r1.content

        r2 = client.get(f"/portal/payments/{p_hh1['id']}/receipt", headers=res1_headers)
        assert r2.status_code == 200
        assert r2.headers["x-receipt-print-count"] == "2"
        assert b"print_count=2 | copy=YES" in r2.content

        # IDOR attack: Resident 1 attempts to download HH2's receipt -> 404 + ACCESS_DENIED AuditLog
        r_idor = client.get(f"/api/v1/portal/payments/{p_hh2['id']}/receipt", headers=res1_headers)
        assert r_idor.status_code == 404 and r_idor.json()["code"] == "NOT_FOUND"

        r_missing = client.get("/api/v1/portal/payments/99999999/receipt", headers=res1_headers)
        assert r_missing.status_code == 404
        assert r_idor.json()["message"] == r_missing.json()["message"]

        db_session.expire_all()
        assert db_session.get(Payment, p_hh2["id"]).print_count == 0

        denied = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "ACCESS_DENIED",
                AuditLog.entity_type == "PAYMENT",
                AuditLog.entity_id == str(p_hh2["id"]),
                AuditLog.user_id == receipt_debt_env["res1_user_id"],
            )
        )
        assert denied is not None


# ==============================================================================
# 4. US-21: GET /reports/debt (JSON, XLSX, PDF & Period Filtering)
# ==============================================================================

class TestDebtReportUS21:
    def test_rbac_and_validation(
        self,
        client,
        receipt_debt_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        assert client.get("/api/v1/reports/debt").status_code == 401
        assert client.get("/api/v1/reports/debt", headers=treasurer_headers).status_code == 403
        assert client.get("/api/v1/reports/debt", headers=receipt_debt_env["res1_headers"]).status_code == 403
        assert client.get("/api/v1/reports/debt", headers=admin_headers).status_code == 200
        assert client.get("/api/v1/reports/debt", headers=accountant_headers).status_code == 200

        r_bad_fmt = client.get("/api/v1/reports/debt", params={"format": "csv"}, headers=admin_headers)
        assert r_bad_fmt.status_code == 400 and r_bad_fmt.json()["code"] == "VALIDATION_ERROR"

        r_unknown_bp = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": 99999999},
            headers=admin_headers,
        )
        assert r_unknown_bp.status_code == 200
        assert r_unknown_bp.json() == {"rows": [], "total_debt": 0}

    def test_json_accuracy_sorting_period_filter_live_sync_and_zero_n_plus_one(
        self,
        client,
        db_session,
        receipt_debt_env,
        admin_headers,
        accountant_headers,
        treasurer_headers,
    ):
        bp_jan_id = receipt_debt_env["bp_jan_id"]
        bp_feb_id = receipt_debt_env["bp_feb_id"]
        hh1_id = receipt_debt_env["hh1_id"]
        hh2_id = receipt_debt_env["hh2_id"]
        hh3_id = receipt_debt_env["hh3_id"]

        # Seed 6 extra debtor households in bp_jan to verify Zero N+1 scaling
        for idx in range(1, 7):
            apt = Apartment(code=f"RPT2021-E{idx}", floor=2, area_m2=Decimal("60"), status="ACTIVE")
            hh = Household(household_code=f"HH-RPT2021-E{idx}", status="ACTIVE")
            db_session.add_all([apt, hh])
            db_session.flush()
            receipt_debt_env["extra_apt_ids"].append(apt.id)
            receipt_debt_env["extra_hh_ids"].append(hh.id)
            db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2031, 1, 1)))
            db_session.add(
                Resident(
                    household_id=hh.id,
                    full_name=f"Chủ Hộ Extra {idx}",
                    date_of_birth=date(1987, 1, 1),
                    gender="NAM",
                    is_head=True,
                    residence_status="THUONG_TRU",
                    is_deleted=False,
                )
            )
            amt = Decimal(idx * 50000)
            inv = Invoice(
                billing_period_id=bp_jan_id,
                household_id=hh.id,
                apartment_id=apt.id,
                apartment_area=Decimal("60"),
                fee_amount=amt,
                total_due=amt,
                paid_amount=Decimal("0"),
                status="UNPAID",
            )
            db_session.add(inv)
            db_session.flush()
            db_session.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    fee_type_id=receipt_debt_env["ft_mgmt_id"],
                    quantity=Decimal("1"),
                    unit_price=amt,
                    gross_amount=amt,
                    discount_amount=Decimal("0"),
                    net_amount=amt,
                    paid_amount=Decimal("0"),
                )
            )
        db_session.commit()

        # Filter to bp_feb (only HH1 owes 300k, 1 period; HH2 & HH3 paid Feb/no debt)
        r_feb = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": bp_feb_id},
            headers=accountant_headers,
        )
        assert r_feb.status_code == 200
        feb = r_feb.json()
        assert feb["total_debt"] == 300000
        assert len(feb["rows"]) == 1
        assert feb["rows"][0]["household_id"] == hh1_id
        assert feb["rows"][0]["apartment_code"] == "RPT2021-A1"
        assert feb["rows"][0]["head_name"] == "Nguyễn Hoàng Nam"
        assert feb["rows"][0]["unpaid_periods"] == 1

        # All-periods query on our seeded households + Zero N+1 audit
        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r_all = client.get("/api/v1/reports/debt", headers=admin_headers)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)

        assert r_all.status_code == 200
        assert len(queries) <= 6, f"N+1 detected on GET /reports/debt: {len(queries)} queries"
        all_data = r_all.json()
        rows_by_hh = {r["household_id"]: r for r in all_data["rows"]}
        assert hh1_id in rows_by_hh and rows_by_hh[hh1_id]["total_debt"] == 700000 and rows_by_hh[hh1_id]["unpaid_periods"] == 2
        assert hh2_id in rows_by_hh and rows_by_hh[hh2_id]["total_debt"] == 200000 and rows_by_hh[hh2_id]["unpaid_periods"] == 1
        assert hh3_id not in rows_by_hh

        # Verify strictly descending sort by total_debt
        debts = [r["total_debt"] for r in all_data["rows"]]
        assert debts == sorted(debts, reverse=True)
        assert all_data["total_debt"] == sum(debts)

        # Live sync: pay HH2's 200k -> HH2 removed from bp_jan report; cancel -> HH2 reappears
        p = client.post(
            "/api/v1/payments",
            json={"household_id": hh2_id, "amount": 200000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        jan_after_pay = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": bp_jan_id},
            headers=admin_headers,
        ).json()
        assert all(r["household_id"] != hh2_id for r in jan_after_pay["rows"])

        assert client.post(
            f"/api/v1/payments/{p['id']}/cancel",
            json={"cancel_reason": "Hủy thử kiểm tra đồng bộ báo cáo nợ"},
            headers=accountant_headers,
        ).status_code == 200
        jan_after_cancel = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": bp_jan_id},
            headers=admin_headers,
        ).json()
        assert any(r["household_id"] == hh2_id and r["total_debt"] == 200000 for r in jan_after_cancel["rows"])

    def test_xlsx_and_pdf_exports_and_root_alias(
        self,
        client,
        receipt_debt_env,
        admin_headers,
        accountant_headers,
    ):
        bp_feb_id = receipt_debt_env["bp_feb_id"]

        # XLSX export filtered to Feb (1 debtor: RPT2021-A1, 300k)
        r_xlsx = client.get(
            "/api/v1/reports/debt",
            params={"format": "xlsx", "billing_period_id": bp_feb_id},
            headers=admin_headers,
        )
        assert r_xlsx.status_code == 200
        assert "spreadsheetml.sheet" in r_xlsx.headers["content-type"]
        assert "bao-cao-cong-no-ky-2032-02.xlsx" in r_xlsx.headers["content-disposition"]

        wb = load_workbook(io.BytesIO(r_xlsx.content))
        ws = wb.active
        assert ws.title == "BaoCaoCongNo"
        assert ws.cell(row=5, column=2).value == "RPT2021-A1"
        assert ws.cell(row=5, column=7).value == 300000
        assert ws.cell(row=6, column=7).value == 300000

        # PDF export filtered to Feb
        r_pdf = client.get(
            "/api/v1/reports/debt",
            params={"format": "pdf", "billing_period_id": bp_feb_id},
            headers=accountant_headers,
        )
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert "bao-cao-cong-no-ky-2032-02.pdf" in r_pdf.headers["content-disposition"]
        assert r_pdf.content.startswith(b"%PDF-") and b"%%EOF" in r_pdf.content[-64:]
        assert b"rows=1 | total_debt=300000" in r_pdf.content

        # Empty PDF export (nonexistent period filter)
        r_empty_pdf = client.get(
            "/api/v1/reports/debt",
            params={"format": "pdf", "billing_period_id": 99999999},
            headers=admin_headers,
        )
        assert r_empty_pdf.status_code == 200
        assert r_empty_pdf.content.startswith(b"%PDF-")
        assert b"rows=0 | total_debt=0" in r_empty_pdf.content

        # Root alias without /api/v1
        assert client.get("/reports/debt", params={"billing_period_id": bp_feb_id}, headers=admin_headers).status_code == 200

    def test_credit_settled_invoice_excluded_and_pdf_total_label_in_col0(
        self,
        client,
        db_session,
        receipt_debt_env,
        admin_headers,
        treasurer_headers,
        monkeypatch,
    ):
        """BE-01 & BE-04: Hóa đơn tất toán bằng credit_applied bị loại khỏi báo cáo nợ và nhãn tổng PDF đặt tại cột 0."""
        hh2_id = receipt_debt_env["hh2_id"]
        bp_jan_id = receipt_debt_env["bp_jan_id"]

        # Giả lập hóa đơn kỳ 01 của HH2 (200k) đã được khấu trừ hết bằng credit_applied
        inv2 = db_session.scalar(
            select(Invoice).where(Invoice.household_id == hh2_id, Invoice.billing_period_id == bp_jan_id)
        )
        inv2.credit_applied = Decimal("200000")
        inv2.total_due = Decimal("0")
        inv2.status = "PAID"
        db_session.commit()

        r_debt = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": bp_jan_id},
            headers=admin_headers,
        )
        assert r_debt.status_code == 200
        assert all(r["household_id"] != hh2_id for r in r_debt.json()["rows"])

        # Kiểm tra cột 0 hàng tổng cộng của ReportLab Table ở cả debt_report.py và receipt_pdf.py
        from app.services import debt_report as dr_mod
        from app.services import receipt_pdf as rp_mod

        captured_tables = []
        orig_dr_table = dr_mod.Table
        orig_rp_table = rp_mod.Table

        def _capture_dr_table(data, *args, **kwargs):
            captured_tables.append(("debt_report", data))
            return orig_dr_table(data, *args, **kwargs)

        def _capture_rp_table(data, *args, **kwargs):
            captured_tables.append(("receipt_pdf", data))
            return orig_rp_table(data, *args, **kwargs)

        monkeypatch.setattr(dr_mod, "Table", _capture_dr_table)
        monkeypatch.setattr(rp_mod, "Table", _capture_rp_table)

        r_pdf_debt = client.get(
            "/api/v1/reports/debt",
            params={"format": "pdf", "billing_period_id": bp_jan_id},
            headers=admin_headers,
        )
        assert r_pdf_debt.status_code == 200

        p = client.post(
            "/api/v1/payments",
            json={"household_id": receipt_debt_env["hh1_id"], "amount": 100000, "method": "CASH"},
            headers=_with_idem(treasurer_headers),
        ).json()
        r_pdf_rcpt = client.get(f"/api/v1/payments/{p['id']}/receipt", headers=treasurer_headers)
        assert r_pdf_rcpt.status_code == 200

        dr_last_row = [data[-1] for tag, data in captured_tables if tag == "debt_report"][-1]
        assert "TỔNG CỘNG" in dr_last_row[0].text

        rp_item_tables = [data[-1] for tag, data in captured_tables if tag == "receipt_pdf" and hasattr(data[-1][0], "text")]
        assert any("TỔNG SỐ TIỀN ĐÃ THU" in row[0].text for row in rp_item_tables)
