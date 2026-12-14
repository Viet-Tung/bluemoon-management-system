"""
Test Suite for Sprint 3 (US-33, US-34):
Cổng cư dân tra cứu thông tin hộ & Đề nghị chỉnh sửa / BQT phê duyệt hoặc từ chối.

Specification & Standards:
- docs/openapi.yaml:
  - GET  /portal/household               (getPortalHousehold, US-33: RESIDENT)
  - GET  /portal/change-requests         (listPortalChangeRequests, US-34: RESIDENT)
  - POST /portal/change-requests         (createChangeRequest, US-34: RESIDENT)
  - GET  /change-requests                (listChangeRequests, US-34: ADMIN)
  - PUT  /change-requests/{id}/approve   (approveChangeRequest, US-34: ADMIN)
  - PUT  /change-requests/{id}/reject    (rejectChangeRequest, US-34: ADMIN)
- database/01_schema.sql (profile_change_requests)
- docs/backend_spec/DECISIONS.md (ADR-001, ADR-005)
"""

from datetime import date, datetime, timezone
import pytest
from sqlalchemy import select

from app.core.security import create_access_token, get_password_hash
from app.models.portal import ProfileChangeRequest
from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, Role, User
from app.models.vehicle import Vehicle


# ==============================================================================
# Auth Helpers & Fixtures (isolated per-suite usernames)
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

    user = db_session.scalar(select(User).where(User.username == "treasurer_us3334"))
    if not user:
        user = User(
            username="treasurer_us3334",
            password_hash=get_password_hash("TreasurerPass123!"),
            full_name="Thủ Quỹ US3334",
            email="treasurer_us3334@bluemoon.local",
            role_id=role.id,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="TREASURER", sub=str(user.id), username=user.username)


@pytest.fixture
def must_change_resident_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "must_change_res_us3334"))
    if not user:
        user = User(
            username="must_change_res_us3334",
            password_hash=get_password_hash("ChangePass123!"),
            full_name="Cư Dân Đổi MK US3334",
            email="must_change_res_us3334@bluemoon.local",
            role_id=4,
            household_id=None,
            is_active=True,
            must_change_password=True,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="RESIDENT", sub=str(user.id), username=user.username, must_change_password=True)


@pytest.fixture
def orphan_resident_headers(db_session):
    user = db_session.scalar(select(User).where(User.username == "orphan_res_us3334"))
    if not user:
        user = User(
            username="orphan_res_us3334",
            password_hash=get_password_hash("ResPass123!"),
            full_name="Cư Dân Chưa Gắn Hộ",
            email="orphan_res_us3334@bluemoon.local",
            role_id=4,
            household_id=None,
            is_active=True,
            must_change_password=False,
        )
        db_session.add(user)
        db_session.commit()
    return make_headers(role="RESIDENT", sub=str(user.id), username=user.username)


# ==============================================================================
# Isolated Portal Environment Fixture
# ==============================================================================

