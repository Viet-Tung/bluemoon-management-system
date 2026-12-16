"""
Kiểm thử US-01: Quản lý Căn hộ & Khai báo Hộ gia đình (Option A Streamlined Domain Suite).
RBAC 5 vai trò toàn cục và chuẩn lỗi 401/403 được bao phủ bởi test_rbac_security_matrix.py;
bộ test này tập trung toàn bộ quy tắc nghiệp vụ, schema `address`, phân tách vật lý/cư trú và tài khoản D-12.
"""

from datetime import date
import pytest
from sqlalchemy import select

from app.models.property import Apartment, ApartmentOccupancy, Household, Resident
from app.models.user import AuditLog, User


class TestApartmentsDomainUS01:
    """Kiểm thử CRUD căn hộ (`address` bắt buộc, BVA floor/area, lọc & No Hard Delete)."""

    def test_create_list_get_patch_apartment_lifecycle(self, client, db_session, auth_headers_bqt, auth_headers_accountant):
        # 1. BQT tạo căn hộ với đầy đủ trường (gồm address NOT NULL)
        payload = {
            "code": "A101-US01",
            "address": "Tầng 1, Tòa A, Chung cư BlueMoon",
            "floor": 1,
            "area_m2": 75.25,
            "note": "Căn góc hướng Đông Nam",
        }
        res_create = client.post("/api/v1/apartments", json=payload, headers=auth_headers_bqt)
        assert res_create.status_code == 201
        apt = res_create.json()
        assert apt["code"] == "A101-US01"
        assert apt["address"] == payload["address"]
        assert apt["area_m2"] == 75.25
        assert apt["status"] == "ACTIVE"

        # 2. Trùng mã căn hộ (case-insensitive) -> 409 DUPLICATE_APARTMENT_CODE
        res_dup = client.post("/api/v1/apartments", json={**payload, "code": "a101-us01"}, headers=auth_headers_bqt)
        assert res_dup.status_code == 409
        assert res_dup.json()["code"] == "DUPLICATE_APARTMENT_CODE"

        # 3. ACCOUNTANT có quyền đọc danh sách và chi tiết căn hộ
        res_list = client.get("/api/v1/apartments?floor=1&status=ACTIVE", headers=auth_headers_accountant)
        assert res_list.status_code == 200
        assert any(item["id"] == apt["id"] for item in res_list.json()["items"])

        res_get = client.get(f"/api/v1/apartments/{apt['id']}", headers=auth_headers_accountant)
        assert res_get.status_code == 200
        assert res_get.json()["address"] == payload["address"]

        # 4. Cập nhật thông tin căn hộ & chuyển INACTIVE (không xóa vật lý)
        res_patch = client.patch(
            f"/api/v1/apartments/{apt['id']}",
            json={"area_m2": 78.5, "address": "Tầng 1, Tòa A (Sửa)", "status": "INACTIVE"},
            headers=auth_headers_bqt,
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["status"] == "INACTIVE"
        assert res_patch.json()["area_m2"] == 78.5
        assert db_session.get(Apartment, apt["id"]) is not None

    @pytest.mark.parametrize("bad_field", [
        {"code": "", "address": "Tầng 1", "floor": 1, "area_m2": 50},
        {"code": "BAD02", "address": " ", "floor": 1, "area_m2": 50},
        {"code": "BAD03", "address": "Tầng 1", "floor": -1, "area_m2": 50},
        {"code": "BAD04", "address": "Tầng 1", "floor": 1, "area_m2": 0},
        {"code": "BAD05", "address": "Tầng 1", "floor": 1, "area_m2": -10},
    ])
    def test_apartment_boundary_validation_errors(self, client, auth_headers_bqt, bad_field):
        res = client.post("/api/v1/apartments", json=bad_field, headers=auth_headers_bqt)
        assert res.status_code in (400, 422)

    def test_patch_apartment_inactive_blocked_while_occupied(self, client, db_session, auth_headers_bqt):
        apt = Apartment(code="OCC-APT-01", address="Tầng 2, Tòa A", floor=2, area_m2=70.0, status="ACTIVE")
        hh = Household(household_code="OCC-HH-01", status="ACTIVE")
        db_session.add_all([apt, hh])
        db_session.flush()
        db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2026, 1, 1)))
        db_session.commit()

        res = client.patch(f"/api/v1/apartments/{apt.id}", json={"status": "INACTIVE"}, headers=auth_headers_bqt)
        assert res.status_code == 409
        assert res.json()["code"] == "APARTMENT_OCCUPIED"


