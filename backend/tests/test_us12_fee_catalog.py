"""
Kiểm thử US-12: Khởi tạo & Cập nhật Danh mục Khoản thu (Option A Streamlined).
RBAC 5 vai trò được bao phủ bởi test_rbac_security_matrix.py.
"""

from datetime import date
from decimal import Decimal
import pytest

from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.fee import FeeType, ServiceProvider
from app.models.property import Apartment, Household


class TestFeeCatalogUS12:
    """Kiểm thử nghiệp vụ danh mục khoản thu: `ACCOUNTANT` tạo/sửa, `BQT` xem, `is_mandatory`, `FEE_TYPE_IN_USE`."""

    def test_create_list_get_and_uniqueness_constraints(self, client, auth_headers_accountant, auth_headers_bqt):
        payload = {
            "code": "phi_ql_26",
            "name": "Phí Quản lý Chung cư",
            "fee_group": "MANAGEMENT",
            "calc_method": "PER_M2",
            "unit_label": "m2",
            "cycle": "MONTHLY",
            "due_day": 10,
            "is_pass_through": False,
            "is_mandatory": True,
            "description": "Phí quản lý vận hành hằng tháng",
        }
        res = client.post("/api/v1/fee-types", json=payload, headers=auth_headers_accountant)
        assert res.status_code == 201
        created = res.json()
        assert created["code"] == "PHI_QL_26"
        assert created["is_mandatory"] is True

        # Trùng code & trùng name -> 409
        r_dup_code = client.post("/api/v1/fee-types", json={**payload, "name": "Tên khác"}, headers=auth_headers_accountant)
        assert r_dup_code.status_code == 409
        assert r_dup_code.json()["code"] == "DUPLICATE_FEE_CODE"

        r_dup_name = client.post("/api/v1/fee-types", json={**payload, "code": "OTHER_CODE", "name": "phí quản lý chung cư"}, headers=auth_headers_accountant)
        assert r_dup_name.status_code == 409
        assert r_dup_name.json()["code"] == "DUPLICATE_FEE_NAME"

        # BQT đọc được danh sách và chi tiết
        assert client.get(f"/api/v1/fee-types?fee_group=MANAGEMENT", headers=auth_headers_bqt).status_code == 200
        assert client.get(f"/api/v1/fee-types/{created['id']}", headers=auth_headers_bqt).status_code == 200

    def test_per_vehicle_requires_vehicle_type_and_rejects_invalid_provider(self, client, db_session, auth_headers_accountant):
        res_no_vt = client.post(
            "/api/v1/fee-types",
            json={"code": "PARK_BAD", "name": "Gửi xe thiếu loại", "fee_group": "PARKING", "calc_method": "PER_VEHICLE", "unit_label": "xe"},
            headers=auth_headers_accountant,
        )
        assert res_no_vt.status_code == 400

        res_ok_bike = client.post(
            "/api/v1/fee-types",
            json={"code": "PARK_BIKE", "name": "Gửi xe đạp", "fee_group": "PARKING", "calc_method": "PER_VEHICLE", "vehicle_type": "BICYCLE", "unit_label": "xe"},
            headers=auth_headers_accountant,
        )
        assert res_ok_bike.status_code == 201
        assert res_ok_bike.json()["vehicle_type"] == "BICYCLE"

        # Nhà cung cấp ngừng hoạt động -> 400 VALIDATION_ERROR
        inactive_prov = ServiceProvider(name="NCC Tạm Dừng", service_type="OTHER", is_active=False)
        db_session.add(inactive_prov)
        db_session.commit()
        res_bad_prov = client.post(
            "/api/v1/fee-types",
            json={"code": "UTIL_BAD", "name": "Thu hộ lỗi", "fee_group": "UTILITY", "calc_method": "METERED", "unit_label": "kWh", "is_pass_through": True, "provider_id": inactive_prov.id},
            headers=auth_headers_accountant,
        )
        assert res_bad_prov.status_code == 400

    def test_patch_fee_type_enforces_in_use_guard_and_supports_provider_unlink(self, client, db_session, auth_headers_accountant):
        prov = ServiceProvider(name="EVN", service_type="ELECTRIC", is_active=True)
        apt = Apartment(code="A-FEE1", address="Tầng 1", floor=1, area_m2=60.0, status="ACTIVE")
        hh = Household(household_code="HO-FEE1", status="ACTIVE")
        bp = BillingPeriod(period_month=date(2026, 11, 1), name="Kỳ 11/26", cycle="MONTHLY", due_date=date(2026, 11, 20), status="OPEN")
        fee = FeeType(code="FEE_USED", name="Phí Đã Dùng", fee_group="MANAGEMENT", calc_method="PER_M2", unit_label="m2", is_mandatory=True, status="ACTIVE")
        db_session.add_all([prov, apt, hh, bp, fee])
        db_session.flush()
        fee.provider_id = prov.id
        inv = Invoice(
            billing_period_id=bp.id, household_id=hh.id, apartment_id=apt.id,
            apartment_area=Decimal("60"), fee_amount=Decimal("300000"), discount_amount=Decimal("0"),
            previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("300000"), paid_amount=Decimal("0"), status="UNPAID",
        )
        db_session.add(inv)
        db_session.flush()
        db_session.add(InvoiceItem(
            invoice_id=inv.id, fee_type_id=fee.id, quantity=Decimal("60"), unit_price=Decimal("5000"),
            gross_amount=Decimal("300000"), discount_amount=Decimal("0"), net_amount=Decimal("300000"),
            credit_applied=Decimal("0"), paid_amount=Decimal("0"),
        ))
        db_session.commit()

        # Đổi code hoặc calc_method khi đã phát sinh InvoiceItem -> 409 FEE_TYPE_IN_USE
        r_code = client.patch(f"/api/v1/fee-types/{fee.id}", json={"code": "NEW_CODE"}, headers=auth_headers_accountant)
        assert r_code.status_code == 409
        assert r_code.json()["code"] == "FEE_TYPE_IN_USE"

        r_calc = client.patch(f"/api/v1/fee-types/{fee.id}", json={"calc_method": "PER_HOUSEHOLD"}, headers=auth_headers_accountant)
        assert r_calc.status_code == 409
        assert r_calc.json()["code"] == "FEE_TYPE_IN_USE"

        # Cho phép đổi mô tả và gỡ provider_id: null (TD-06 PA 3)
        r_ok = client.patch(
            f"/api/v1/fee-types/{fee.id}",
            json={"description": "Mô tả cập nhật", "provider_id": None},
            headers=auth_headers_accountant,
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["description"] == "Mô tả cập nhật"
        assert r_ok.json()["provider_id"] is None