@pytest.fixture
def portal_env(db_session):
    """Seed two isolated active households + 1 inactive household with linked RESIDENT users."""
    apt1 = Apartment(code="APT_US3334_01", floor=10, area_m2=88.5, status="ACTIVE")
    apt2 = Apartment(code="APT_US3334_02", floor=11, area_m2=72.0, status="ACTIVE")
    db_session.add_all([apt1, apt2])
    db_session.flush()

    hh1 = Household(
        household_code="HH_US3334_01",
        contact_phone="0910003301",
        contact_email="hh1.us3334@bluemoon.local",
        note="Hộ 1",
        status="ACTIVE",
    )
    hh2 = Household(
        household_code="HH_US3334_02",
        contact_phone="0910003302",
        contact_email="hh2.us3334@bluemoon.local",
        note="Hộ 2",
        status="ACTIVE",
    )
    hh_inactive = Household(
        household_code="HH_US3334_OFF",
        contact_phone="0910003303",
        status="INACTIVE",
    )
    db_session.add_all([hh1, hh2, hh_inactive])
    db_session.flush()

    db_session.add_all([
        ApartmentOccupancy(apartment_id=apt1.id, household_id=hh1.id, start_date=date(2025, 1, 1)),
        ApartmentOccupancy(apartment_id=apt2.id, household_id=hh2.id, start_date=date(2025, 1, 1)),
    ])
    db_session.flush()

    res1_head = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Chủ Hộ 1",
        date_of_birth=date(1985, 4, 10),
        gender="NAM",
        cccd="033485000001",
        phone="0910003301",
        is_head=True,
        relationship_to_head="CHỦ HỘ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res1_member = Resident(
        household_id=hh1.id,
        full_name="Trần Thành Viên 1",
        date_of_birth=date(1990, 6, 20),
        gender="NU",
        cccd="033490000002",
        phone="0910003312",
        is_head=False,
        relationship_to_head="Vợ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res1_aged14_no_cccd = Resident(
        household_id=hh1.id,
        full_name="Nguyễn Bước Qua 14",
        date_of_birth=date(2010, 1, 1),
        gender="NAM",
        cccd=None,
        is_head=False,
        relationship_to_head="Con",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    res1_deleted = Resident(
        household_id=hh1.id,
        full_name="Nhân Khẩu Đã Xóa",
        date_of_birth=date(1995, 1, 1),
        gender="NAM",
        cccd="033495000099",
        is_head=False,
        residence_status="THUONG_TRU",
        is_deleted=True,
        deleted_at=datetime.now(timezone.utc),
    )
    res2_head = Resident(
        household_id=hh2.id,
        full_name="Lê Chủ Hộ 2",
        date_of_birth=date(1982, 9, 9),
        gender="NAM",
        cccd="033482000003",
        phone="0910003302",
        is_head=True,
        relationship_to_head="CHỦ HỘ",
        residence_status="THUONG_TRU",
        is_deleted=False,
    )
    db_session.add_all([res1_head, res1_member, res1_aged14_no_cccd, res1_deleted, res2_head])
    db_session.flush()

    veh1_active = Vehicle(
        household_id=hh1.id,
        plate_number="30K-334.01",
        vehicle_type="CAR",
        brand="Mazda",
        color="Trắng",
        status="ACTIVE",
    )
    veh1_inactive = Vehicle(
        household_id=hh1.id,
        plate_number="29B1-334.99",
        vehicle_type="MOTORBIKE",
        brand="Honda",
        color="Đỏ",
        status="INACTIVE",
    )
    veh2_active = Vehicle(
        household_id=hh2.id,
        plate_number="30K-334.02",
        vehicle_type="CAR",
        brand="Toyota",
        color="Đen",
        status="ACTIVE",
    )
    db_session.add_all([veh1_active, veh1_inactive, veh2_active])
    db_session.flush()

    def _upsert_res_user(username: str, full_name: str, hh_id: int) -> User:
        u = db_session.scalar(select(User).where(User.username == username))
        if not u:
            u = User(
                username=username,
                password_hash=get_password_hash("ResPass123!"),
                full_name=full_name,
                email=f"{username}@bluemoon.local",
                role_id=4,
                household_id=hh_id,
                is_active=True,
                must_change_password=False,
            )
            db_session.add(u)
            db_session.flush()
        else:
            u.household_id = hh_id
            u.is_active = True
            u.must_change_password = False
        return u

    u_res1 = _upsert_res_user("portal_res1_us3334", "Nguyễn Chủ Hộ 1", hh1.id)
    u_res2 = _upsert_res_user("portal_res2_us3334", "Lê Chủ Hộ 2", hh2.id)
    u_res_off = _upsert_res_user("portal_res_off_us3334", "Cư Dân Hộ Tắt", hh_inactive.id)
    db_session.commit()

    yield {
        "apt1": apt1,
        "apt2": apt2,
        "hh1": hh1,
        "hh2": hh2,
        "hh_inactive": hh_inactive,
        "res1_head": res1_head,
        "res1_member": res1_member,
        "res1_aged14_no_cccd": res1_aged14_no_cccd,
        "res1_deleted": res1_deleted,
        "res2_head": res2_head,
        "veh1_active": veh1_active,
        "veh1_inactive": veh1_inactive,
        "veh2_active": veh2_active,
        "u_res1": u_res1,
        "u_res2": u_res2,
        "res1_headers": make_headers(role="RESIDENT", sub=str(u_res1.id), username=u_res1.username),
        "res2_headers": make_headers(role="RESIDENT", sub=str(u_res2.id), username=u_res2.username),
        "res_off_headers": make_headers(role="RESIDENT", sub=str(u_res_off.id), username=u_res_off.username),
    }

    # Cleanup in strict FK order
    hh_ids = [hh1.id, hh2.id, hh_inactive.id]
    apt_ids = [apt1.id, apt2.id]
    db_session.query(ProfileChangeRequest).filter(
        ProfileChangeRequest.household_id.in_(hh_ids)
    ).delete(synchronize_session=False)
    db_session.query(Vehicle).filter(Vehicle.household_id.in_(hh_ids)).delete(synchronize_session=False)
    db_session.query(Resident).filter(Resident.household_id.in_(hh_ids)).delete(synchronize_session=False)
    db_session.query(ApartmentOccupancy).filter(
        ApartmentOccupancy.household_id.in_(hh_ids)
    ).delete(synchronize_session=False)
    for u in (u_res1, u_res2, u_res_off):
        u_obj = db_session.get(User, u.id)
        if u_obj:
            u_obj.household_id = None
    db_session.flush()
    db_session.query(Household).filter(Household.id.in_(hh_ids)).delete(synchronize_session=False)
    db_session.query(Apartment).filter(Apartment.id.in_(apt_ids)).delete(synchronize_session=False)
    db_session.commit()


