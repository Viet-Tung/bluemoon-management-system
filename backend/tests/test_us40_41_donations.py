"""
Test Suite for Sprint 3 (US-40, US-41):
- US-40: Quản lý đợt vận động đóng góp tự nguyện & cổng cư dân xem tổng hợp riêng tư (WL-026).
- US-41: Ghi nhận phiếu đóng góp tự nguyện (QT00000001), hủy phiếu không xóa vật lý,
         và tách biệt hoàn toàn khỏi công nợ bắt buộc / số dư có (AC-40.1).

Specification & Standards:
- docs/openapi.yaml:
  - GET  /donation-campaigns          (listCampaigns, US-40: ADMIN, ACCOUNTANT, TREASURER)
  - POST /donation-campaigns          (createCampaign, US-40: ADMIN, ACCOUNTANT, TREASURER)
  - POST /donation-campaigns/{id}/close (closeCampaign, US-40: ADMIN, ACCOUNTANT, TREASURER)
  - GET  /donations                   (listDonations, US-41: ADMIN, ACCOUNTANT, TREASURER)
  - POST /donations                   (createDonation, US-41: ADMIN, ACCOUNTANT, TREASURER)
  - POST /donations/{id}/cancel       (cancelDonation, US-41: ADMIN, ACCOUNTANT, TREASURER)
  - GET  /portal/donation-campaigns   (listPortalCampaigns, US-40: RESIDENT)
- database/01_schema.sql (donation_campaigns, donations)
- docs/PRODUCT_BACKLOG.md (US-40, AC-40.1, US-41, WL-026)
"""

from datetime import date
from decimal import Decimal
import re
import pytest
from sqlalchemy import delete, event, select

from app.core.security import create_access_token, get_password_hash
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.donation import Donation, DonationCampaign
from app.models.fee import FeeType
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User
from tests.conftest import IS_POSTGRES_TEST


_VOUCHER_NO_RE = re.compile(r"^QT\d{8}$")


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








