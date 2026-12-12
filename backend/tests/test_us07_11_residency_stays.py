"""
Test Suite for Sprint 3 (US-07, US-08, US-09, US-10, US-11):
Biến động cư trú, Tạm trú, Tạm vắng & Cảnh báo hết hạn <= 15 ngày.

Specification & Standards:
- docs/openapi.yaml:
  - GET  /residents/{id}/events            (listResidencyEvents, US-11: ADMIN, ACCOUNTANT)
  - POST /residents/{id}/events            (createResidencyEvent, US-07: ADMIN)
  - GET  /temporary-stays                  (listTemporaryStays, US-08: ADMIN)
  - POST /temporary-stays                  (createTemporaryStay, US-08: ADMIN)
  - GET  /temporary-stays/expiring         (listExpiringStays, US-09: ADMIN)
  - POST /temporary-stays/{id}/end         (endTemporaryStay, US-08: ADMIN)
  - GET  /temporary-absences               (listTemporaryAbsences, US-10: ADMIN)
  - POST /temporary-absences               (createTemporaryAbsence, US-10: ADMIN)
  - POST /temporary-absences/{id}/return   (returnTemporaryAbsence, US-10: ADMIN)
- database/01_schema.sql (temporary_residences, temporary_absences, residency_events, v_expiring_stays)
"""

from datetime import date, datetime, timedelta, timezone
import pytest
from sqlalchemy import select

from app.core.security import create_access_token, get_password_hash
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.residency import ResidencyEvent, TemporaryAbsence, TemporaryResidence
from app.models.user import AuditLog, Role, User


# ==============================================================================
# Helpers & Auth Fixtures (isolated usernames to prevent cross-test collisions)
# ==============================================================================