# ==============================================================================
# 1. AUTHENTICATION & RBAC TESTS (ALL 6 ENDPOINTS)
# ==============================================================================

class TestPortalAndChangeRequestRBAC:
    def test_unauthenticated_all_6_endpoints_return_401(self, client):
        calls = [
            ("GET", "/api/v1/portal/household", None),
            ("GET", "/api/v1/portal/change-requests", None),
            ("POST", "/api/v1/portal/change-requests", {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "x"}}),
            ("GET", "/api/v1/change-requests", None),
            ("PUT", "/api/v1/change-requests/1/approve", None),
            ("PUT", "/api/v1/change-requests/1/reject", {"reject_reason": "x"}),
        ]
        for method, url, payload in calls:
            resp = client.request(method, url, json=payload)
            assert resp.status_code == 401
            assert resp.json()["code"] == "UNAUTHENTICATED"

    def test_must_change_password_blocked_on_portal_403(self, client, must_change_resident_headers):
        for url in ("/api/v1/portal/household", "/api/v1/portal/change-requests"):
            resp = client.get(url, headers=must_change_resident_headers)
            assert resp.status_code == 403
            assert resp.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

    def test_non_resident_roles_blocked_on_portal_endpoints_403(
        self, client, admin_headers, accountant_headers, treasurer_headers
    ):
        for headers in (admin_headers, accountant_headers, treasurer_headers):
            assert client.get("/api/v1/portal/household", headers=headers).status_code == 403
            assert client.get("/api/v1/portal/change-requests", headers=headers).status_code == 403
            assert client.post(
                "/api/v1/portal/change-requests",
                json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "x"}},
                headers=headers,
            ).status_code == 403

    def test_non_admin_roles_blocked_on_change_requests_review_endpoints_403(
        self, client, portal_env, accountant_headers, treasurer_headers
    ):
        for headers in (accountant_headers, treasurer_headers, portal_env["res1_headers"]):
            assert client.get("/api/v1/change-requests", headers=headers).status_code == 403
            assert client.put("/api/v1/change-requests/1/approve", headers=headers).status_code == 403
            assert client.put(
                "/api/v1/change-requests/1/reject",
                json={"reject_reason": "nope"},
                headers=headers,
            ).status_code == 403


# ==============================================================================
# 2. US-33: PORTAL HOUSEHOLD & IDOR ISOLATION
# ==============================================================================