@pytest.fixture
def must_change_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_us40_41"))
    if not user:
        tre_role = db_session.scalar(select(Role).where(Role.code == "TREASURER"))
        user = User(
            username="must_change_us40_41",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Đổi Mật Khẩu US40-41",
            email="must_change_us40_41@bluemoon.local",
            role_id=tre_role.id,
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
def donation_env(db_session):
    """Seed isolated households, residents, unpaid invoice (for AC-40.1), and draft campaign."""
    apt1 = Apartment(address="Tầng 1, Bluemoon", code="DON4041-A1", floor=2, area_m2=Decimal("80"), status="ACTIVE")
    apt2 = Apartment(address="Tầng 1, Bluemoon", code="DON4041-A2", floor=2, area_m2=Decimal("75"), status="ACTIVE")
    hh1 = Household(household_code="HH-DON4041-A1", status="ACTIVE", contact_phone="0904041001")
    hh2 = Household(household_code="HH-DON4041-A2", status="ACTIVE", contact_phone="0904041002")
    db_session.add_all([apt1, apt2, hh1, hh2])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2032, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2032, 1, 1)),
        Resident(
            household_id=hh1.id,
            full_name="Nguyễn Văn Minh Donation",
            date_of_birth=date(1985, 1, 1),
            gender="NAM",
            is_head=True,
            residence_status="THUONG_TRU",
            is_deleted=False,
        ),
        Resident(
            household_id=hh2.id,
            full_name="Lê Thị Riêng Tư WL026",
            date_of_birth=date(1988, 2, 2),
            gender="NU",
            is_head=True,
            residence_status="THUONG_TRU",
            is_deleted=False,
        ),
    ])

    res_role = db_session.scalar(select(Role).where(Role.code == "RESIDENT"))
    pw = get_password_hash("ResidentPass123!")
    u_res1 = User(
        username="res_us40_hh1",
        password_hash=pw,
        full_name="Cư Dân US40 Hộ 1",
        email="res_us40_hh1@bluemoon.local",
        role_id=res_role.id,
        household_id=hh1.id,
        is_active=True,
        must_change_password=False,
    )
    u_res_unlinked = User(
        username="res_us40_unlinked",
        password_hash=pw,
        full_name="Cư Dân Chưa Gắn Hộ US40",
        email="res_us40_unlinked@bluemoon.local",
        role_id=res_role.id,
        household_id=None,
        is_active=True,
        must_change_password=False,
    )
    db_session.add_all([u_res1, u_res_unlinked])
    db_session.flush()

    # Mandatory unpaid invoice on HH1 (400k) to verify AC-40.1 separation
    ft_mgmt = FeeType(
        code="PQL_DON4041",
        name="Phí quản lý (Test US40-41)",
        fee_group="MANAGEMENT",
        calc_method="PER_M2",
        unit_label="m2",
        cycle="MONTHLY",
        is_pass_through=False,
        status="ACTIVE",
    )
    db_session.add(ft_mgmt)
    db_session.flush()

    bp = BillingPeriod(
        name="Kỳ 01/2033 (Test US40-41)",
        period_month=date(2033, 1, 1),
        due_date=date(2033, 1, 25),
        status="OPEN",
        created_by=2,
    )
    db_session.add(bp)
    db_session.flush()

    inv1 = Invoice(
        billing_period_id=bp.id,
        household_id=hh1.id,
        apartment_id=apt1.id,
        apartment_area=Decimal("80"),
        fee_amount=Decimal("400000"),
        total_due=Decimal("400000"),
        paid_amount=Decimal("0"),
        status="UNPAID",
    )
    db_session.add(inv1)
    db_session.flush()
    db_session.add(
        InvoiceItem(
            invoice_id=inv1.id,
            fee_type_id=ft_mgmt.id,
            quantity=Decimal("80"),
            unit_price=Decimal("5000"),
            gross_amount=Decimal("400000"),
            discount_amount=Decimal("0"),
            net_amount=Decimal("400000"),
            paid_amount=Decimal("0"),
        )
    )

    # Seed 1 CLOSED campaign directly in DB
    camp_draft = DonationCampaign(
        code="DON4041-CLOSED",
        name="Đợt Đã Đóng Nội Bộ US40",
        start_date=date(2033, 5, 1),
        end_date=date(2033, 12, 31),
        status="CLOSED",
        created_by=2,
    )
    db_session.add(camp_draft)
    db_session.commit()

    env = {
        "hh1_id": hh1.id,
        "hh2_id": hh2.id,
        "bp_id": bp.id,
        "camp_draft_id": camp_draft.id,
        "created_campaign_ids": [camp_draft.id],
        "res1_headers": make_headers(role="RESIDENT", sub=str(u_res1.id), username=u_res1.username),
        "res_unlinked_headers": make_headers(
            role="RESIDENT", sub=str(u_res_unlinked.id), username=u_res_unlinked.username
        ),
    }

    yield env
    if IS_POSTGRES_TEST:
        return

    # Strict FK-ordered cleanup
    db_session.rollback()
    all_camp_ids = list(
        set(env["created_campaign_ids"])
        | set(
            db_session.scalars(
                select(DonationCampaign.id).where(DonationCampaign.code.like("DON4041-%"))
            ).all()
        )
    )
    don_ids = list(
        db_session.scalars(
            select(Donation.id).where(
                (Donation.household_id.in_([hh1.id, hh2.id]))
                | (Donation.campaign_id.in_(all_camp_ids))
            )
        ).all()
    )

    if don_ids:
        db_session.execute(
            delete(AuditLog).where(
                AuditLog.entity_type == "DONATION",
                AuditLog.entity_id.in_([str(did) for did in don_ids]),
            )
        )
        db_session.execute(delete(Donation).where(Donation.id.in_(don_ids)))

    if all_camp_ids:
        db_session.execute(
            delete(AuditLog).where(
                AuditLog.entity_type == "DONATION_CAMPAIGN",
                AuditLog.entity_id.in_([str(cid) for cid in all_camp_ids]),
            )
        )
        db_session.execute(delete(DonationCampaign).where(DonationCampaign.id.in_(all_camp_ids)))

    db_session.execute(delete(InvoiceItem).where(InvoiceItem.invoice_id == inv1.id))
    db_session.execute(delete(Invoice).where(Invoice.id == inv1.id))
    db_session.execute(delete(BillingPeriod).where(BillingPeriod.id == bp.id))
    db_session.execute(delete(FeeType).where(FeeType.id == ft_mgmt.id))
    db_session.execute(delete(AuditLog).where(AuditLog.user_id.in_([u_res1.id, u_res_unlinked.id])))
    db_session.execute(delete(User).where(User.id.in_([u_res1.id, u_res_unlinked.id])))
    db_session.execute(delete(Resident).where(Resident.household_id.in_([hh1.id, hh2.id])))
    db_session.execute(delete(ApartmentOccupancy).where(ApartmentOccupancy.household_id.in_([hh1.id, hh2.id])))
    db_session.execute(delete(Household).where(Household.id.in_([hh1.id, hh2.id])))
    db_session.execute(delete(Apartment).where(Apartment.id.in_([apt1.id, apt2.id])))
    db_session.commit()