def make_headers(
    role: str = "ADMIN",
    sub: str = "1",
    username: str = "admin_test",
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
def admin_headers():
    return make_headers(role="ADMIN", sub="1", username="admin_test")


@pytest.fixture
def accountant_headers():
    return make_headers(role="ACCOUNTANT", sub="2", username="accountant_test")


@pytest.fixture
def resident_headers():
    return make_headers(role="RESIDENT", sub="3", username="resident_101")


@pytest.fixture
def treasurer_headers(db_session):
    role = db_session.scalar(select(Role).where(Role.code == "TREASURER"))
    if not role:
        role = Role(id=3, code="TREASURER", name="Thủ quỹ")
        db_session.add(role)
        db_session.commit()

    user = db_session.scalar(select(User).where(User.username == "treasurer_us0711"))
    if not user:
        user = User(
            username="treasurer_us0711",
            password_hash=get_password_hash("TreasurerPass123!"),
            full_name="Thủ Quỹ US0711",
            email="treasurer_us0711@bluemoon.local",
            role_id=role.id,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="TREASURER", sub=str(user.id), username=user.username)


@pytest.fixture
def must_change_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_us0711"))
    if not user:
        user = User(
            username="must_change_us0711",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Đổi Mật Khẩu US0711",
            email="must_change_us0711@bluemoon.local",
            role_id=1,
            is_active=True,
            must_change_password=True,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="ADMIN", sub=str(user.id), username=user.username, must_change_password=True)


# ==============================================================================
# Dedicated Data Fixture with Full Cleanup
# ==============================================================================

@pytest.fixture
def env(db_session):
    """Seed isolated apartments, households, occupancies, and residents for US-07..11."""
    apt1 = Apartment(code="APT_US0711_01", floor=5, area_m2=80.0, status="ACTIVE")
    apt2 = Apartment(code="APT_US0711_02", floor=6, area_m2=65.0, status="ACTIVE")
    apt_inactive = Apartment(code="APT_US0711_OFF", floor=7, area_m2=70.0, status="INACTIVE")
    db_session.add_all([apt1, apt2, apt_inactive])
    db_session.flush()

    hh1 = Household(household_code="HH_US0711_01", contact_phone="0901111001", status="ACTIVE")
    hh2 = Household(household_code="HH_US0711_02", contact_phone="0901111002", status="ACTIVE")
    hh_inactive = Household(household_code="HH_US0711_OFF", contact_phone="0901111003", status="INACTIVE")
    db_session.add_all([hh1, hh2, hh_inactive])
    db_session.flush()

    occ1 = ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2025, 1, 1), end_date=None)
    occ2 = ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2025, 1, 1), end_date=None)
    db_session.add_all([occ1, occ2])
    db_session.flush()

    res_head = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Văn Chủ Hộ",
        date_of_birth=date(1980, 5, 15),
        gender="NAM",
        cccd="071180000001",
        phone="0901111001",
        is_head=True,
        relationship_to_head="CHỦ HỘ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res_member = Resident(
        household_id=hh1.id,
        full_name="Trần Thị Thành Viên",
        date_of_birth=date(1992, 8, 20),
        gender="NU",
        cccd="071192000002",
        phone="0901111002",
        is_head=False,
        relationship_to_head="Vợ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res_moved = Resident(
        household_id=hh1.id,
        full_name="Lê Đã Chuyển Đi",
        date_of_birth=date(1995, 3, 10),
        gender="NAM",
        cccd="071195000003",
        is_head=False,
        relationship_to_head="Em",
        residence_status="DA_CHUYEN_DI",
        is_deleted=False,
    )
    res_deleted = Resident(
        household_id=hh1.id,
        full_name="Phạm Đã Xóa Mềm",
        date_of_birth=date(1994, 4, 4),
        gender="NAM",
        cccd="071194000004",
        is_head=False,
        relationship_to_head="Con",
        residence_status="THUONG_TRU",
        is_deleted=True,
        deleted_at=datetime.now(timezone.utc),
    )
    res_hh_inactive = Resident(
        household_id=hh_inactive.id,
        full_name="Vũ Hộ Ngừng Hoạt Động",
        date_of_birth=date(1988, 1, 1),
        gender="NAM",
        cccd="071188000005",
        is_head=True,
        relationship_to_head="CHỦ HỘ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    db_session.add_all([res_head, res_member, res_moved, res_deleted, res_hh_inactive])
    db_session.commit()

    data = {
        "apt1": apt1,
        "apt2": apt2,
        "apt_inactive": apt_inactive,
        "hh1": hh1,
        "hh2": hh2,
        "hh_inactive": hh_inactive,
        "res_head": res_head,
        "res_member": res_member,
        "res_moved": res_moved,
        "res_deleted": res_deleted,
        "res_hh_inactive": res_hh_inactive,
    }
    yield data

    # Teardown in strict FK order
    hh_ids = [hh1.id, hh2.id, hh_inactive.id]
    apt_ids = [apt1.id, apt2.id, apt_inactive.id]
    res_ids = list(db_session.scalars(select(Resident.id).where(Resident.household_id.in_(hh_ids))).all())
    stay_ids = list(db_session.scalars(select(TemporaryResidence.id).where(TemporaryResidence.household_id.in_(hh_ids))).all())

    if res_ids:
        db_session.query(ResidencyEvent).filter(ResidencyEvent.resident_id.in_(res_ids)).delete(synchronize_session=False)
        db_session.query(TemporaryAbsence).filter(TemporaryAbsence.resident_id.in_(res_ids)).delete(synchronize_session=False)
    if stay_ids:
        db_session.query(ResidencyEvent).filter(ResidencyEvent.temporary_residence_id.in_(stay_ids)).delete(synchronize_session=False)
        db_session.query(TemporaryResidence).filter(TemporaryResidence.id.in_(stay_ids)).delete(synchronize_session=False)
    if res_ids:
        db_session.query(Resident).filter(Resident.id.in_(res_ids)).delete(synchronize_session=False)
    db_session.query(ApartmentOccupancy).filter(ApartmentOccupancy.household_id.in_(hh_ids)).delete(synchronize_session=False)
    db_session.query(Household).filter(Household.id.in_(hh_ids)).delete(synchronize_session=False)
    db_session.query(Apartment).filter(Apartment.id.in_(apt_ids)).delete(synchronize_session=False)
    db_session.commit()


# ==============================================================================
# 1. AUTHENTICATION & RBAC TESTS (ALL 9 ENDPOINTS)
# ==============================================================================

class TestWave1RBAC:
    def test_unauthenticated_all_endpoints_return_401(self, client, env):
        res_id = env["res_member"].id
        endpoints = [
            ("GET", f"/api/v1/residents/{res_id}/events", None),
            ("POST", f"/api/v1/residents/{res_id}/events", {"event_type": "CHUYEN_DI", "effective_date": "2026-12-01"}),
            ("GET", "/api/v1/temporary-stays", None),
            ("POST", "/api/v1/temporary-stays", {}),
            ("GET", "/api/v1/temporary-stays/expiring", None),
            ("POST", "/api/v1/temporary-stays/999999/end", None),
            ("GET", "/api/v1/temporary-absences", None),
            ("POST", "/api/v1/temporary-absences", {}),
            ("POST", "/api/v1/temporary-absences/999999/return", {"returned_date": "2026-12-01"}),
        ]
        for method, url, payload in endpoints:
            resp = client.request(method, url, json=payload)
            assert resp.status_code == 401, f"{method} {url} -> {resp.status_code}"
            assert resp.json()["code"] == "UNAUTHENTICATED"

    def test_must_change_password_blocked_403(self, client, env, must_change_headers):
        res_id = env["res_member"].id
        for method, url in [
            ("GET", f"/api/v1/residents/{res_id}/events"),
            ("GET", "/api/v1/temporary-stays"),
            ("GET", "/api/v1/temporary-stays/expiring"),
            ("GET", "/api/v1/temporary-absences"),
        ]:
            resp = client.request(method, url, headers=must_change_headers)
            assert resp.status_code == 403
            assert resp.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    def test_accountant_allowed_only_on_list_resident_events(self, client, env, accountant_headers):
        res_id = env["res_member"].id
        # Allowed: GET /residents/{id}/events (US-11)
        ok_resp = client.get(f"/api/v1/residents/{res_id}/events", headers=accountant_headers)
        assert ok_resp.status_code == 200

        # Forbidden on all 8 ADMIN-only endpoints
        forbidden_calls = [
            ("POST", f"/api/v1/residents/{res_id}/events", {"event_type": "CHUYEN_DI", "effective_date": "2026-12-01"}),
            ("GET", "/api/v1/temporary-stays", None),
            ("POST", "/api/v1/temporary-stays", {}),
            ("GET", "/api/v1/temporary-stays/expiring", None),
            ("POST", "/api/v1/temporary-stays/1/end", None),
            ("GET", "/api/v1/temporary-absences", None),
            ("POST", "/api/v1/temporary-absences", {}),
            ("POST", "/api/v1/temporary-absences/1/return", {"returned_date": "2026-12-01"}),
        ]
        for method, url, payload in forbidden_calls:
            resp = client.request(method, url, json=payload, headers=accountant_headers)
            assert resp.status_code == 403, f"ACCOUNTANT should get 403 on {method} {url}"
            assert resp.json()["code"] == "FORBIDDEN"

    def test_treasurer_and_resident_forbidden_on_all_9_endpoints(
        self, client, env, treasurer_headers, resident_headers
    ):
        res_id = env["res_member"].id
        calls = [
            ("GET", f"/api/v1/residents/{res_id}/events", None),
            ("POST", f"/api/v1/residents/{res_id}/events", {"event_type": "CHUYEN_DI", "effective_date": "2026-12-01"}),
            ("GET", "/api/v1/temporary-stays", None),
            ("POST", "/api/v1/temporary-stays", {}),
            ("GET", "/api/v1/temporary-stays/expiring", None),
            ("POST", "/api/v1/temporary-stays/1/end", None),
            ("GET", "/api/v1/temporary-absences", None),
            ("POST", "/api/v1/temporary-absences", {}),
            ("POST", "/api/v1/temporary-absences/1/return", {"returned_date": "2026-12-01"}),
        ]
        for headers in (treasurer_headers, resident_headers):
            for method, url, payload in calls:
                resp = client.request(method, url, json=payload, headers=headers)
                assert resp.status_code == 403, f"{method} {url} -> {resp.status_code}"
                assert resp.json()["code"] == "FORBIDDEN"


# ==============================================================================
# 2. US-07 & US-11: RESIDENCY EVENTS
# ==============================================================================

class TestResidencyEvents:
    def test_create_chuyen_di_updates_status_and_audit_log(self, client, db_session, env, admin_headers):
        res = env["res_member"]
        resp = client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "CHUYEN_DI", "effective_date": "2026-11-15", "reason": "  Chuyển công tác  "},
            headers=admin_headers,
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["resident_id"] == res.id
        assert body["temporary_residence_id"] is None
        assert body["event_type"] == "CHUYEN_DI"
        assert body["effective_date"] == "2026-11-15"
        assert body["reason"] == "Chuyển công tác"

        db_session.expire_all()
        refreshed = db_session.get(Resident, res.id)
        assert refreshed.residence_status == "DA_CHUYEN_DI"
        assert refreshed.status_effective_date == date(2026, 11, 15)
        assert refreshed.status_reason == "Chuyển công tác"
        assert refreshed.is_deleted is False  # AC-07.1: không xóa vật lý

        audit = db_session.scalar(
            select(AuditLog).where(AuditLog.action == "CREATE_RESIDENCY_EVENT", AuditLog.entity_id == str(res.id))
        )
        assert audit is not None
        assert audit.old_value["residence_status"] == "THUONG_TRU"
        assert audit.new_value["residence_status"] == "DA_CHUYEN_DI"

    def test_create_qua_doi_updates_status(self, client, db_session, env, admin_headers):
        res = env["res_member"]
        resp = client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "QUA_DOI", "effective_date": "2026-12-01", "reason": "Bệnh nặng"},
            headers=admin_headers,
        )
        assert resp.status_code == 201
        db_session.expire_all()
        assert db_session.get(Resident, res.id).residence_status == "DA_QUA_DOI"

    def test_create_tro_ve_chuyen_den_sinh_restore_thuong_tru(self, client, db_session, env, admin_headers):
        res = env["res_moved"]
        for ev_type, eff in [("TRO_VE", "2026-10-01"), ("CHUYEN_DEN", "2026-10-05"), ("SINH", "2026-10-10")]:
            resp = client.post(
                f"/api/v1/residents/{res.id}/events",
                json={"event_type": ev_type, "effective_date": eff, "reason": f"Test {ev_type}"},
                headers=admin_headers,
            )
            assert resp.status_code == 201
            db_session.expire_all()
            assert db_session.get(Resident, res.id).residence_status == "THUONG_TRU"

    def test_reject_tam_tru_and_tam_vang_manual_submission_400(self, client, env, admin_headers):
        res = env["res_member"]
        for forbidden_type in ("TAM_TRU", "TAM_VANG"):
            resp = client.post(
                f"/api/v1/residents/{res.id}/events",
                json={"event_type": forbidden_type, "effective_date": "2026-12-01"},
                headers=admin_headers,
            )
            assert resp.status_code == 400
            assert resp.json()["code"] == "VALIDATION_ERROR"

    def test_reject_effective_date_before_date_of_birth_400(self, client, env, admin_headers):
        res = env["res_member"]  # dob = 1992-08-20
        resp = client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "CHUYEN_DEN", "effective_date": "1990-01-01"},
            headers=admin_headers,
        )
        assert resp.status_code == 400
        assert resp.json()["code"] == "VALIDATION_ERROR"

    def test_nonexistent_or_deleted_resident_returns_404(self, client, env, admin_headers):
        for rid in (999999, env["res_deleted"].id):
            assert client.get(f"/api/v1/residents/{rid}/events", headers=admin_headers).status_code == 404
            assert client.post(
                f"/api/v1/residents/{rid}/events",
                json={"event_type": "CHUYEN_DI", "effective_date": "2026-12-01"},
                headers=admin_headers,
            ).status_code == 404

    def test_former_head_returning_clears_is_head_when_new_head_exists(self, client, db_session, env, admin_headers):
        """Chặn chủ hộ đang hoạt động rời hộ trực tiếp (409) và hạ is_head nếu chủ hộ cũ trở về khi hộ đã có chủ hộ mới."""
        old_head = env["res_head"]
        member = env["res_member"]

        # 1. Chủ hộ đang hoạt động không thể ghi nhận CHUYEN_DI khi chưa đổi chủ hộ -> 409 CANNOT_DELETE_HEAD
        r_blocked = client.post(
            f"/api/v1/residents/{old_head.id}/events",
            json={"event_type": "CHUYEN_DI", "effective_date": "2026-06-01"},
            headers=admin_headers,
        )
        assert r_blocked.status_code == 409
        assert r_blocked.json()["code"] == "CANNOT_DELETE_HEAD"

        # 2. Giả lập trạng thái lịch sử cựu chủ hộ đã rời đi trước khi thành viên lên làm chủ hộ mới
        old_head_obj = db_session.get(Resident, old_head.id)
        old_head_obj.residence_status = "DA_CHUYEN_DI"
        old_head_obj.is_head = False
        member_obj = db_session.get(Resident, member.id)
        member_obj.is_head = True
        db_session.flush()
        # Giả lập cờ cũ is_head=True trên bản ghi đã chuyển đi (trước khi có guard)
        old_head_obj.is_head = True
        db_session.commit()

        # 3. Cựu chủ hộ trở về -> không bị lỗi 500/409, tự hạ is_head=False
        r2 = client.post(
            f"/api/v1/residents/{old_head.id}/events",
            json={"event_type": "TRO_VE", "effective_date": "2026-11-01"},
            headers=admin_headers,
        )
        assert r2.status_code == 201
        db_session.expire_all()
        old_head_refreshed = db_session.get(Resident, old_head.id)
        assert old_head_refreshed.residence_status == "THUONG_TRU"
        assert old_head_refreshed.is_head is False

    def test_chuyen_di_and_tro_ve_close_active_temporary_absence(self, client, db_session, env, admin_headers):
        res = env["res_member"]
        # Tạo tạm vắng ACTIVE
        abs_resp = client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": res.id, "start_date": "2026-12-01", "end_date": "2026-12-20"},
            headers=admin_headers,
        )
        assert abs_resp.status_code == 201
        abs_id = abs_resp.json()["id"]

        # Chặn TRO_VE với ngày < start_date của tạm vắng
        bad_resp = client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "TRO_VE", "effective_date": "2026-11-25"},
            headers=admin_headers,
        )
        assert bad_resp.status_code == 400

        # TRO_VE hợp lệ -> đóng tạm vắng thành RETURNED
        ok_resp = client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "TRO_VE", "effective_date": "2026-12-10"},
            headers=admin_headers,
        )
        assert ok_resp.status_code == 201
        db_session.expire_all()
        absence = db_session.get(TemporaryAbsence, abs_id)
        assert absence.status == "RETURNED"
        assert absence.returned_date == date(2026, 12, 10)

    def test_list_resident_events_ordered_newest_first(self, client, env, admin_headers):
        res = env["res_member"]
        client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "CHUYEN_DEN", "effective_date": "2025-01-10"},
            headers=admin_headers,
        )
        client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "CHUYEN_DI", "effective_date": "2026-05-20"},
            headers=admin_headers,
        )
        client.post(
            f"/api/v1/residents/{res.id}/events",
            json={"event_type": "TRO_VE", "effective_date": "2026-08-15"},
            headers=admin_headers,
        )

        resp = client.get(f"/api/v1/residents/{res.id}/events", headers=admin_headers)
        assert resp.status_code == 200
        events = resp.json()
        assert len(events) == 3
        assert [e["event_type"] for e in events] == ["TRO_VE", "CHUYEN_DI", "CHUYEN_DEN"]
        assert [e["effective_date"] for e in events] == ["2026-08-15", "2026-05-20", "2025-01-10"]