class TestPortalHouseholdUS33:
    def test_get_portal_household_returns_own_household_residents_and_active_vehicles(self, client, portal_env):
        resp = client.get("/api/v1/portal/household", headers=portal_env["res1_headers"])
        assert resp.status_code == 200
        body = resp.json()

        # Household details enriched
        hh = body["household"]
        assert hh["id"] == portal_env["hh1"].id
        assert hh["household_code"] == "HH_US3334_01"
        assert hh["apartment_code"] == "APT_US3334_01"
        assert hh["floor"] == 10
        assert hh["area_m2"] == 88.5
        assert hh["head_name"] == "Nguyễn Chủ Hộ 1"

        # Residents: excludes soft-deleted, head first
        res_ids = [r["id"] for r in body["residents"]]
        assert res_ids[0] == portal_env["res1_head"].id
        assert portal_env["res1_member"].id in res_ids
        assert portal_env["res1_deleted"].id not in res_ids
        assert portal_env["res2_head"].id not in res_ids

        # Vehicles (ADR-005): ONLY ACTIVE vehicles of household 1
        veh_plates = [v["plate_number"] for v in body["vehicles"]]
        assert veh_plates == ["30K-334.01"]

    def test_portal_household_ignores_spoofed_household_id_query(self, client, portal_env):
        hh2_id = portal_env["hh2"].id
        resp = client.get(f"/api/v1/portal/household?household_id={hh2_id}", headers=portal_env["res1_headers"])
        assert resp.status_code == 200
        assert resp.json()["household"]["id"] == portal_env["hh1"].id

    def test_orphan_resident_without_household_blocked_403(self, client, orphan_resident_headers):
        assert client.get("/api/v1/portal/household", headers=orphan_resident_headers).status_code == 403
        assert client.get("/api/v1/portal/change-requests", headers=orphan_resident_headers).status_code == 403
        assert client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "x"}},
            headers=orphan_resident_headers,
        ).status_code == 403


# ==============================================================================
# 3. US-34: RESIDENT SUBMITS & LISTS CHANGE REQUESTS
# ==============================================================================