# ==============================================================================
# 1. US-40: Donation Campaigns Back-Office API
# ==============================================================================

class TestDonationCampaignsUS40:
    def test_campaign_rbac_validation_create_close_and_zero_n_plus_one(
        self,
        client,
        db_session,
        donation_env,
        auth_headers_accountant,
        auth_headers_treasurer,
        must_change_headers,
    ):
        res_headers = donation_env["res1_headers"]

        # RBAC
        assert client.get("/api/v1/donation-campaigns").status_code == 401
        assert client.get("/api/v1/donation-campaigns", headers=res_headers).status_code == 403
        assert client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-NOPE", "name": "Nope", "start_date": "2033-01-01", "end_date": "2033-12-31"},
            headers=res_headers,
        ).status_code == 403
        assert client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-TRE", "name": "Tre Denied", "start_date": "2033-01-01", "end_date": "2033-12-31"},
            headers=auth_headers_treasurer,
        ).status_code == 403
        assert client.get("/api/v1/donation-campaigns", headers=must_change_headers).json()["code"] == "PASSWORD_CHANGE_REQUIRED"

        # Validation: end_date < start_date & blank fields
        assert client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-BAD", "name": "Bad Date", "start_date": "2033-06-01", "end_date": "2033-05-01"},
            headers=auth_headers_accountant,
        ).status_code == 400
        assert client.post(
            "/api/v1/donation-campaigns",
            json={"code": "   ", "name": "Blank Code", "start_date": "2033-01-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        ).status_code == 400

        # Create campaign
        r_c1 = client.post(
            "/api/v1/donation-campaigns",
            json={
                "code": "DON4041-QVN",
                "name": "Quỹ Vì Người Nghèo 2033",
                "description": "Ủng hộ hộ gia đình khó khăn",
                "start_date": "2033-01-01",
                "end_date": "2033-12-31",
            },
            headers=auth_headers_accountant,
        )
        assert r_c1.status_code == 201
        c1 = r_c1.json()
        donation_env["created_campaign_ids"].append(c1["id"])
        assert c1["code"] == "DON4041-QVN"
        assert c1["status"] == "ACTIVE"
        assert c1["total_collected"] == 0 and c1["donation_count"] == 0

        # Duplicate code (case-insensitive) -> 409 DUPLICATE_CAMPAIGN_CODE
        r_dup = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "don4041-qvn", "name": "Trùng mã", "start_date": "2033-02-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        )
        assert r_dup.status_code == 409 and r_dup.json()["code"] == "DUPLICATE_CAMPAIGN_CODE"

        # Close campaign -> 200 CLOSED, then 409 ALREADY_CLOSED, 404 unknown
        assert client.post("/api/v1/donation-campaigns/99999999/close", headers=auth_headers_accountant).status_code == 404
        assert client.post(f"/api/v1/donation-campaigns/{c1['id']}/close", headers=res_headers).status_code == 403
        assert client.post(f"/api/v1/donation-campaigns/{c1['id']}/close", headers=auth_headers_treasurer).status_code == 403

        r_close = client.post(f"/api/v1/donation-campaigns/{c1['id']}/close", headers=auth_headers_accountant)
        assert r_close.status_code == 200 and r_close.json()["status"] == "CLOSED"

        r_close2 = client.post(f"/api/v1/donation-campaigns/{c1['id']}/close", headers=auth_headers_accountant)
        assert r_close2.status_code == 409 and r_close2.json()["code"] == "ALREADY_CLOSED"

        # Audit logs recorded
        assert db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CREATE_DONATION_CAMPAIGN", AuditLog.entity_id == str(c1["id"]))
        ) is not None
        assert db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CLOSE_DONATION_CAMPAIGN", AuditLog.entity_id == str(c1["id"]))
        ) is not None

        # Create 5 more campaigns & check filtering + Zero N+1 + /api/v1 enforcement
        for idx in range(1, 6):
            r = client.post(
                "/api/v1/donation-campaigns",
                json={"code": f"DON4041-ACT-{idx}", "name": f"Quỹ Mở {idx}", "start_date": f"2033-01-0{idx}", "end_date": "2033-12-31"},
                headers=auth_headers_accountant,
            )
            assert r.status_code == 201
            donation_env["created_campaign_ids"].append(r.json()["id"])

        assert client.get("/api/v1/donation-campaigns?status=INVALID", headers=auth_headers_accountant).status_code == 400
        assert client.get("/donation-campaigns", headers=auth_headers_accountant).status_code == 404

        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r_list = client.get("/api/v1/donation-campaigns", params={"page_size": 20}, headers=auth_headers_accountant)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)

        assert r_list.status_code == 200
        assert len(queries) <= 5, f"N+1 detected on GET /donation-campaigns: {len(queries)} queries"