# ==============================================================================
# 3. US-08: TEMPORARY STAYS (TẠM TRÚ)
# ==============================================================================

class TestTemporaryStays:
    def test_create_temporary_stay_success_with_event_and_audit(self, client, db_session, env, admin_headers):
        hh1 = env["hh1"]
        apt1 = env["apt1"]
        resp = client.post(
            "/api/v1/temporary-stays",
            json={
                "household_id": hh1.id,
                "apartment_id": apt1.id,
                "full_name": "  Hoàng Khách Thuê  ",
                "date_of_birth": "1998-03-12",
                "gender": "nam",
                "cccd": "071198001234",
                "phone": "0988111222",
                "permanent_address": "  TP. Nam Định  ",
                "start_date": "2026-12-01",
                "end_date": "2027-03-01",
                "note": "Thuê 3 tháng",
            },
            headers=admin_headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["full_name"] == "Hoàng Khách Thuê"
        assert data["gender"] == "NAM"
        assert data["permanent_address"] == "TP. Nam Định"
        assert data["status"] == "ACTIVE"
        assert data["household_code"] == hh1.household_code
        assert data["apartment_code"] == apt1.code

        # Kiểm tra tự sinh ResidencyEvent(TAM_TRU)
        ev = db_session.scalar(
            select(ResidencyEvent).where(ResidencyEvent.temporary_residence_id == data["id"])
        )
        assert ev is not None
        assert ev.event_type == "TAM_TRU"
        assert ev.resident_id is None
        assert ev.effective_date == date(2026, 12, 1)

        # Kiểm tra AuditLog
        audit = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "CREATE_TEMPORARY_STAY",
                AuditLog.entity_id == str(data["id"]),
            )
        )
        assert audit is not None

    def test_create_temporary_stay_validation_errors_400(self, client, env, admin_headers):
        base = {
            "household_id": env["hh1"].id,
            "apartment_id": env["apt1"].id,
            "full_name": "Người Tạm Trú",
            "cccd": "071198009999",
            "permanent_address": "Hà Nội",
            "start_date": "2026-12-01",
            "end_date": "2026-12-20",
        }

        invalid_cases = [
            {**base, "end_date": "2026-12-01"},  # AC-08.1: end_date == start_date
            {**base, "end_date": "2026-11-30"},  # end_date < start_date
            {**base, "cccd": "12345"},           # CCCD < 9 digits
            {**base, "cccd": "00120200000a"},    # CCCD non-digit
            {**base, "full_name": "   "},        # whitespace full_name
            {**base, "permanent_address": "  "}, # whitespace permanent_address
            {**base, "gender": "INVALID"},       # invalid gender
            {**base, "date_of_birth": (date.today() + timedelta(days=5)).isoformat()},  # future dob
            {**base, "date_of_birth": "2026-12-10", "start_date": "2026-12-01"},         # start_date < dob
            {**base, "household_id": env["hh_inactive"].id},                             # inactive household
            {**base, "apartment_id": env["apt_inactive"].id},                            # inactive apartment
            {**base, "apartment_id": env["apt2"].id},                                    # mismatched apartment
        ]
        for payload in invalid_cases:
            resp = client.post("/api/v1/temporary-stays", json=payload, headers=admin_headers)
            assert resp.status_code == 400, f"Expected 400 for {payload}, got {resp.status_code}: {resp.text}"
            assert resp.json()["code"] == "VALIDATION_ERROR"

    def test_create_temporary_stay_not_found_fk_404(self, client, env, admin_headers):
        base = {
            "household_id": env["hh1"].id,
            "apartment_id": env["apt1"].id,
            "full_name": "Khách",
            "cccd": "071198009998",
            "permanent_address": "Hà Nội",
            "start_date": "2026-12-01",
            "end_date": "2026-12-20",
        }
        assert client.post("/api/v1/temporary-stays", json={**base, "household_id": 999999}, headers=admin_headers).status_code == 404
        assert client.post("/api/v1/temporary-stays", json={**base, "apartment_id": 999999}, headers=admin_headers).status_code == 404

    def test_list_temporary_stays_pagination_and_filters(self, client, env, admin_headers):
        for idx, (hh, apt) in enumerate([(env["hh1"], env["apt1"]), (env["hh2"], env["apt2"])], start=1):
            r = client.post(
                "/api/v1/temporary-stays",
                json={
                    "household_id": hh.id,
                    "apartment_id": apt.id,
                    "full_name": f"Khách Filter {idx}",
                    "cccd": f"07119800880{idx}",
                    "permanent_address": "Đà Nẵng",
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-30",
                },
                headers=admin_headers,
            )
            assert r.status_code == 201
            if idx == 2:
                client.post(f"/api/v1/temporary-stays/{r.json()['id']}/end", headers=admin_headers)

        # Filter by household_id
        r_hh1 = client.get(f"/api/v1/temporary-stays?household_id={env['hh1'].id}", headers=admin_headers)
        assert r_hh1.status_code == 200
        assert r_hh1.json()["total"] == 1
        assert r_hh1.json()["items"][0]["full_name"] == "Khách Filter 1"

        # Filter by status=ENDED
        r_ended = client.get(
            f"/api/v1/temporary-stays?household_id={env['hh2'].id}&status=ENDED",
            headers=admin_headers,
        )
        assert r_ended.status_code == 200
        assert r_ended.json()["total"] == 1
        assert r_ended.json()["items"][0]["status"] == "ENDED"

        # Invalid status -> 400
        r_bad = client.get("/api/v1/temporary-stays?status=UNKNOWN", headers=admin_headers)
        assert r_bad.status_code == 400
        assert r_bad.json()["code"] == "VALIDATION_ERROR"

    def test_end_temporary_stay_success_and_conflicts(self, client, db_session, env, admin_headers):
        r_create = client.post(
            "/api/v1/temporary-stays",
            json={
                "household_id": env["hh1"].id,
                "apartment_id": env["apt1"].id,
                "full_name": "Khách Kết Thúc",
                "cccd": "071198007777",
                "permanent_address": "Hải Phòng",
                "start_date": "2026-12-01",
                "end_date": "2026-12-25",
            },
            headers=admin_headers,
        )
        sid = r_create.json()["id"]

        r_end = client.post(f"/api/v1/temporary-stays/{sid}/end", headers=admin_headers)
        assert r_end.status_code == 200
        assert r_end.json()["status"] == "ENDED"
        assert r_end.json()["household_code"] == env["hh1"].household_code

        # Kiểm tra tự động sinh biến động CHUYEN_DI khi kết thúc tạm trú
        events = db_session.scalars(
            select(ResidencyEvent).where(ResidencyEvent.temporary_residence_id == sid)
        ).all()
        assert {e.event_type for e in events} == {"TAM_TRU", "CHUYEN_DI"}

        # Gọi lại lần 2 -> 409 ALREADY_ENDED
        r_end2 = client.post(f"/api/v1/temporary-stays/{sid}/end", headers=admin_headers)
        assert r_end2.status_code == 409
        assert r_end2.json()["code"] == "ALREADY_ENDED"

        # Không tồn tại -> 404
        assert client.post("/api/v1/temporary-stays/999999/end", headers=admin_headers).status_code == 404