class TestPortalChangeRequestsUS34:
    def test_create_all_3_request_types_and_isolate_between_households(self, client, db_session, portal_env):
        h1 = portal_env["res1_headers"]
        h2 = portal_env["res2_headers"]

        # 1. UPDATE_RESIDENT
        r1 = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": portal_env["res1_member"].id,
                "proposed_data": {"phone": "0999888777", "email": "tv1.new@bluemoon.local"},
                "evidence_files": ["  cccd_front.jpg  ", ""],
            },
            headers=h1,
        )
        assert r1.status_code == 201
        d1 = r1.json()
        assert d1["status"] == "PENDING"
        assert d1["household_id"] == portal_env["hh1"].id
        assert d1["household_code"] == "HH_US3334_01"
        assert d1["apartment_code"] == "APT_US3334_01"
        assert d1["evidence_files"] == ["cccd_front.jpg"]

        # 2. ADD_RESIDENT (child < 14 without CCCD)
        r2 = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "ADD_RESIDENT",
                "proposed_data": {
                    "full_name": "  Bé Mới Sinh  ",
                    "date_of_birth": "2024-02-15",
                    "gender": "nu",
                    "relationship_to_head": "Con",
                },
            },
            headers=h1,
        )
        assert r2.status_code == 201
        assert r2.json()["proposed_data"]["full_name"] == "Bé Mới Sinh"
        assert r2.json()["proposed_data"]["gender"] == "NU"
        assert r2.json()["evidence_files"] == []

        # 3. UPDATE_HOUSEHOLD from household 2 (with spoofed household_id ignored)
        r3 = client.post(
            "/api/v1/portal/change-requests",
            json={
                "household_id": portal_env["hh1"].id,
                "request_type": "UPDATE_HOUSEHOLD",
                "proposed_data": {"contact_phone": "0988000222", "note": "Số mới"},
            },
            headers=h2,
        )
        assert r3.status_code == 201
        assert r3.json()["household_id"] == portal_env["hh2"].id

        # Isolation check: hh1 sees 2, hh2 sees 1
        list1 = client.get("/api/v1/portal/change-requests", headers=h1)
        list2 = client.get("/api/v1/portal/change-requests", headers=h2)
        assert list1.status_code == 200 and list1.json()["total"] == 2
        assert list2.status_code == 200 and list2.json()["total"] == 1
        assert all(i["household_id"] == portal_env["hh1"].id for i in list1.json()["items"])
        assert all(i["household_id"] == portal_env["hh2"].id for i in list2.json()["items"])

        # AuditLog recorded for CREATE_CHANGE_REQUEST
        audit = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "CREATE_CHANGE_REQUEST",
                AuditLog.entity_id == str(d1["id"]),
            )
        )
        assert audit is not None

    def test_cross_household_resident_id_blocked_with_idor_audit_log(self, client, db_session, portal_env):
        h1 = portal_env["res1_headers"]
        res2_id = portal_env["res2_head"].id

        r_cross = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": res2_id,
                "proposed_data": {"phone": "0900000000"},
            },
            headers=h1,
        )
        r_missing = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": 999999,
                "proposed_data": {"phone": "0900000000"},
            },
            headers=h1,
        )
        assert r_cross.status_code == 404
        assert r_missing.status_code == 404
        assert r_cross.json()["message"] == r_missing.json()["message"]

        idor_log = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "ACCESS_DENIED",
                AuditLog.entity_type == "RESIDENT",
                AuditLog.entity_id == str(res2_id),
            )
        )
        assert idor_log is not None
        assert "IDOR attempt" in idor_log.reason

    def test_mass_assignment_and_validation_errors_rejected_400(self, client, portal_env):
        h1 = portal_env["res1_headers"]
        res1_id = portal_env["res1_member"].id

        bad_payloads = [
            # Empty proposed_data
            {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {}},
            # Missing / extraneous resident_id
            {"request_type": "UPDATE_RESIDENT", "proposed_data": {"phone": "0901234567"}},
            {"request_type": "ADD_RESIDENT", "resident_id": res1_id, "proposed_data": {"full_name": "A", "date_of_birth": "2020-01-01", "gender": "NAM"}},
            {"request_type": "UPDATE_HOUSEHOLD", "resident_id": res1_id, "proposed_data": {"note": "x"}},
            # Mass-assignment attempts
            {"request_type": "UPDATE_RESIDENT", "resident_id": res1_id, "proposed_data": {"is_head": True}},
            {"request_type": "UPDATE_RESIDENT", "resident_id": res1_id, "proposed_data": {"residence_status": "DA_CHUYEN_DI"}},
            {"request_type": "UPDATE_RESIDENT", "resident_id": res1_id, "proposed_data": {"is_deleted": True}},
            {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"household_code": "HACK"}},
            {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"status": "INACTIVE"}},
            # Adult missing CCCD / clearing CCCD / invalid format
            {"request_type": "ADD_RESIDENT", "proposed_data": {"full_name": "Adult", "date_of_birth": "1995-01-01", "gender": "NAM"}},
            {"request_type": "UPDATE_RESIDENT", "resident_id": res1_id, "proposed_data": {"cccd": ""}},
            {"request_type": "UPDATE_RESIDENT", "resident_id": res1_id, "proposed_data": {"cccd": "1234"}},
            {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"contact_email": "invalid-email"}},
            {"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "ok"}, "evidence_files": ["x" * 2049]},
        ]
        for payload in bad_payloads:
            resp = client.post("/api/v1/portal/change-requests", json=payload, headers=h1)
            assert resp.status_code == 400, f"Expected 400 for {payload}, got {resp.status_code}: {resp.text}"
            assert resp.json()["code"] == "VALIDATION_ERROR"

        # Inactive household cannot submit change requests
        r_off = client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "test"}},
            headers=portal_env["res_off_headers"],
        )
        assert r_off.status_code == 400

    def test_adr001_aged_past_14_without_cccd_allows_unrelated_field_update(self, client, portal_env):
        resp = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": portal_env["res1_aged14_no_cccd"].id,
                "proposed_data": {"phone": "0912345678"},
            },
            headers=portal_env["res1_headers"],
        )
        assert resp.status_code == 201


# ==============================================================================
# 4. US-34: ADMIN LISTS, APPROVES & REJECTS CHANGE REQUESTS
# ==============================================================================