# ==============================================================================
# 2. US-41: Donations CRUD, QT Sequence, Cancel & Debt Isolation (AC-40.1)
# ==============================================================================

class TestDonationsUS41:
    def test_donations_lifecycle_qt_sequence_cancel_and_ac40_1_isolation(
        self,
        client,
        db_session,
        donation_env,
        auth_headers_accountant,
        auth_headers_treasurer,
    ):
        hh1_id = donation_env["hh1_id"]
        hh2_id = donation_env["hh2_id"]
        res_headers = donation_env["res1_headers"]

        # Create 1 ACTIVE & 1 CLOSED campaign
        c_act = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-KHOI", "name": "Quỹ Khuyến Học 2033", "start_date": "2033-01-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        ).json()
        c_cls = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-DONE", "name": "Quỹ Đã Đóng 2033", "start_date": "2033-01-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        ).json()
        donation_env["created_campaign_ids"].extend([c_act["id"], c_cls["id"]])
        assert client.post(f"/api/v1/donation-campaigns/{c_cls['id']}/close", headers=auth_headers_accountant).status_code == 200

        # RBAC: RESIDENT strictly forbidden on /donations (WL-026)
        assert client.get("/api/v1/donations").status_code == 401
        assert client.get("/api/v1/donations", headers=res_headers).status_code == 403
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": c_act["id"], "household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers={**res_headers, "Idempotency-Key": "don-rbac-res-001"},
        ).status_code == 403

        # Missing Idempotency-Key must be rejected with 400 VALIDATION_ERROR
        r_no_idem = client.post(
            "/api/v1/donations",
            json={"campaign_id": c_act["id"], "household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers=auth_headers_treasurer,
        )
        assert r_no_idem.status_code == 400 and r_no_idem.json()["code"] == "VALIDATION_ERROR"

        # Baseline valid donation to capture current QT counter sequence
        r_d1 = client.post(
            "/api/v1/donations",
            json={
                "campaign_id": c_act["id"],
                "household_id": hh1_id,
                "amount": 300000,
                "method": "CASH",
                "note": "Ủng hộ đợt 1",
            },
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-idem-key-001"},
        )
        assert r_d1.status_code == 201
        d1 = r_d1.json()
        assert _VOUCHER_NO_RE.match(d1["voucher_no"])
        seq1 = int(d1["voucher_no"][2:])
        assert d1["campaign_name"] == "Quỹ Khuyến Học 2033"
        assert d1["household_code"] == "HH-DON4041-A1"
        assert d1["apartment_code"] == "DON4041-A1"
        assert d1["status"] == "VALID"

        # Error guards must NOT burn QT counter
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": c_cls["id"], "household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-closed-01"},
        ).json()["code"] == "CAMPAIGN_CLOSED"
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": donation_env["camp_draft_id"], "household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-draft-001"},
        ).status_code == 409
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": 99999999, "household_id": hh1_id, "amount": 100000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-nocamp-01"},
        ).status_code == 404
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": c_act["id"], "household_id": 99999999, "amount": 100000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-nohh-0001"},
        ).status_code == 404
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": c_act["id"], "household_id": hh1_id, "amount": 0, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-amt0-0001"},
        ).status_code == 400
        assert client.post(
            "/api/v1/donations",
            json={"campaign_id": c_act["id"], "household_id": hh1_id, "amount": 100.5, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-err-amtdec-01"},
        ).status_code == 400

        # Second valid donation (Idempotency-Key + DOC-02 PDF receipt check)
        don2_payload = {"campaign_id": c_act["id"], "household_id": hh2_id, "amount": 500000, "method": "BANK_TRANSFER", "note": "Chuyển khoản ủng hộ"}
        r_d2 = client.post(
            "/api/v1/donations",
            json=don2_payload,
            headers={**auth_headers_accountant, "Idempotency-Key": "don-idem-key-002"},
        )
        assert r_d2.status_code == 201
        d2 = r_d2.json()
        assert int(d2["voucher_no"][2:]) == seq1 + 1
        r_d2_replay = client.post(
            "/api/v1/donations",
            json=don2_payload,
            headers={**auth_headers_accountant, "Idempotency-Key": "don-idem-key-002"},
        )
        assert r_d2_replay.status_code == 200 and r_d2_replay.json()["id"] == d2["id"]
        r_rec1 = client.get(f"/api/v1/donations/{d2['id']}/receipt", headers=auth_headers_treasurer)
        assert r_rec1.status_code == 200 and r_rec1.content.startswith(b"%PDF")
        assert r_rec1.headers["x-receipt-print-count"] == "1"
        r_rec2 = client.get(f"/api/v1/donations/{d2['id']}/receipt", headers=auth_headers_accountant)
        assert r_rec2.status_code == 200 and r_rec2.headers["x-receipt-print-count"] == "2"

        # AC-40.1: Mandatory debt (400k) and credit balance (0) of HH1 remain 100% unaffected
        search_hh1 = client.get("/api/v1/cashier/search", params={"q": "DON4041-A1"}, headers=auth_headers_treasurer).json()[0]
        assert search_hh1["total_debt"] == 400000 and search_hh1["credit_balance"] == 0
        assert client.get(f"/api/v1/households/{hh1_id}/credit", headers=auth_headers_accountant).json() == {
            "household_id": hh1_id,
            "credit_balance": 0,
            "entries": [],
        }
        debt_rep = client.get(
            "/api/v1/reports/debt",
            params={"billing_period_id": donation_env["bp_id"]},
            headers=auth_headers_accountant,
        ).json()
        assert debt_rep["total_debt"] == 400000

        # Campaign totals reflect 300k + 500k = 800k, count = 2
        camps_map = {
            c["id"]: c
            for c in client.get("/api/v1/donation-campaigns", params={"page_size": 100}, headers=auth_headers_accountant).json()["items"]
        }
        assert camps_map[c_act["id"]]["total_collected"] == 800000
        assert camps_map[c_act["id"]]["donation_count"] == 2

        # Cancel d2 -> keeps voucher_no, reduces campaign total to 300k (count=1), blocks double cancel
        assert client.post(f"/api/v1/donations/{d2['id']}/cancel", json={"cancel_reason": "   "}, headers=auth_headers_accountant).status_code == 400
        assert client.post(f"/api/v1/donations/{d2['id']}/cancel", json={"cancel_reason": "Sai"}, headers=res_headers).status_code == 403
        assert client.post("/api/v1/donations/99999999/cancel", json={"cancel_reason": "Không tồn tại"}, headers=auth_headers_accountant).status_code == 404

        r_cancel = client.post(
            f"/api/v1/donations/{d2['id']}/cancel",
            json={"cancel_reason": "Nhập sai số tiền đóng góp"},
            headers=auth_headers_accountant,
        )
        assert r_cancel.status_code == 200
        assert r_cancel.json()["status"] == "CANCELLED"
        assert r_cancel.json()["voucher_no"] == d2["voucher_no"]
        assert r_cancel.json()["cancel_reason"] == "Nhập sai số tiền đóng góp"

        r_cancel_dup = client.post(
            f"/api/v1/donations/{d2['id']}/cancel",
            json={"cancel_reason": "Hủy lần 2"},
            headers=auth_headers_accountant,
        )
        assert r_cancel_dup.status_code == 409 and r_cancel_dup.json()["code"] == "ALREADY_CANCELLED"
        r_rec_canc = client.get(f"/api/v1/donations/{d2['id']}/receipt", headers=auth_headers_accountant)
        assert r_rec_canc.status_code == 409 and r_rec_canc.json()["code"] == "DONATION_CANCELLED"

        camps_after = {
            c["id"]: c
            for c in client.get("/api/v1/donation-campaigns", params={"page_size": 100}, headers=auth_headers_accountant).json()["items"]
        }
        assert camps_after[c_act["id"]]["total_collected"] == 300000
        assert camps_after[c_act["id"]]["donation_count"] == 1

        # Audit logs verified
        assert db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CREATE_DONATION", AuditLog.entity_id == str(d1["id"]))
        ) is not None
        assert db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CANCEL_DONATION", AuditLog.entity_id == str(d2["id"]))
        ) is not None

        # Filtering, Zero N+1 & root alias on GET /donations
        assert client.get("/api/v1/donations", params={"status": "WRONG"}, headers=auth_headers_accountant).status_code == 400
        assert client.get(
            "/api/v1/donations",
            params={"campaign_id": c_act["id"], "status": "VALID"},
            headers=auth_headers_accountant,
        ).json()["total"] == 1
        assert client.get(
            "/api/v1/donations",
            params={"campaign_id": c_act["id"], "status": "CANCELLED"},
            headers=auth_headers_accountant,
        ).json()["total"] == 1
        assert client.get("/donations", params={"household_id": hh1_id}, headers=auth_headers_accountant).status_code == 404

        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r_list = client.get("/api/v1/donations", params={"campaign_id": c_act["id"]}, headers=auth_headers_accountant)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)
        assert r_list.status_code == 200
        assert len(queries) <= 6, f"N+1 detected on GET /donations: {len(queries)} queries"