# ==============================================================================
# 4. US-10: TEMPORARY ABSENCES (TẠM VẮNG)
# ==============================================================================

class TestTemporaryAbsences:
    def test_create_and_return_temporary_absence_full_lifecycle(self, client, db_session, env, admin_headers):
        res = env["res_member"]

        # 1. Đăng ký tạm vắng (cho phép end_date == start_date)
        r_create = client.post(
            "/api/v1/temporary-absences",
            json={
                "resident_id": res.id,
                "start_date": "2026-12-01",
                "end_date": "2026-12-15",
                "destination": "  TP. Hồ Chí Minh  ",
                "reason": "  Đi công tác  ",
            },
            headers=admin_headers,
        )
        assert r_create.status_code == 201
        body = r_create.json()
        assert body["status"] == "ACTIVE"
        assert body["resident_name"] == res.full_name
        assert body["household_id"] == env["hh1"].id
        assert body["household_code"] == env["hh1"].household_code
        assert body["destination"] == "TP. Hồ Chí Minh"
        assert body["reason"] == "Đi công tác"
        aid = body["id"]

        # Trạng thái nhân khẩu đổi sang TAM_VANG + tự sinh ResidencyEvent(TAM_VANG)
        db_session.expire_all()
        assert db_session.get(Resident, res.id).residence_status == "TAM_VANG"
        evs = db_session.scalars(select(ResidencyEvent).where(ResidencyEvent.resident_id == res.id)).all()
        assert any(e.event_type == "TAM_VANG" for e in evs)

        # 2. Chặn tạo thêm bản ghi tạm vắng ACTIVE trùng
        r_dup = client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": res.id, "start_date": "2026-12-02", "end_date": "2026-12-10"},
            headers=admin_headers,
        )
        assert r_dup.status_code == 409
        assert r_dup.json()["code"] == "ACTIVE_ABSENCE_EXISTS"

        # 3. Chặn báo về trước ngày bắt đầu
        r_bad_ret = client.post(
            f"/api/v1/temporary-absences/{aid}/return",
            json={"returned_date": "2026-11-30"},
            headers=admin_headers,
        )
        assert r_bad_ret.status_code == 400
        assert r_bad_ret.json()["code"] == "VALIDATION_ERROR"

        # 4. Báo về sớm hợp lệ -> status=RETURNED, khôi phục THUONG_TRU, sinh TRO_VE
        r_ret = client.post(
            f"/api/v1/temporary-absences/{aid}/return",
            json={"returned_date": "2026-12-10"},
            headers=admin_headers,
        )
        assert r_ret.status_code == 200
        ret_body = r_ret.json()
        assert ret_body["status"] == "RETURNED"
        assert ret_body["returned_date"] == "2026-12-10"
        assert ret_body["resident_name"] == res.full_name

        db_session.expire_all()
        assert db_session.get(Resident, res.id).residence_status == "THUONG_TRU"
        evs2 = db_session.scalars(select(ResidencyEvent).where(ResidencyEvent.resident_id == res.id)).all()
        assert {e.event_type for e in evs2} == {"TAM_VANG", "TRO_VE"}

        # 5. Báo về lần 2 -> 409 ALREADY_ENDED
        r_ret2 = client.post(
            f"/api/v1/temporary-absences/{aid}/return",
            json={"returned_date": "2026-12-11"},
            headers=admin_headers,
        )
        assert r_ret2.status_code == 409
        assert r_ret2.json()["code"] == "ALREADY_ENDED"

    def test_create_temporary_absence_same_day_allowed(self, client, env, admin_headers):
        resp = client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": env["res_member"].id, "start_date": "2026-12-10", "end_date": "2026-12-10"},
            headers=admin_headers,
        )
        assert resp.status_code == 201

    def test_create_temporary_absence_validation_and_not_found(self, client, env, admin_headers):
        # end_date < start_date -> 400
        assert client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": env["res_member"].id, "start_date": "2026-12-10", "end_date": "2026-12-09"},
            headers=admin_headers,
        ).status_code == 400

        # start_date < date_of_birth -> 400
        assert client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": env["res_member"].id, "start_date": "1990-01-01", "end_date": "1990-01-10"},
            headers=admin_headers,
        ).status_code == 400

        # Resident DA_CHUYEN_DI -> 400
        assert client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": env["res_moved"].id, "start_date": "2026-12-01", "end_date": "2026-12-10"},
            headers=admin_headers,
        ).status_code == 400

        # Resident belonging to INACTIVE household -> 400
        assert client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": env["res_hh_inactive"].id, "start_date": "2026-12-01", "end_date": "2026-12-10"},
            headers=admin_headers,
        ).status_code == 400

        # Deleted or nonexistent resident -> 404
        for rid in (999999, env["res_deleted"].id):
            assert client.post(
                "/api/v1/temporary-absences",
                json={"resident_id": rid, "start_date": "2026-12-01", "end_date": "2026-12-10"},
                headers=admin_headers,
            ).status_code == 404

        # Return nonexistent absence -> 404
        assert client.post(
            "/api/v1/temporary-absences/999999/return",
            json={"returned_date": "2026-12-10"},
            headers=admin_headers,
        ).status_code == 404

    def test_list_temporary_absences_filters(self, client, env, admin_headers):
        res = env["res_member"]
        r = client.post(
            "/api/v1/temporary-absences",
            json={"resident_id": res.id, "start_date": "2026-12-01", "end_date": "2026-12-15"},
            headers=admin_headers,
        )
        assert r.status_code == 201

        r_list = client.get(f"/api/v1/temporary-absences?resident_id={res.id}&status=ACTIVE", headers=admin_headers)
        assert r_list.status_code == 200
        assert r_list.json()["total"] == 1
        assert r_list.json()["items"][0]["resident_id"] == res.id

        # Invalid status -> 400
        assert client.get("/api/v1/temporary-absences?status=BAD", headers=admin_headers).status_code == 400


