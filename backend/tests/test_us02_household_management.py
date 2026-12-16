"""
Kiểm thử US-02: Quản lý Hộ gia đình, Đổi chủ hộ, Ngừng quản lý hộ, Credit & Events (Option A Streamlined).
RBAC 5 vai trò toàn cục được bao phủ bởi test_rbac_security_matrix.py.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
from sqlalchemy import select

from app.core.security import get_password_hash
from app.models.billing import BillingPeriod, HouseholdCreditLedger, Invoice, InvoiceItem
from app.models.fee import FeeExemption, FeeType, ServiceProvider
from app.models.portal import ProfileChangeRequest
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User
from app.models.utility import UtilitySubscription
from app.models.vehicle import Vehicle


def _seed_occupied_household(db_session, suffix: str = "01", debt: int = 0, credit: int = 0):
    apt = Apartment(code=f"A-{suffix}", address=f"Tầng 1, P.{suffix}", floor=1, area_m2=75.0, status="ACTIVE")
    hh = Household(household_code=f"HO-{suffix}", contact_phone="0901112233", status="ACTIVE")
    db_session.add_all([apt, hh])
    db_session.flush()

    db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2026, 1, 1)))
    suffix_digits = f"{sum(ord(c) * (idx + 1) for idx, c in enumerate(suffix)) % 10000:04d}"
    head = Resident(
        household_id=hh.id, full_name=f"Chủ Hộ {suffix}", date_of_birth=date(1985, 1, 1),
        gender="NAM", cccd=f"00108500{suffix_digits}", permanent_address="Hà Nội",
        relationship_to_head="CHỦ HỘ", is_head=True, residence_status="THUONG_TRU",
    )
    member = Resident(
        household_id=hh.id, full_name=f"Thành Viên {suffix}", date_of_birth=date(1990, 2, 2),
        gender="NU", cccd=f"00109000{suffix_digits}", permanent_address="Hà Nội",
        relationship_to_head="VỢ", is_head=False, residence_status="THUONG_TRU",
    )
    res_role = db_session.scalar(select(Role).where(Role.code == "RESIDENT"))
    res_user = User(
        username=f"ho_{suffix.lower()}", password_hash=get_password_hash("ResPass123!"),
        full_name=head.full_name, role_id=res_role.id, household_id=hh.id, is_active=True, must_change_password=False,
    )
    db_session.add_all([head, member, res_user])

    if debt > 0:
        bp = BillingPeriod(period_month=date(2026, 11, 1), name=f"Kỳ 11/26-{suffix}", cycle="MONTHLY", due_date=date(2026, 11, 20), status="OPEN")
        fee_m = FeeType(code=f"M_DC_{suffix}", name=f"Phí QL {suffix}", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m2", is_pass_through=False, is_mandatory=True, status="ACTIVE")
        db_session.add_all([bp, fee_m])
        db_session.flush()
        inv = Invoice(
            billing_period_id=bp.id, household_id=hh.id, apartment_id=apt.id,
            apartment_area=Decimal("75"), fee_amount=Decimal(debt), discount_amount=Decimal("0"),
            previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal(debt),
            paid_amount=Decimal("0"), status="UNPAID",
        )
        db_session.add(inv)
        db_session.flush()
        db_session.add(InvoiceItem(
            invoice_id=inv.id, fee_type_id=fee_m.id, quantity=Decimal("75"), unit_price=Decimal(debt // 75),
            gross_amount=Decimal(debt), discount_amount=Decimal("0"), net_amount=Decimal(debt),
            credit_applied=Decimal("0"), paid_amount=Decimal("0"),
        ))
    if credit > 0:
        db_session.add(HouseholdCreditLedger(household_id=hh.id, entry_type="OVERPAYMENT", amount=Decimal(credit), note="Nộp thừa"))

    db_session.commit()
    return apt, hh, head, member, res_user


class TestHouseholdUpdateAndHeadUS02:
    """Cập nhật hộ và đổi chủ hộ (`AC-02.2`, `D-06`, `D-12`)."""

    def test_patch_household_metadata_updates_and_logs(self, client, db_session, auth_headers_bqt):
        _, hh, *_ = _seed_occupied_household(db_session, suffix="PT01")
        res = client.patch(
            f"/api/v1/households/{hh.id}",
            json={"contact_phone": "0988777666", "contact_email": "new@bluemoon.vn", "note": "Cập nhật"},
            headers=auth_headers_bqt,
        )
        assert res.status_code == 200
        assert res.json()["contact_phone"] == "0988777666"
        assert res.json()["contact_email"] == "new@bluemoon.vn"

    def test_change_head_allowed_with_unpaid_debt_and_syncs_resident_user(self, client, db_session, auth_headers_bqt):
        _, hh, old_head, new_head, res_user = _seed_occupied_household(db_session, suffix="HD01", debt=500000, credit=50000)

        # AC-02.2: Không chặn đổi chủ hộ dù hộ đang có công nợ / credit
        res = client.put(
            f"/api/v1/households/{hh.id}/head",
            json={
                "new_head_resident_id": new_head.id,
                "effective_date": "2026-11-10",
                "reason": "Ủy quyền quản lý",
                "member_relationship_updates": [{"resident_id": old_head.id, "relationship_to_head": "CHỒNG"}],
            },
            headers=auth_headers_bqt,
        )
        assert res.status_code == 200
        assert res.json()["head_resident_id"] == new_head.id
        assert res.json()["head_name"] == new_head.full_name

        db_session.expire_all()
        assert db_session.get(Resident, new_head.id).is_head is True
        assert db_session.get(Resident, new_head.id).relationship_to_head == "CHỦ HỘ"
        assert db_session.get(Resident, old_head.id).is_head is False
        assert db_session.get(Resident, old_head.id).relationship_to_head == "CHỒNG"
        assert db_session.get(User, res_user.id).full_name == new_head.full_name
        assert db_session.scalar(select(AuditLog).where(AuditLog.action == "CHANGE_HEAD", AuditLog.entity_id == str(hh.id))) is not None

    def test_change_head_rejects_single_member_and_chu_ho_for_non_head(self, client, db_session, auth_headers_bqt):
        apt = Apartment(code="A-SINGLE", address="Tầng 1", floor=1, area_m2=60.0, status="ACTIVE")
        hh = Household(household_code="HO-SINGLE", status="ACTIVE")
        db_session.add_all([apt, hh])
        db_session.flush()
        solo = Resident(household_id=hh.id, full_name="Độc Thân", date_of_birth=date(1990, 1, 1), gender="NAM", cccd="001090009111", is_head=True, residence_status="THUONG_TRU")
        db_session.add(solo)
        db_session.commit()

        r_single = client.put(
            f"/api/v1/households/{hh.id}/head",
            json={"new_head_resident_id": solo.id, "effective_date": "2026-11-10"},
            headers=auth_headers_bqt,
        )
        assert r_single.status_code == 409
        assert r_single.json()["code"] == "INVALID_HEAD_CANDIDATE"

        # Thêm thành viên 2 rồi cố gán 'CHỦ HỘ' cho thành viên khác -> 400 VALIDATION_ERROR
        m2 = Resident(household_id=hh.id, full_name="M2", date_of_birth=date(1992, 1, 1), gender="NU", cccd="001092009222", is_head=False, residence_status="THUONG_TRU")
        db_session.add(m2)
        db_session.commit()
        r_bad_rel = client.put(
            f"/api/v1/households/{hh.id}/head",
            json={"new_head_resident_id": m2.id, "effective_date": "2026-11-10", "member_relationship_updates": [{"resident_id": solo.id, "relationship_to_head": "CHỦ HỘ"}]},
            headers=auth_headers_bqt,
        )
        assert r_bad_rel.status_code == 400


class TestHouseholdDeactivateAndQueriesUS02:
    """Ngừng quản lý hộ (`DEBT_CONFIRMATION_REQUIRED`, đóng phụ thuộc) + Credit + Events."""

    def test_deactivate_requires_debt_and_balance_confirmation_then_closes_dependencies(self, client, db_session, auth_headers_bqt, auth_headers_treasurer):
        apt, hh, _, _, res_user = _seed_occupied_household(db_session, suffix="DC01", debt=300000, credit=100000)

        prov = ServiceProvider(name="VNPT Test", service_type="INTERNET", is_active=True)
        fee = FeeType(code="NET_DC", name="Internet DC", fee_group="UTILITY", calc_method="PER_HOUSEHOLD", unit_label="tháng", is_pass_through=True, is_mandatory=True, status="ACTIVE")
        db_session.add_all([prov, fee])
        db_session.flush()
        sub = UtilitySubscription(household_id=hh.id, provider_id=prov.id, fee_type_id=fee.id, monthly_fee=Decimal("200000"), effective_from=date(2026, 1, 1), status="ACTIVE")
        veh = Vehicle(household_id=hh.id, vehicle_type="MOTORBIKE", plate_number="29A199999", status="ACTIVE", registered_date=date(2026, 1, 1))
        ex = FeeExemption(household_id=hh.id, fee_type_id=fee.id, discount_type="PERCENT", discount_value=Decimal("50"), reason="Cũ", decision_no="QD-1", valid_from=date(2026, 1, 1), status="ACTIVE")
        req_p = ProfileChangeRequest(household_id=hh.id, requested_by=res_user.id, request_type="UPDATE_HOUSEHOLD", proposed_data={"note": "x"}, status="PENDING")
        db_session.add_all([sub, veh, ex, req_p])
        db_session.commit()

        # 1. Thiếu confirm_with_debt & confirm_with_balance -> 409 DEBT_CONFIRMATION_REQUIRED
        r_block = client.post(f"/api/v1/households/{hh.id}/deactivate", json={"reason": "Rời đi"}, headers=auth_headers_bqt)
        assert r_block.status_code == 409
        assert r_block.json()["code"] == "DEBT_CONFIRMATION_REQUIRED"

        # 2. Xác nhận đủ -> đóng toàn bộ phụ thuộc + No Hard Delete + ALREADY_INACTIVE nếu gọi lại
        r_ok = client.post(
            f"/api/v1/households/{hh.id}/deactivate",
            json={"reason": "Đã chốt bàn giao", "confirm_with_debt": True, "confirm_with_balance": True},
            headers=auth_headers_bqt,
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "INACTIVE"

        db_session.expire_all()
        assert db_session.get(Household, hh.id).status == "INACTIVE"
        assert db_session.get(User, res_user.id).is_active is False
        assert db_session.get(Vehicle, veh.id).status == "INACTIVE"
        assert db_session.get(UtilitySubscription, sub.id).status == "INACTIVE"
        assert db_session.get(FeeExemption, ex.id).status == "REVOKED"
        assert db_session.get(ProfileChangeRequest, req_p.id).status == "REJECTED"
        assert db_session.scalar(select(ApartmentOccupancy).where(ApartmentOccupancy.household_id == hh.id)).end_date is not None

        r_again = client.post(f"/api/v1/households/{hh.id}/deactivate", json={"reason": "Lần 2"}, headers=auth_headers_bqt)
        assert r_again.status_code == 409
        assert r_again.json()["code"] == "ALREADY_INACTIVE"

        # 3. Kiểm tra GET /credit và GET /events sau chuyển động
        r_credit = client.get(f"/api/v1/households/{hh.id}/credit", headers=auth_headers_treasurer)
        assert r_credit.status_code == 200
        assert r_credit.json()["credit_balance"] == 100000

        r_events = client.get(f"/api/v1/households/{hh.id}/events", headers=auth_headers_bqt)
        assert r_events.status_code == 200