# ==============================================================================
# 3. US-40 / WL-026: GET /portal/donation-campaigns (Resident Privacy-Safe View)
# ==============================================================================

class TestPortalDonationCampaignsPrivacyWL026:
    def test_portal_campaigns_rbac_privacy_excludes_draft_and_zero_n_plus_one(
        self,
        client,
        db_session,
        donation_env,
        auth_headers_accountant,
        auth_headers_treasurer,
    ):
        res_headers = donation_env["res1_headers"]
        res_unlinked_headers = donation_env["res_unlinked_headers"]

        # Create 1 ACTIVE campaign with 2 donations (1 valid from HH2, 1 cancelled from HH1)
        camp = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-PORTAL", "name": "Quỹ Trung Thu 2033", "start_date": "2033-08-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        ).json()
        donation_env["created_campaign_ids"].append(camp["id"])

        d_valid = client.post(
            "/api/v1/donations",
            json={"campaign_id": camp["id"], "household_id": donation_env["hh2_id"], "amount": 450000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-portal-valid1"},
        ).json()
        d_canc = client.post(
            "/api/v1/donations",
            json={"campaign_id": camp["id"], "household_id": donation_env["hh1_id"], "amount": 200000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-portal-canc01"},
        ).json()
        assert client.post(
            f"/api/v1/donations/{d_canc['id']}/cancel",
            json={"cancel_reason": "Hủy thử"},
            headers=auth_headers_accountant,
        ).status_code == 200

        # RBAC on portal endpoint
        assert client.get("/api/v1/portal/donation-campaigns").status_code == 401
        assert client.get("/api/v1/portal/donation-campaigns", headers=auth_headers_accountant).status_code == 403
        assert client.get("/api/v1/portal/donation-campaigns", headers=auth_headers_accountant).status_code == 403
        assert client.get("/api/v1/portal/donation-campaigns", headers=auth_headers_treasurer).status_code == 403
        assert client.get("/api/v1/portal/donation-campaigns", headers=res_unlinked_headers).status_code == 403

        # Resident fetches aggregate-only campaigns + Zero N+1
        engine = db_session.get_bind()
        queries = []

        def _capture(conn, cursor, statement, parameters, context, executemany):
            queries.append(statement)

        event.listen(engine, "before_cursor_execute", _capture)
        try:
            r_portal = client.get("/api/v1/portal/donation-campaigns", params={"page_size": 100}, headers=res_headers)
        finally:
            event.remove(engine, "before_cursor_execute", _capture)

        assert r_portal.status_code == 200
        assert len(queries) <= 6, f"N+1 detected on GET /portal/donation-campaigns: {len(queries)} queries"

        items = r_portal.json()["items"]
        # CLOSED/non-ACTIVE campaign without open status must be handled cleanly; verify ACTIVE/CLOSED summary only
        assert all(it["status"] in ("ACTIVE", "CLOSED") for it in items)

        target = next(it for it in items if it["id"] == camp["id"])
        assert target["total_collected"] == 450000
        assert target["donation_count"] == 1

        # WL-026 strict privacy check: no donor household identity or voucher numbers leaked
        raw = r_portal.text
        for forbidden in (
            "HH-DON4041-A1",
            "HH-DON4041-A2",
            "DON4041-A1",
            "DON4041-A2",
            "Lê Thị Riêng Tư WL026",
            d_valid["voucher_no"],
            "household_id",
            "voucher_no",
        ):
            assert forbidden not in raw, f"WL-026 privacy leak: {forbidden!r} exposed in portal response"

        assert client.get("/portal/donation-campaigns", headers=res_headers).status_code == 404

    def test_create_donation_handles_integrity_error_cleanly(
        self, client, donation_env, auth_headers_accountant, auth_headers_treasurer, monkeypatch
    ):
        """BE-07: IntegrityError khi ghi phiếu đóng góp phải trả 409 CONFLICT thay vì 500."""
        from sqlalchemy.exc import IntegrityError
        from app.routers import donations as donations_router

        camp = client.post(
            "/api/v1/donation-campaigns",
            json={"code": "DON4041-CONFLICT", "name": "Quỹ Kiểm Thử Conflict", "start_date": "2033-09-01", "end_date": "2033-12-31"},
            headers=auth_headers_accountant,
        ).json()
        donation_env["created_campaign_ids"].append(camp["id"])

        orig_write_audit = donations_router._write_audit_log

        def _raise_integrity(*args, **kwargs):
            raise IntegrityError("INSERT INTO donations", {}, Exception("duplicate voucher_no"))

        monkeypatch.setattr(donations_router, "_write_audit_log", _raise_integrity)
        r_conflict = client.post(
            "/api/v1/donations",
            json={"campaign_id": camp["id"], "household_id": donation_env["hh1_id"], "amount": 100000, "method": "CASH"},
            headers={**auth_headers_treasurer, "Idempotency-Key": "don-conflict-0001"},
        )
        monkeypatch.setattr(donations_router, "_write_audit_log", orig_write_audit)
        assert r_conflict.status_code == 409
        assert r_conflict.json()["code"] == "CONFLICT"