class TestAdminChangeRequestReviewUS34:
    def test_approve_update_resident_add_resident_and_update_household_atomic(
        self, client, db_session, portal_env, admin_headers
    ):
        h1 = portal_env["res1_headers"]

        # A. UPDATE_RESIDENT
        cr_upd = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": portal_env["res1_member"].id,
                "proposed_data": {"full_name": "Trần Thành Viên Đã Sửa", "phone": "0977665544"},
            },
            headers=h1,
        ).json()
        r_app1 = client.put(f"/api/v1/change-requests/{cr_upd['id']}/approve", headers=admin_headers)
        assert r_app1.status_code == 200
        assert r_app1.json()["status"] == "APPROVED"
        assert r_app1.json()["reviewed_by"] == 1
        assert r_app1.json()["reviewed_at"] is not None

        db_session.expire_all()
        updated_res = db_session.get(Resident, portal_env["res1_member"].id)
        assert updated_res.full_name == "Trần Thành Viên Đã Sửa"
        assert updated_res.phone == "0977665544"

        # B. ADD_RESIDENT
        cr_add = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "ADD_RESIDENT",
                "proposed_data": {
                    "full_name": "Nguyễn Thành Viên Mới",
                    "date_of_birth": "2001-09-09",
                    "gender": "NAM",
                    "cccd": "033401000088",
                    "relationship_to_head": "Con",
                },
            },
            headers=h1,
        ).json()
        r_app2 = client.put(f"/api/v1/change-requests/{cr_add['id']}/approve", headers=admin_headers)
        assert r_app2.status_code == 200
        new_res_id = r_app2.json()["resident_id"]
        assert new_res_id is not None

        db_session.expire_all()
        created_res = db_session.get(Resident, new_res_id)
        assert created_res is not None
        assert created_res.full_name == "Nguyễn Thành Viên Mới"
        assert created_res.is_head is False
        assert created_res.residence_status == "THUONG_TRU"

        # C. UPDATE_HOUSEHOLD
        cr_hh = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_HOUSEHOLD",
                "proposed_data": {
                    "contact_phone": "0966554433",
                    "contact_email": "hh1.updated@bluemoon.local",
                    "note": "Đã cập nhật qua Portal",
                },
            },
            headers=h1,
        ).json()
        r_app3 = client.put(f"/api/v1/change-requests/{cr_hh['id']}/approve", headers=admin_headers)
        assert r_app3.status_code == 200
        db_session.expire_all()
        hh1_db = db_session.get(Household, portal_env["hh1"].id)
        assert hh1_db.contact_phone == "0966554433"
        assert hh1_db.contact_email == "hh1.updated@bluemoon.local"
        assert hh1_db.note == "Đã cập nhật qua Portal"

        # AuditLog verification
        approve_logs = db_session.scalars(
            select(AuditLog).where(AuditLog.action == "APPROVE_CHANGE_REQUEST")
        ).all()
        assert len(approve_logs) >= 3

    def test_approve_duplicate_cccd_returns_409_and_rolls_back(
        self, client, db_session, portal_env, admin_headers
    ):
        existing_cccd = portal_env["res2_head"].cccd
        cr = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "ADD_RESIDENT",
                "proposed_data": {
                    "full_name": "Trùng CCCD",
                    "date_of_birth": "1995-05-05",
                    "gender": "NAM",
                    "cccd": existing_cccd,
                },
            },
            headers=portal_env["res1_headers"],
        ).json()

        r_app = client.put(f"/api/v1/change-requests/{cr['id']}/approve", headers=admin_headers)
        assert r_app.status_code == 409
        assert r_app.json()["code"] == "DUPLICATE_CCCD"

        # Request must remain PENDING with no reviewer recorded
        db_session.expire_all()
        cr_db = db_session.get(ProfileChangeRequest, cr["id"])
        assert cr_db.status == "PENDING"
        assert cr_db.reviewed_by is None
        assert cr_db.reviewed_at is None

    def test_reject_change_request_requires_reason_and_preserves_original_data(
        self, client, db_session, portal_env, admin_headers
    ):
        cr = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": portal_env["res1_member"].id,
                "proposed_data": {"full_name": "Tên Bị Từ Chối"},
            },
            headers=portal_env["res1_headers"],
        ).json()

        # Missing / whitespace reason -> 400
        for bad in ({}, {"reject_reason": ""}, {"reject_reason": "   "}):
            r_bad = client.put(f"/api/v1/change-requests/{cr['id']}/reject", json=bad, headers=admin_headers)
            assert r_bad.status_code == 400
            assert r_bad.json()["code"] == "VALIDATION_ERROR"

        # Valid reject -> 200
        r_rej = client.put(
            f"/api/v1/change-requests/{cr['id']}/reject",
            json={"reject_reason": "  Ảnh giấy tờ không rõ nét  "},
            headers=admin_headers,
        )
        assert r_rej.status_code == 200
        body = r_rej.json()
        assert body["status"] == "REJECTED"
        assert body["reject_reason"] == "Ảnh giấy tờ không rõ nét"
        assert body["reviewed_by"] == 1

        # Original resident unchanged
        db_session.expire_all()
        assert db_session.get(Resident, portal_env["res1_member"].id).full_name == "Trần Thành Viên 1"

        # AuditLog recorded
        rej_log = db_session.scalar(
            select(AuditLog).where(
                AuditLog.action == "REJECT_CHANGE_REQUEST",
                AuditLog.entity_id == str(cr["id"]),
            )
        )
        assert rej_log is not None

        # Cannot re-approve or re-reject -> 409 REQUEST_ALREADY_PROCESSED
        r_again_app = client.put(f"/api/v1/change-requests/{cr['id']}/approve", headers=admin_headers)
        r_again_rej = client.put(
            f"/api/v1/change-requests/{cr['id']}/reject",
            json={"reject_reason": "Lần 2"},
            headers=admin_headers,
        )
        assert r_again_app.status_code == 409 and r_again_app.json()["code"] == "REQUEST_ALREADY_PROCESSED"
        assert r_again_rej.status_code == 409 and r_again_rej.json()["code"] == "REQUEST_ALREADY_PROCESSED"

    def test_admin_list_change_requests_filter_and_not_found(self, client, portal_env, admin_headers):
        cr1 = client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "P1"}},
            headers=portal_env["res1_headers"],
        ).json()
        cr2 = client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "P2"}},
            headers=portal_env["res2_headers"],
        ).json()
        client.put(
            f"/api/v1/change-requests/{cr2['id']}/reject",
            json={"reject_reason": "Sai thông tin"},
            headers=admin_headers,
        )

        r_pending = client.get("/api/v1/change-requests?status=PENDING", headers=admin_headers)
        r_rejected = client.get("/api/v1/change-requests?status=REJECTED", headers=admin_headers)
        assert r_pending.status_code == 200
        assert r_rejected.status_code == 200
        assert any(i["id"] == cr1["id"] and i["apartment_code"] == "APT_US3334_01" for i in r_pending.json()["items"])
        assert any(i["id"] == cr2["id"] and i["apartment_code"] == "APT_US3334_02" for i in r_rejected.json()["items"])

        # Invalid status filter -> 400
        assert client.get("/api/v1/change-requests?status=UNKNOWN", headers=admin_headers).status_code == 400

        # Nonexistent ID on approve/reject -> 404
        assert client.put("/api/v1/change-requests/999999/approve", headers=admin_headers).status_code == 404
        assert client.put(
            "/api/v1/change-requests/999999/reject",
            json={"reject_reason": "x"},
            headers=admin_headers,
        ).status_code == 404

    def test_root_and_api_v1_aliases_match(self, client, portal_env, admin_headers):
        assert client.get("/portal/household", headers=portal_env["res1_headers"]).json() == client.get(
            "/api/v1/portal/household", headers=portal_env["res1_headers"]
        ).json()
        assert client.get("/portal/change-requests", headers=portal_env["res1_headers"]).json() == client.get(
            "/api/v1/portal/change-requests", headers=portal_env["res1_headers"]
        ).json()
        assert client.get("/change-requests", headers=admin_headers).json() == client.get(
            "/api/v1/change-requests", headers=admin_headers
        ).json()

    def test_change_request_relationship_to_head_and_non_active_resident_guards(
        self, client, db_session, portal_env
    ):
        res1_headers = portal_env["res1_headers"]
        res1_head = portal_env["res1_head"]
        res1_member = portal_env["res1_member"]

        # 1. ADD_RESIDENT với relationship_to_head = CHỦ HỘ -> 400
        r_add_head = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "ADD_RESIDENT",
                "proposed_data": {
                    "full_name": "Nhân Khẩu Mới",
                    "date_of_birth": "1995-05-05",
                    "gender": "NAM",
                    "cccd": "099988877711",
                    "relationship_to_head": "Chủ hộ",
                },
            },
            headers=res1_headers,
        )
        assert r_add_head.status_code == 400 and r_add_head.json()["code"] == "VALIDATION_ERROR"

        # 2. UPDATE_RESIDENT đặt thành viên thường thành CHỦ HỘ -> 400
        r_mem_to_head = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": res1_member.id,
                "proposed_data": {"relationship_to_head": "CHU HO"},
            },
            headers=res1_headers,
        )
        assert r_mem_to_head.status_code == 400 and r_mem_to_head.json()["code"] == "VALIDATION_ERROR"

        # 3. UPDATE_RESIDENT bỏ quan hệ CHỦ HỘ của chủ hộ hiện tại -> 400
        r_head_demote = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": res1_head.id,
                "proposed_data": {"relationship_to_head": "Thành viên"},
            },
            headers=res1_headers,
        )
        assert r_head_demote.status_code == 400 and r_head_demote.json()["code"] == "VALIDATION_ERROR"

        # 4. Gửi đề nghị sửa nhân khẩu đã DA_CHUYEN_DI -> 409 INVALID_STATE_TRANSITION
        mem_obj = db_session.get(Resident, res1_member.id)
        mem_obj.residence_status = "DA_CHUYEN_DI"
        db_session.commit()

        r_moved = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": res1_member.id,
                "proposed_data": {"phone": "0901999888"},
            },
            headers=res1_headers,
        )
        assert r_moved.status_code == 409 and r_moved.json()["code"] == "INVALID_STATE_TRANSITION"

    def test_approve_change_request_blocked_when_household_inactive_or_resident_deceased(
        self, client, db_session, portal_env, admin_headers
    ):
        cr_hh = client.post(
            "/api/v1/portal/change-requests",
            json={"request_type": "UPDATE_HOUSEHOLD", "proposed_data": {"note": "Cập nhật khi INACTIVE"}},
            headers=portal_env["res1_headers"],
        ).json()
        cr_res = client.post(
            "/api/v1/portal/change-requests",
            json={
                "request_type": "UPDATE_RESIDENT",
                "resident_id": portal_env["res1_member"].id,
                "proposed_data": {"phone": "0905556667"},
            },
            headers=portal_env["res1_headers"],
        ).json()

        # Hộ thành INACTIVE trước khi Admin duyệt -> 409 HOUSEHOLD_INACTIVE
        hh1 = db_session.get(Household, portal_env["hh1"].id)
        hh1.status = "INACTIVE"
        db_session.commit()
        r_app_inactive = client.put(f"/api/v1/change-requests/{cr_hh['id']}/approve", headers=admin_headers)
        assert r_app_inactive.status_code == 409 and r_app_inactive.json()["code"] == "HOUSEHOLD_INACTIVE"

        # Khôi phục hộ ACTIVE nhưng nhân khẩu đã qua đời trước khi duyệt -> 409 INVALID_STATE_TRANSITION
        hh1.status = "ACTIVE"
        mem = db_session.get(Resident, portal_env["res1_member"].id)
        mem.residence_status = "DA_QUA_DOI"
        db_session.commit()
        r_app_dead = client.put(f"/api/v1/change-requests/{cr_res['id']}/approve", headers=admin_headers)
        assert r_app_dead.status_code == 409 and r_app_dead.json()["code"] == "INVALID_STATE_TRANSITION"