# ==============================================================================
# 5. US-09: EXPIRING STAYS WARNING (<= 15 DAYS, D-04) & ROOT ALIASES
# ==============================================================================

class TestExpiringStaysAndAliases:
    def test_expiring_stays_exact_15_day_boundaries_and_sorting(self, client, db_session, env, admin_headers):
        today = date.today()
        hh1 = env["hh1"]
        apt1 = env["apt1"]

        # Seed stays across boundaries
        stay_overdue = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Overdue",
            cccd="071199000001", permanent_address="HN",
            start_date=today - timedelta(days=30), end_date=today - timedelta(days=3), status="ACTIVE",
        )
        stay_today = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Today",
            cccd="071199000002", permanent_address="HN",
            start_date=today - timedelta(days=10), end_date=today, status="ACTIVE",
        )
        stay_day15 = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Day15",
            cccd="071199000003", permanent_address="HN",
            start_date=today - timedelta(days=1), end_date=today + timedelta(days=15), status="ACTIVE",
        )
        stay_day16 = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Day16",
            cccd="071199000004", permanent_address="HN",
            start_date=today - timedelta(days=1), end_date=today + timedelta(days=16), status="ACTIVE",
        )
        stay_ended = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Ended",
            cccd="071199000005", permanent_address="HN",
            start_date=today - timedelta(days=10), end_date=today + timedelta(days=2), status="ENDED",
        )
        stay_expired = TemporaryResidence(
            household_id=hh1.id, apartment_id=apt1.id, full_name="US09 Stay Expired",
            cccd="071199000006", permanent_address="HN",
            start_date=today - timedelta(days=10), end_date=today - timedelta(days=1), status="EXPIRED",
        )

        # Seed absences across boundaries
        abs_overdue = TemporaryAbsence(
            resident_id=env["res_head"].id,
            start_date=today - timedelta(days=20), end_date=today - timedelta(days=5), status="ACTIVE",
        )
        abs_day15 = TemporaryAbsence(
            resident_id=env["res_member"].id,
            start_date=today - timedelta(days=5), end_date=today + timedelta(days=15), status="ACTIVE",
        )
        abs_deleted_res = TemporaryAbsence(
            resident_id=env["res_deleted"].id,
            start_date=today - timedelta(days=5), end_date=today + timedelta(days=2), status="ACTIVE",
        )
        abs_returned = TemporaryAbsence(
            resident_id=env["res_head"].id,
            start_date=today - timedelta(days=10), end_date=today + timedelta(days=1),
            status="RETURNED", returned_date=today,
        )

        db_session.add_all([
            stay_overdue, stay_today, stay_day15, stay_day16, stay_ended, stay_expired,
            abs_overdue, abs_day15, abs_deleted_res, abs_returned,
        ])
        db_session.commit()

        resp = client.get("/api/v1/temporary-stays/expiring", headers=admin_headers)
        assert resp.status_code == 200
        # Filter to our fixture household in case other records exist
        items = [i for i in resp.json() if i["household_id"] == hh1.id]

        actual = [(i["stay_type"], i["full_name"], i["days_left"], i["household_code"]) for i in items]
        expected = [
            ("TAM_VANG", env["res_head"].full_name, -5, hh1.household_code),
            ("TAM_TRU", "US09 Stay Overdue", -3, hh1.household_code),
            ("TAM_TRU", "US09 Stay Today", 0, hh1.household_code),
            ("TAM_TRU", "US09 Stay Day15", 15, hh1.household_code),
            ("TAM_VANG", env["res_member"].full_name, 15, hh1.household_code),
        ]
        assert actual == expected

    def test_root_and_api_v1_route_aliases_match(self, client, env, admin_headers):
        res_id = env["res_member"].id
        for path in (
            f"/residents/{res_id}/events",
            "/temporary-stays",
            "/temporary-stays/expiring",
            "/temporary-absences",
        ):
            r_root = client.get(path, headers=admin_headers)
            r_v1 = client.get(f"/api/v1{path}", headers=admin_headers)
            assert r_root.status_code == 200
            assert r_v1.status_code == 200
            assert r_root.json() == r_v1.json()

    def test_residency_event_guards_terminal_death_tro_ve_and_inactive_household(
        self, client, db_session, env, admin_headers
    ):
        head = env["res_head"]
        member = env["res_member"]

        # Chủ hộ không được ghi nhận QUA_DOI trực tiếp -> 409 CANNOT_DELETE_HEAD
        r_head_death = client.post(
            f"/api/v1/residents/{head.id}/events",
            json={"event_type": "QUA_DOI", "effective_date": "2026-12-01"},
            headers=admin_headers,
        )
        assert r_head_death.status_code == 409 and r_head_death.json()["code"] == "CANNOT_DELETE_HEAD"

        # Nhân khẩu đang THUONG_TRU không thể TRO_VE -> 409 INVALID_STATE_TRANSITION
        r_bad_return = client.post(
            f"/api/v1/residents/{member.id}/events",
            json={"event_type": "TRO_VE", "effective_date": "2026-12-01"},
            headers=admin_headers,
        )
        assert r_bad_return.status_code == 409 and r_bad_return.json()["code"] == "INVALID_STATE_TRANSITION"

        # Ghi nhận QUA_DOI cho thành viên -> DA_QUA_DOI là trạng thái cuối
        r_death = client.post(
            f"/api/v1/residents/{member.id}/events",
            json={"event_type": "QUA_DOI", "effective_date": "2026-12-01"},
            headers=admin_headers,
        )
        assert r_death.status_code == 201 and r_death.json()["event_type"] == "QUA_DOI"

        for next_evt in ("TRO_VE", "CHUYEN_DEN", "CHUYEN_DI"):
            r_after = client.post(
                f"/api/v1/residents/{member.id}/events",
                json={"event_type": next_evt, "effective_date": "2026-12-05"},
                headers=admin_headers,
            )
            assert r_after.status_code == 409 and r_after.json()["code"] == "INVALID_STATE_TRANSITION"

        # Hộ ngừng hoạt động (INACTIVE) -> 409 HOUSEHOLD_INACTIVE
        hh1 = db_session.get(Household, env["hh1"].id)
        hh1.status = "INACTIVE"
        db_session.commit()

        r_inactive = client.post(
            f"/api/v1/residents/{head.id}/events",
            json={"event_type": "CHUYEN_DEN", "effective_date": "2026-12-10"},
            headers=admin_headers,
        )
        assert r_inactive.status_code == 409 and r_inactive.json()["code"] == "HOUSEHOLD_INACTIVE"

    def test_temporary_stay_rejects_other_household_apartment_and_clamps_end_effective_date(
        self, client, db_session, env, admin_headers
    ):
        # Tạo hộ không gắn occupancy nhưng cố đăng ký tạm trú vào căn hộ đang có hh1 cư trú -> 400
        hh_free = Household(household_code="HH-US08-FREE-CHK", status="ACTIVE", contact_phone="0909888777")
        db_session.add(hh_free)
        db_session.commit()

        r_cross_apt = client.post(
            "/api/v1/temporary-stays",
            json={
                "household_id": hh_free.id,
                "apartment_id": env["apt1"].id,
                "full_name": "Khách Nhầm Căn Hộ",
                "cccd": "071199887766",
                "permanent_address": "Hà Nội",
                "start_date": "2026-12-01",
                "end_date": "2026-12-30",
            },
            headers=admin_headers,
        )
        assert r_cross_apt.status_code == 400 and r_cross_apt.json()["code"] == "VALIDATION_ERROR"

        # Kết thúc tạm trú có start_date ở tương lai -> effective_date >= start_date
        future_start = date.today() + timedelta(days=5)
        future_end = date.today() + timedelta(days=20)
        r_stay = client.post(
            "/api/v1/temporary-stays",
            json={
                "household_id": env["hh1"].id,
                "apartment_id": env["apt1"].id,
                "full_name": "Khách Tương Lai",
                "cccd": "071199887755",
                "permanent_address": "Hải Phòng",
                "start_date": future_start.isoformat(),
                "end_date": future_end.isoformat(),
            },
            headers=admin_headers,
        )
        assert r_stay.status_code == 201
        stay_id = r_stay.json()["id"]

        r_end = client.post(f"/api/v1/temporary-stays/{stay_id}/end", headers=admin_headers)
        assert r_end.status_code == 200 and r_end.json()["status"] == "ENDED"

        db_session.expire_all()
        end_evt = db_session.scalar(
            select(ResidencyEvent).where(
                ResidencyEvent.temporary_residence_id == stay_id,
                ResidencyEvent.event_type == "CHUYEN_DI",
            )
        )
        assert end_evt is not None
        assert end_evt.effective_date >= future_start