class TestHouseholdsDomainUS01:
    """Kiểm thử tạo hộ, occupancy trống, cấp tài khoản D-12 và kiểm tra D-08."""

    def test_create_household_assigns_occupancy_and_provisions_resident_account(self, client, db_session, auth_headers_bqt, auth_headers_accountant):
        res_apt = client.post(
            "/api/v1/apartments",
            json={"code": "B1204", "address": "Tầng 12, Tòa B", "floor": 12, "area_m2": 90.0},
            headers=auth_headers_bqt,
        )
        apt_id = res_apt.json()["id"]

        payload = {
            "household_code": "HO-B1204",
            "apartment_id": apt_id,
            "occupancy_start_date": "2026-10-01",
            "contact_phone": "0912345678",
            "contact_email": "chuho.b1204@bluemoon.vn",
            "head": {
                "full_name": "Nguyễn Văn Hùng",
                "date_of_birth": "1985-03-20",
                "gender": "NAM",
                "cccd": "001085001234",
                "permanent_address": "120 Hoàng Quốc Việt, Hà Nội",
            },
        }
        res_hh = client.post("/api/v1/households", json=payload, headers=auth_headers_bqt)
        assert res_hh.status_code == 201
        data = res_hh.json()
        assert data["household_code"] == "HO-B1204"
        assert data["apartment_id"] == apt_id
        assert data["apartment_code"] == "B1204"
        assert data["area_m2"] == 90.0
        assert data["head_name"] == "Nguyễn Văn Hùng"
        assert data["resident_account"]["username"]
        assert data["resident_account"]["temporary_password"]
        db_user = db_session.scalar(select(User).where(User.username == data["resident_account"]["username"]))
        assert db_user is not None and db_user.must_change_password is True

        # Kiểm chứng tài khoản cư dân đăng nhập được bằng mật khẩu tạm và buộc đổi mật khẩu
        login_res = client.post(
            "/api/v1/auth/login",
            json={"username": data["resident_account"]["username"], "password": data["resident_account"]["temporary_password"]},
        )
        assert login_res.status_code == 200
        assert login_res.json()["user"]["must_change_password"] is True

        # Không được tạo hộ thứ 2 vào căn hộ đang có cư dân -> 409 APARTMENT_OCCUPIED
        dup_apt_res = client.post(
            "/api/v1/households",
            json={
                "household_code": "HO-B1204-DUP",
                "apartment_id": apt_id,
                "contact_phone": "0909998887",
                "head": {
                    "full_name": "Chủ Khác",
                    "date_of_birth": "1990-01-01",
                    "gender": "NU",
                    "cccd": "001090009988",
                    "permanent_address": "Hà Nội",
                },
            },
            headers=auth_headers_bqt,
        )
        assert dup_apt_res.status_code == 409
        assert dup_apt_res.json()["code"] == "APARTMENT_OCCUPIED"

        # ACCOUNTANT đọc được hộ gia đình
        assert client.get(f"/api/v1/households/{data['id']}", headers=auth_headers_accountant).status_code == 200

        # Kiểm tra AuditLog CREATE_HOUSEHOLD không rò rỉ mật khẩu tạm
        audit = db_session.scalar(select(AuditLog).where(AuditLog.action == "CREATE_HOUSEHOLD", AuditLog.entity_id == str(data["id"])))
        assert audit is not None
        assert data["resident_account"]["temporary_password"] not in str(audit.new_value)

    def test_create_household_rejects_inactive_apartment_and_duplicate_cccd_and_code(self, client, db_session, auth_headers_bqt):
        apt_off = Apartment(code="OFF-01", address="Tầng 1, Off", floor=1, area_m2=60.0, status="INACTIVE")
        apt_ok1 = Apartment(code="OK-01", address="Tầng 2, Ok1", floor=2, area_m2=60.0, status="ACTIVE")
        apt_ok2 = Apartment(code="OK-02", address="Tầng 2, Ok2", floor=2, area_m2=60.0, status="ACTIVE")
        db_session.add_all([apt_off, apt_ok1, apt_ok2])
        db_session.commit()

        base_head = {
            "full_name": "Trần Thanh Bình",
            "date_of_birth": "1988-08-08",
            "gender": "NAM",
            "cccd": "001088005555",
            "permanent_address": "Hà Nội",
        }
        # Căn hộ INACTIVE -> 400 VALIDATION_ERROR
        r_off = client.post(
            "/api/v1/households",
            json={"household_code": "HO-OFF", "apartment_id": apt_off.id, "contact_phone": "0911111111", "head": base_head},
            headers=auth_headers_bqt,
        )
        assert r_off.status_code == 400

        # Tạo hộ 1 thành công
        assert client.post(
            "/api/v1/households",
            json={"household_code": "HO-OK-1", "apartment_id": apt_ok1.id, "contact_phone": "0911111112", "head": base_head},
            headers=auth_headers_bqt,
        ).status_code == 201

        # Trùng mã hộ -> 409 DUPLICATE_HOUSEHOLD_CODE
        r_dup_code = client.post(
            "/api/v1/households",
            json={"household_code": "ho-ok-1", "apartment_id": apt_ok2.id, "contact_phone": "0911111113", "head": {**base_head, "cccd": "001088005556"}},
            headers=auth_headers_bqt,
        )
        assert r_dup_code.status_code == 409
        assert r_dup_code.json()["code"] == "DUPLICATE_HOUSEHOLD_CODE"

        # Trùng CCCD -> 409 DUPLICATE_CCCD
        r_dup_cccd = client.post(
            "/api/v1/households",
            json={"household_code": "HO-OK-2", "apartment_id": apt_ok2.id, "contact_phone": "0911111114", "head": base_head},
            headers=auth_headers_bqt,
        )
        assert r_dup_cccd.status_code == 409
        assert r_dup_cccd.json()["code"] == "DUPLICATE_CCCD"
