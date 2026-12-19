"""Black-box tests for US-05 & US-06: Resident CRUD & soft delete (AC-05.1..AC-06.3)."""

from datetime import date, timedelta
import itertools
import pytest

from app.core.security import create_access_token
from app.models.property import Apartment, Household, Resident
from app.models.user import AuditLog

_id_gen = itertools.count(10000)
_cccd_gen = itertools.count(100000000)


def gen_cccd(digits: int = 12) -> str:
    """Generate a unique valid CCCD/CMND digit string."""
    return str(next(_cccd_gen)).zfill(digits)


def build_resident_payload(**overrides) -> dict:
    payload = {
        "full_name": "Nguyễn Văn Mẫu",
        "permanent_address": "Hà Nội",
        "date_of_birth": "1995-10-20",
        "gender": "NAM",
        "cccd": gen_cccd(12),
        "relationship_to_head": "CON",
        "is_head": False,
    }
    payload.update(overrides)
    return payload


# ==============================================================================
# FIXTURES
# ==============================================================================

@pytest.fixture
def auth_headers_accountant():
    token = create_access_token({
        "sub": "2",
        "username": "accountant_test",
        "role": "ACCOUNTANT",
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_resident_custom():
    token = create_access_token({
        "sub": "3",
        "username": "resident_101",
        "role": "RESIDENT",
        "household_id": 101,
        "must_change_password": False,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def household_factory(db_session):
    """Create isolated apartment + household (+ optional head resident) via ORM."""
    def _create(status="ACTIVE", with_head=True):
        idx = next(_id_gen)
        apt = Apartment(
            code=f"P.TEST.{idx}",
            address=f"Tầng 5, P.{idx}",
            floor=5,
            area_m2=65.0,
            status="ACTIVE",
            note="Test Apartment",
        )
        db_session.add(apt)
        db_session.flush()

        hh = Household(
            household_code=f"HO-TEST-{idx}",
            status=status,
            contact_phone="0912345678",
            contact_email="test@bluemoon.local",
        )
        db_session.add(hh)
        db_session.flush()

        head_id = None
        if with_head:
            res = Resident(
                household_id=hh.id,
                full_name="Chủ Hộ Mẫu",
                date_of_birth=date(1985, 5, 15),
                gender="NAM",
                cccd=gen_cccd(12),
                is_head=True,
                residence_status="THUONG_TRU",
                is_deleted=False,
            )
            db_session.add(res)
            db_session.flush()
            head_id = res.id

        db_session.commit()
        return {"household_id": hh.id, "apartment_id": apt.id, "head_id": head_id}

    return _create


# ==============================================================================
# 1. POST /households/{id}/residents (US-05)
# ==============================================================================

class TestCreateResident:
    """Create resident rules, validations, conflicts, audit log, and RBAC."""

    @pytest.mark.parametrize("with_head, overrides, expect_cccd_none", [
        (
            True,
            {
                "full_name": "Nguyễn Văn An",
                "phone": "0987654321",
                "email": "an.nguyen@example.com",
                "relationship_to_head": "CON",
                "is_head": False,
            },
            False,
        ),
        (
            True,
            {
                "full_name": "Trần Thị Mai",
                "date_of_birth": "1990-01-01",
                "gender": "NU",
                "cccd_digits": 9,
                "relationship_to_head": "VỢ",
                "is_head": False,
            },
            False,
        ),
        (
            True,
            {
                "full_name": "Nguyễn Bé Con",
                "date_of_birth": str(date.today() - timedelta(days=365 * 5)),
                "cccd": None,
                "no_cccd_reason": "Trẻ dưới 14 tuổi chưa cấp CCCD",
                "is_head": False,
            },
            True,
        ),
        (
            True,
            {
                "full_name": "Nguyễn Bé Lớn",
                "date_of_birth": str(date.today() - timedelta(days=365 * 10)),
                "gender": "NU",
                "is_head": False,
            },
            False,
        ),
        (
            False,
            {
                "full_name": "Lê Văn Chủ Hộ",
                "date_of_birth": "1980-04-12",
                "relationship_to_head": "CHỦ HỘ",
                "is_head": True,
            },
            False,
        ),
    ])
    def test_ac05_1_ac05_3_create_resident_valid_variants(
        self, client, auth_headers_bqt, household_factory, db_session, with_head, overrides, expect_cccd_none
    ):
        """AC-05.1 / AC-05.3: Valid 12-digit CCCD, 9-digit CMND, child <14 with/without CCCD, and head creation succeed with AuditLog."""
        opts = dict(overrides)
        digits = opts.pop("cccd_digits", 12)
        if "cccd" not in opts:
            opts["cccd"] = gen_cccd(digits)
        payload = build_resident_payload(**opts)

        h = household_factory(with_head=with_head)
        resp = client.post(f"/api/v1/households/{h['household_id']}/residents", json=payload, headers=auth_headers_bqt)
        assert resp.status_code == 201
        data = resp.json()
        assert data["full_name"] == payload["full_name"]
        assert (data["cccd"] is None) if expect_cccd_none else (data["cccd"] == payload["cccd"])
        assert data["relationship_to_head"] == payload["relationship_to_head"]
        assert data["is_head"] is payload["is_head"]
        assert data["residence_status"] == "THUONG_TRU"
        assert data["is_deleted"] is False

        audit = db_session.query(AuditLog).filter(
            AuditLog.entity_type == "RESIDENT",
            AuditLog.entity_id == str(data["id"]),
            AuditLog.action == "CREATE_RESIDENT",
        ).first()
        assert audit is not None
        assert audit.new_value["full_name"] == payload["full_name"]

    @pytest.mark.parametrize("overrides, expected_msg_substr", [
        ({"full_name": "Lê Trưởng Thành", "date_of_birth": "2000-01-01", "cccd": None}, "14 tuổi"),
        ({"full_name": "Người Tương Lai", "date_of_birth": str(date.today() + timedelta(days=10)), "cccd": None}, "ngày hiện tại"),
        ({"full_name": "     ", "date_of_birth": "1998-05-05"}, None),
        ({"full_name": "Phạm Văn Sai", "date_of_birth": "1999-09-09", "cccd": "12345ABCDE"}, None),
    ])
    def test_ac05_3_create_resident_validation_errors_400(
        self, client, auth_headers_bqt, household_factory, overrides, expected_msg_substr
    ):
        """AC-05.3: Adult missing CCCD, future DOB, blank name, and invalid CCCD format return 400 VALIDATION_ERROR."""
        h = household_factory()
        resp = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(**overrides),
            headers=auth_headers_bqt,
        )
        assert resp.status_code == 400
        data = resp.json()
        assert data["code"] == "VALIDATION_ERROR"
        if expected_msg_substr:
            assert expected_msg_substr in data["message"]

    def test_ac05_1_ac05_2_create_resident_conflict_and_not_found(self, client, auth_headers_bqt, household_factory):
        """AC-05.1 / AC-05.2: Reject missing household (404), duplicate head (409), and duplicate CCCD across households (409)."""
        r_404 = client.post("/api/v1/households/999999/residents", json=build_resident_payload(), headers=auth_headers_bqt)
        assert r_404.status_code == 404
        assert r_404.json()["code"] == "NOT_FOUND"

        h1 = household_factory(with_head=True)
        r_head = client.post(
            f"/api/v1/households/{h1['household_id']}/residents",
            json=build_resident_payload(full_name="Chủ Hộ Thứ Hai", relationship_to_head="Chủ hộ", is_head=True),
            headers=auth_headers_bqt,
        )
        assert r_head.status_code == 409
        assert r_head.json()["code"] == "HEAD_ALREADY_EXISTS"

        h2 = household_factory()
        shared_cccd = gen_cccd(12)
        assert client.post(
            f"/api/v1/households/{h1['household_id']}/residents",
            json=build_resident_payload(full_name="Người Thứ Nhất", cccd=shared_cccd),
            headers=auth_headers_bqt,
        ).status_code == 201
        r_dup = client.post(
            f"/api/v1/households/{h2['household_id']}/residents",
            json=build_resident_payload(full_name="Người Thứ Hai", gender="NU", cccd=shared_cccd),
            headers=auth_headers_bqt,
        )
        assert r_dup.status_code == 409
        assert r_dup.json()["code"] == "DUPLICATE_CCCD"

    def test_create_resident_rbac_forbidden_for_non_admin(
        self, client, auth_headers_accountant, auth_headers_resident_custom, household_factory
    ):
        """RBAC: ACCOUNTANT and RESIDENT cannot create residents (403 FORBIDDEN)."""
        h = household_factory()
        payload = build_resident_payload(full_name="Test Quyền", date_of_birth="1991-01-01")
        assert client.post(f"/api/v1/households/{h['household_id']}/residents", json=payload, headers=auth_headers_accountant).status_code == 403
        assert client.post(f"/api/v1/households/{h['household_id']}/residents", json=payload, headers=auth_headers_resident_custom).status_code == 403


# ==============================================================================
# 2. GET /households/{id}/residents & GET /residents/{id} (US-06)
# ==============================================================================

class TestListAndGetResidents:
    """List ordering, pagination, soft-delete filter, detail lookup, and RBAC."""

    def test_ac06_1_list_residents_ordering_pagination_and_soft_delete(self, client, auth_headers_bqt, household_factory):
        """AC-06.1: Head appears first, pagination works, and soft-deleted residents require include_deleted=true."""
        h = household_factory(with_head=True)
        created_ids = []
        for i in range(3):
            r = client.post(
                f"/api/v1/households/{h['household_id']}/residents",
                json=build_resident_payload(full_name=f"Thành Viên {i}", date_of_birth="2001-01-01"),
                headers=auth_headers_bqt,
            )
            assert r.status_code == 201
            created_ids.append(r.json()["id"])

        # Head first & total count
        r_all = client.get(f"/api/v1/households/{h['household_id']}/residents", headers=auth_headers_bqt)
        assert r_all.status_code == 200
        items = r_all.json()["items"]
        assert len(items) == 4
        assert items[0]["is_head"] is True
        assert all(it["is_head"] is False for it in items[1:])

        # Pagination
        r_page = client.get(f"/api/v1/households/{h['household_id']}/residents?page=1&page_size=2", headers=auth_headers_bqt)
        assert r_page.status_code == 200
        page_data = r_page.json()
        assert (len(page_data["items"]), page_data["total"], page_data["page"], page_data["page_size"]) == (2, 4, 1, 2)

        # Soft-delete visibility
        del_id = created_ids[0]
        assert client.delete(f"/api/v1/residents/{del_id}", headers=auth_headers_bqt).status_code == 204
        r_default = client.get(f"/api/v1/households/{h['household_id']}/residents", headers=auth_headers_bqt)
        assert del_id not in [it["id"] for it in r_default.json()["items"]]
        r_inc = client.get(f"/api/v1/households/{h['household_id']}/residents?include_deleted=true", headers=auth_headers_bqt)
        assert del_id in [it["id"] for it in r_inc.json()["items"]]

    def test_ac06_1_get_resident_detail_and_not_found(self, client, auth_headers_bqt, household_factory):
        """AC-06.1: Detail succeeds for active resident and returns 404 for missing household/resident or deleted resident."""
        assert client.get("/api/v1/households/888888/residents", headers=auth_headers_bqt).status_code == 404
        r_missing = client.get("/api/v1/residents/777777", headers=auth_headers_bqt)
        assert r_missing.status_code == 404
        assert r_missing.json()["code"] == "NOT_FOUND"

        h = household_factory(with_head=True)
        r_head = client.get(f"/api/v1/residents/{h['head_id']}", headers=auth_headers_bqt)
        assert r_head.status_code == 200
        assert r_head.json()["id"] == h["head_id"]

        mem_id = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(full_name="Tạm Thời", date_of_birth="1997-07-07"),
            headers=auth_headers_bqt,
        ).json()["id"]
        assert client.delete(f"/api/v1/residents/{mem_id}", headers=auth_headers_bqt).status_code == 204
        r_del = client.get(f"/api/v1/residents/{mem_id}", headers=auth_headers_bqt)
        assert r_del.status_code == 404
        assert r_del.json()["code"] == "NOT_FOUND"

    def test_read_residents_rbac_admin_allowed_accountant_forbidden(
        self, client, auth_headers_bqt, auth_headers_accountant, household_factory
    ):
        """RBAC: ADMIN can list and view resident details (200); ACCOUNTANT receives 403 FORBIDDEN."""
        h = household_factory(with_head=True)
        assert client.get(f"/api/v1/households/{h['household_id']}/residents", headers=auth_headers_bqt).status_code == 200
        assert client.get(f"/api/v1/residents/{h['head_id']}", headers=auth_headers_bqt).status_code == 200

        r_list_acc = client.get(f"/api/v1/households/{h['household_id']}/residents", headers=auth_headers_accountant)
        assert r_list_acc.status_code == 403
        assert r_list_acc.json()["code"] == "FORBIDDEN"

        r_det_acc = client.get(f"/api/v1/residents/{h['head_id']}", headers=auth_headers_accountant)
        assert r_det_acc.status_code == 403
        assert r_det_acc.json()["code"] == "FORBIDDEN"


# ==============================================================================
# 3. PATCH /residents/{id} (US-06)
# ==============================================================================

class TestUpdateResident:
    """Update resident info, CCCD conflict rules, age-14 edge cases, AuditLog, and RBAC."""

    def test_ac06_1_update_resident_info_and_cccd_success(self, client, auth_headers_bqt, household_factory, db_session):
        """AC-06.1: Update basic fields with AuditLog, update to new valid CCCD, and re-submit same CCCD without 409."""
        h = household_factory()
        orig_cccd = gen_cccd(12)
        rid = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(
                full_name="Tên Cũ",
                date_of_birth="1993-03-03",
                cccd=orig_cccd,
                phone="0911111111",
                email="old@example.com",
            ),
            headers=auth_headers_bqt,
        ).json()["id"]

        # Basic fields + AuditLog
        r_basic = client.patch(
            f"/api/v1/residents/{rid}",
            json={
                "full_name": "Tên Đã Đổi Mới",
                "permanent_address": "Hà Nội",
                "relationship_to_head": "CON",
                "phone": "0999999999",
                "email": "new@example.com",
            },
            headers=auth_headers_bqt,
        )
        assert r_basic.status_code == 200
        assert (r_basic.json()["full_name"], r_basic.json()["phone"], r_basic.json()["email"]) == (
            "Tên Đã Đổi Mới", "0999999999", "new@example.com",
        )
        audit = db_session.query(AuditLog).filter(
            AuditLog.entity_type == "RESIDENT",
            AuditLog.entity_id == str(rid),
            AuditLog.action == "UPDATE_RESIDENT",
        ).first()
        assert audit is not None
        assert audit.old_value["full_name"] == "Tên Cũ"
        assert audit.new_value["full_name"] == "Tên Đã Đổi Mới"

        # Same CCCD does not conflict
        r_same = client.patch(
            f"/api/v1/residents/{rid}",
            json={"cccd": orig_cccd, "full_name": "Tên Mới"},
            headers=auth_headers_bqt,
        )
        assert r_same.status_code == 200
        assert r_same.json()["cccd"] == orig_cccd

        # New valid CCCD succeeds
        new_cccd = gen_cccd(12)
        r_new = client.patch(f"/api/v1/residents/{rid}", json={"cccd": new_cccd}, headers=auth_headers_bqt)
        assert r_new.status_code == 200
        assert r_new.json()["cccd"] == new_cccd

    def test_ac05_2_ac05_3_update_resident_validation_and_conflicts(
        self, client, auth_headers_bqt, household_factory, db_session
    ):
        """AC-05.2 / AC-05.3: Duplicate CCCD (409), child->adult/clearing CCCD (400), and aged-past-14 unrelated field edits."""
        h = household_factory()
        other_cccd = gen_cccd(12)
        client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(full_name="Người 1", date_of_birth="1990-01-01", cccd=other_cccd),
            headers=auth_headers_bqt,
        )
        adult = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(full_name="Người 2", date_of_birth="1991-01-01", gender="NU"),
            headers=auth_headers_bqt,
        ).json()

        r_dup = client.patch(f"/api/v1/residents/{adult['id']}", json={"cccd": other_cccd}, headers=auth_headers_bqt)
        assert r_dup.status_code == 409
        assert r_dup.json()["code"] == "DUPLICATE_CCCD"

        r_clear = client.patch(f"/api/v1/residents/{adult['id']}", json={"cccd": None}, headers=auth_headers_bqt)
        assert r_clear.status_code == 400
        assert r_clear.json()["code"] == "VALIDATION_ERROR"

        child = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(
                full_name="Bé Năm Tuổi",
                date_of_birth=str(date.today() - timedelta(days=365 * 5)),
                cccd=None,
                no_cccd_reason="Trẻ dưới 14 tuổi chưa cấp CCCD",
            ),
            headers=auth_headers_bqt,
        ).json()
        r_age = client.patch(f"/api/v1/residents/{child['id']}", json={"date_of_birth": "2004-01-01"}, headers=auth_headers_bqt)
        assert r_age.status_code == 400
        assert r_age.json()["code"] == "VALIDATION_ERROR"
        assert "14 tuổi" in r_age.json()["message"]

        # Resident aged past 14 without CCCD can update unrelated fields, but not cccd=None or dob
        aged = Resident(
            household_id=h["household_id"],
            full_name="Thiếu Niên 15 Tuổi",
            date_of_birth=date.today() - timedelta(days=365 * 15 + 10),
            gender="NAM",
            cccd=None,
            phone="0901112222",
            relationship_to_head="Con",
            is_head=False,
            residence_status="THUONG_TRU",
            is_deleted=False,
        )
        db_session.add(aged)
        db_session.commit()
        db_session.refresh(aged)

        ok_resp = client.patch(
            f"/api/v1/residents/{aged.id}",
            json={"phone": "0909888777", "relationship_to_head": "Cháu"},
            headers=auth_headers_bqt,
        )
        assert ok_resp.status_code == 200
        assert (ok_resp.json()["phone"], ok_resp.json()["cccd"]) == ("0909888777", None)

        assert client.patch(f"/api/v1/residents/{aged.id}", json={"cccd": None}, headers=auth_headers_bqt).status_code == 400
        assert client.patch(f"/api/v1/residents/{aged.id}", json={"date_of_birth": "2010-05-05"}, headers=auth_headers_bqt).status_code == 400

    def test_update_resident_rbac_forbidden_for_accountant(self, client, auth_headers_accountant, household_factory):
        """RBAC: ACCOUNTANT cannot update resident details (403 FORBIDDEN)."""
        h = household_factory()
        assert client.patch(
            f"/api/v1/residents/{h['head_id']}", json={"full_name": "Đổi Lén"}, headers=auth_headers_accountant
        ).status_code == 403


