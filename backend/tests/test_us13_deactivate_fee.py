"""
Kiểm thử US-13: Ngừng áp dụng khoản thu không xóa vật lý (Option A Streamlined).
RBAC 5 vai trò được bao phủ bởi test_rbac_security_matrix.py.
"""

from sqlalchemy import select

from app.models.fee import FeeType
from app.models.user import AuditLog


def test_deactivate_fee_type_preserves_metadata_no_hard_delete_and_idempotent(client, db_session, auth_headers_accountant, auth_headers_bqt):
    create_payload = {
        "code": "FEE_US13_DEMO",
        "name": "Phí Demo Ngừng Áp Dụng",
        "fee_group": "PARKING",
        "calc_method": "PER_VEHICLE",
        "vehicle_type": "CAR",
        "unit_label": "xe",
        "cycle": "MONTHLY",
        "due_day": 15,
        "is_pass_through": False,
        "is_mandatory": True,
        "description": "Áp dụng thử nghiệm",
    }
    res_create = client.post("/api/v1/fee-types", json=create_payload, headers=auth_headers_accountant)
    assert res_create.status_code == 201
    fid = res_create.json()["id"]

    # Ngừng áp dụng lần 1 -> INACTIVE, giữ nguyên toàn bộ metadata
    res_deact = client.post(f"/api/v1/fee-types/{fid}/deactivate", headers=auth_headers_accountant)
    assert res_deact.status_code == 200
    body = res_deact.json()
    assert body["status"] == "INACTIVE"
    for field in ("code", "name", "fee_group", "calc_method", "vehicle_type", "unit_label", "cycle", "due_day", "is_pass_through", "is_mandatory", "description"):
        assert body[field] == create_payload[field]

    # Bất biến No Hard Delete & AuditLog
    db_fee = db_session.get(FeeType, fid)
    assert db_fee is not None and db_fee.status == "INACTIVE"
    assert db_session.scalar(select(AuditLog).where(AuditLog.action == "DEACTIVATE_FEE", AuditLog.entity_id == str(fid))) is not None

    # Idempotent lần 2 -> 200 INACTIVE
    res_again = client.post(f"/api/v1/fee-types/{fid}/deactivate", headers=auth_headers_accountant)
    assert res_again.status_code == 200
    assert res_again.json()["status"] == "INACTIVE"

    # Bộ lọc ACTIVE / INACTIVE qua BQT
    active_ids = [x["id"] for x in client.get("/api/v1/fee-types?status=ACTIVE", headers=auth_headers_bqt).json()["items"]]
    inactive_ids = [x["id"] for x in client.get("/api/v1/fee-types?status=INACTIVE", headers=auth_headers_bqt).json()["items"]]
    assert fid not in active_ids
    assert fid in inactive_ids


def test_deactivate_nonexistent_fee_type_returns_404(client, auth_headers_accountant):
    res = client.post("/api/v1/fee-types/999999/deactivate", headers=auth_headers_accountant)
    assert res.status_code == 404
    assert res.json()["code"] == "NOT_FOUND"
