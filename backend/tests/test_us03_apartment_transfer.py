"""
Kiểm thử US-03: Chuyển nhượng căn hộ 1 bước nguyên tử (`HouseholdTransferRequest`, CR-BE-04).
RBAC 5 vai trò được kiểm chứng ở test_rbac_security_matrix.py.
"""

from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import select

from app.core.security import get_password_hash
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.fee import FeeType, ServiceProvider
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User
from app.models.utility import UtilitySubscription


def _seed_transfer_source(db_session, suffix: str = "1", debt: int = 0, credit: int = 0):
    apt = Apartment(code=f"APT-{suffix}", address=f"Tầng 5, {suffix}", floor=5, area_m2=80.0, status="ACTIVE")
    hh = Household(household_code=f"HO-OLD-{suffix}", contact_phone="0901000111", status="ACTIVE")
    db_session.add_all([apt, hh])
    db_session.flush()

    occ = ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2026, 1, 1))
    cccd_tail = f"{abs(hash(suffix)) % 1000000:06d}"
    head = Resident(
        household_id=hh.id, full_name="Chủ Cũ", date_of_birth=date(1980, 1, 1),
        gender="NAM", cccd=f"001080{cccd_tail}", permanent_address="Hà Nội",
        relationship_to_head="CHỦ HỘ", is_head=True, residence_status="THUONG_TRU",
    )
    res_role = db_session.scalar(select(Role).where(Role.code == "RESIDENT"))
    old_user = User(
        username=f"old_{suffix.lower()}", password_hash=get_password_hash("OldPass123!"),
        full_name="Chủ Cũ", role_id=res_role.id, household_id=hh.id, is_active=True, must_change_password=False,
    )
    db_session.add_all([occ, head, old_user])

    if debt > 0:
        bp = BillingPeriod(period_month=date(2026, 10, 1), name=f"Kỳ 10/26-{suffix}", cycle="MONTHLY", due_date=date(2026, 10, 20), status="OPEN")
        fee_m = FeeType(code=f"M_TR_{suffix}", name=f"Phí QL TR {suffix}", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m2", is_pass_through=False, is_mandatory=True, status="ACTIVE")
        db_session.add_all([bp, fee_m])
        db_session.flush()
        inv = Invoice(
            billing_period_id=bp.id, household_id=hh.id, apartment_id=apt.id,
            apartment_area=Decimal("80"), fee_amount=Decimal(debt), discount_amount=Decimal("0"),
            previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal(debt),
            paid_amount=Decimal("0"), status="UNPAID",
        )
        db_session.add(inv)
        db_session.flush()
        db_session.add(InvoiceItem(
            invoice_id=inv.id, fee_type_id=fee_m.id, quantity=Decimal("80"), unit_price=Decimal(debt // 80),
            gross_amount=Decimal(debt), discount_amount=Decimal("0"), net_amount=Decimal(debt),
            credit_applied=Decimal("0"), paid_amount=Decimal("0"),
        ))
    if credit > 0:
        db_session.add(HouseholdCreditLedger(household_id=hh.id, entry_type="OVERPAYMENT", amount=Decimal(credit), note="Credit cũ"))

    db_session.commit()
    return apt, hh, occ, head, old_user


class TestApartmentTransferOneStepUS03:
    """Chuyển nhượng căn hộ nguyên tử 1 bước (`POST /households/{id}/transfer`)."""

    def test_transfer_blocks_unsettled_debt_and_unsettled_credit_and_invalid_date(self, client, db_session, auth_headers_bqt):
        _, hh_debt, *_ = _seed_transfer_source(db_session, suffix="DBT1", debt=250000)
        _, hh_cred, *_ = _seed_transfer_source(db_session, suffix="CRD1", credit=50000)

        def _req(code: str, cccd: str, eff: str = "2026-11-05"):
            return {
                "new_household": {
                    "household_code": code,
                    "contact_phone": "0987654321",
                    "head": {"full_name": "Chủ Mới", "date_of_birth": "1992-05-05", "gender": "NU", "cccd": cccd, "permanent_address": "Hà Nội"},
                },
                "effective_date": eff,
                "reason": "Bán căn hộ",
            }

        # 1. Nợ bắt buộc > 0 -> 409 DEBT_NOT_SETTLED
        r_debt = client.post(f"/api/v1/households/{hh_debt.id}/transfer", json=_req("HO-NEW-D", "001092000111"), headers=auth_headers_bqt)
        assert r_debt.status_code == 409
        assert r_debt.json()["code"] == "DEBT_NOT_SETTLED"

        # 2. Credit balance > 0 -> 409 DEBT_NOT_SETTLED
        r_cred = client.post(f"/api/v1/households/{hh_cred.id}/transfer", json=_req("HO-NEW-C", "001092000222"), headers=auth_headers_bqt)
        assert r_cred.status_code == 409
        assert r_cred.json()["code"] == "DEBT_NOT_SETTLED"

        # 3. Ngày hiệu lực trước start_date của hộ cũ -> 400 VALIDATION_ERROR
        _, hh_ok, *_ = _seed_transfer_source(db_session, suffix="DT01")
        r_date = client.post(f"/api/v1/households/{hh_ok.id}/transfer", json=_req("HO-NEW-BAD", "001092000333", eff="2025-12-31"), headers=auth_headers_bqt)
        assert r_date.status_code == 400

    def test_transfer_one_step_happy_path_closes_old_opens_new_and_logs_audit(self, client, db_session, auth_headers_bqt):
        apt, hh, occ, head, old_user = _seed_transfer_source(db_session, suffix="OK01")
        prov = ServiceProvider(name="FPT", service_type="INTERNET", is_active=True)
        fee = FeeType(code="FPT_T", name="FPT T", fee_group="UTILITY", calc_method="PER_HOUSEHOLD", unit_label="tháng", is_pass_through=True, is_mandatory=True, status="ACTIVE")
        db_session.add_all([prov, fee])
        db_session.flush()
        sub = UtilitySubscription(household_id=hh.id, provider_id=prov.id, fee_type_id=fee.id, monthly_fee=Decimal("180000"), effective_from=date(2026, 1, 1), status="ACTIVE")
        db_session.add(sub)
        db_session.commit()

        payload = {
            "new_household": {
                "household_code": "HO-NEW-OK01",
                "contact_phone": "0912000999",
                "contact_email": "newowner@bluemoon.vn",
                "head": {
                    "full_name": "Nguyễn Thị Chủ Mới",
                    "date_of_birth": "1991-07-15",
                    "gender": "NU",
                    "cccd": "001091888777",
                    "permanent_address": "TP.HCM",
                },
            },
            "effective_date": "2026-11-01",
            "reason": "Chuyển nhượng hợp đồng công chứng số 102",
        }
        res = client.post(f"/api/v1/households/{hh.id}/transfer", json=payload, headers=auth_headers_bqt)
        assert res.status_code == 200
        created = res.json()
        assert created["household_code"] == "HO-NEW-OK01"
        assert created["apartment_id"] == apt.id
        assert created["resident_account"]["username"]
        assert created["resident_account"]["temporary_password"]
        new_u = db_session.scalar(select(User).where(User.username == created["resident_account"]["username"]))
        assert new_u is not None and new_u.must_change_password is True

        db_session.expire_all()
        assert db_session.get(Household, hh.id).status == "INACTIVE"
        assert db_session.get(User, old_user.id).is_active is False
        assert db_session.get(UtilitySubscription, sub.id).status == "INACTIVE"
        assert db_session.get(ApartmentOccupancy, occ.id).end_date == date(2026, 11, 1)
        assert db_session.get(Apartment, apt.id).status == "ACTIVE"

        new_occ = db_session.scalar(select(ApartmentOccupancy).where(ApartmentOccupancy.household_id == created["id"]))
        assert new_occ is not None
        assert new_occ.start_date == date(2026, 11, 1)
        assert new_occ.end_date is None

        # Bảo toàn nhân khẩu cũ & AuditLog
        assert db_session.get(Resident, head.id).household_id == hh.id
        assert db_session.scalar(select(AuditLog).where(AuditLog.action == "TRANSFER_APARTMENT", AuditLog.entity_id == str(hh.id))) is not None

        # Không thể chuyển nhượng hộ cũ lần nữa (đã INACTIVE)
        res_repeat = client.post(
            f"/api/v1/households/{hh.id}/transfer",
            json={**payload, "new_household": {**payload["new_household"], "household_code": "HO-REP", "head": {**payload["new_household"]["head"], "cccd": "001091888778"}}},
            headers=auth_headers_bqt,
        )
        assert res_repeat.status_code == 409
        assert res_repeat.json()["code"] == "HOUSEHOLD_INACTIVE"

    def test_transfer_rolls_back_atomically_on_duplicate_cccd(self, client, db_session, auth_headers_bqt):
        _, hh, occ, head, _ = _seed_transfer_source(db_session, suffix="RB01")
        payload = {
            "new_household": {
                "household_code": "HO-RB-FAIL",
                "contact_phone": "0912333444",
                "head": {"full_name": "Trùng CCCD", "date_of_birth": "1991-01-01", "gender": "NAM", "cccd": head.cccd, "permanent_address": "Hà Nội"},
            },
            "effective_date": "2026-11-05",
        }
        res = client.post(f"/api/v1/households/{hh.id}/transfer", json=payload, headers=auth_headers_bqt)
        assert res.status_code == 409
        assert res.json()["code"] == "DUPLICATE_CCCD"

        db_session.expire_all()
        assert db_session.get(Household, hh.id).status == "ACTIVE"
        assert db_session.get(ApartmentOccupancy, occ.id).end_date is None
        assert db_session.scalar(select(Household).where(Household.household_code == "HO-RB-FAIL")) is None