# ==============================================================================
# 4. DELETE /residents/{id} (US-06)
# ==============================================================================

class TestDeleteResident:
    """Soft-delete resident, AuditLog, head guard, and RBAC."""

    def test_ac06_3_delete_member_soft_deletes_with_audit_and_redelete_404(
        self, client, auth_headers_bqt, household_factory, db_session
    ):
        """AC-06.3: Soft-deleting a member returns 204, sets is_deleted/deleted_at, logs DELETE_RESIDENT, and re-delete returns 404."""
        h = household_factory()
        rid = client.post(
            f"/api/v1/households/{h['household_id']}/residents",
            json=build_resident_payload(full_name="Thành Viên Thường", date_of_birth="1999-12-12"),
            headers=auth_headers_bqt,
        ).json()["id"]

        assert client.delete(f"/api/v1/residents/{rid}", headers=auth_headers_bqt).status_code == 204
        res = db_session.query(Resident).filter(Resident.id == rid).first()
        assert res.is_deleted is True
        assert res.deleted_at is not None

        audit = db_session.query(AuditLog).filter(
            AuditLog.entity_type == "RESIDENT",
            AuditLog.entity_id == str(rid),
            AuditLog.action == "DELETE_RESIDENT",
        ).first()
        assert audit is not None
        assert audit.new_value == {"is_deleted": True}

        r2 = client.delete(f"/api/v1/residents/{rid}", headers=auth_headers_bqt)
        assert r2.status_code == 404
        assert r2.json()["code"] == "NOT_FOUND"

    def test_ac06_2_delete_head_conflict_and_rbac(
        self, client, auth_headers_bqt, auth_headers_accountant, household_factory
    ):
        """AC-06.2: Active household head cannot be deleted (409 CANNOT_DELETE_HEAD); ACCOUNTANT receives 403."""
        h = household_factory(status="ACTIVE", with_head=True)
        r_head = client.delete(f"/api/v1/residents/{h['head_id']}", headers=auth_headers_bqt)
        assert r_head.status_code == 409
        assert r_head.json()["code"] == "CANNOT_DELETE_HEAD"
        assert "Chủ hộ" in r_head.json()["message"]

        assert client.delete(f"/api/v1/residents/{h['head_id']}", headers=auth_headers_accountant).status_code == 403
