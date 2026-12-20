"""
Consolidated Black-box Test Suite for US-45: Sao lưu & Phục hồi CSDL.

Covers POST /api/v1/system/backups (createBackup) and GET /api/v1/system/backups (listBackups)
aligned to docs/openapi.yaml (ADMIN only, 202 Accepted, PageMeta, no hard delete).
"""

import pytest

from app.core.security import create_access_token
from app.models.user import AuditLog, BackupJob, Role, User


def _auth_headers(sub="1", username="admin_test", role="ADMIN", must_change_password=False) -> dict:
    token = create_access_token({
        "sub": str(sub),
        "username": username,
        "role": role,
        "must_change_password": must_change_password,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def treasurer_headers(db_session):
    treasurer = db_session.query(User).filter(User.username == "treasurer_test").first()
    if not treasurer:
        tre_role = db_session.query(Role).filter(Role.code == "TREASURER").first()
        treasurer = User(
            id=5, username="treasurer_test", password_hash="hashed_pw_treasurer",
            full_name="Thủ Quỹ Test", email="treasurer@bluemoon.local",
            role_id=tre_role.id if tre_role else 3, is_active=True, must_change_password=False,
        )
        db_session.add(treasurer)
        db_session.commit()
    return _auth_headers(sub=str(treasurer.id), username=treasurer.username, role="TREASURER")


def test_create_backup_returns_202_and_persists_job(client, auth_headers_admin, db_session):
    """AC-45.1: POST /system/backups trả 202, JSON đúng schema BackupJob, lưu DB và không sửa job cũ."""
    r1 = client.post("/api/v1/system/backups", json={}, headers=auth_headers_admin)
    assert r1.status_code == 202
    assert r1.headers["content-type"].startswith("application/json")
    job1 = r1.json()
    assert {"id", "status", "requested_by", "requested_at"}.issubset(job1.keys())
    assert job1["id"] > 0 and job1["requested_by"] == 1
    assert job1["status"] in ("QUEUED", "PENDING", "RUNNING", "SUCCEEDED", "FAILED")
    if job1.get("size_bytes") is not None:
        assert job1["size_bytes"] >= 0

    r2 = client.post("/api/v1/system/backups", headers=auth_headers_admin)
    assert r2.status_code == 202
    job2 = r2.json()
    assert job2["id"] != job1["id"]

    db_job1 = db_session.get(BackupJob, job1["id"])
    assert db_job1 is not None and db_job1.requested_by == 1
    assert db_session.get(BackupJob, job2["id"]) is not None


def test_list_backups_pagination_ordering_and_schema(client, auth_headers_admin):
    """AC-45.1 / AC-45.2: GET /system/backups trả PageMeta đủ total_pages, sắp xếp mới nhất trước."""
    for _ in range(5):
        assert client.post("/api/v1/system/backups", headers=auth_headers_admin).status_code == 202

    p1 = client.get("/api/v1/system/backups?page=1&page_size=2", headers=auth_headers_admin)
    p3 = client.get("/api/v1/system/backups?page=3&page_size=2", headers=auth_headers_admin)
    p_oob = client.get("/api/v1/system/backups?page=99&page_size=2", headers=auth_headers_admin)
    assert p1.status_code == 200 and p3.status_code == 200 and p_oob.status_code == 200

    d1 = p1.json()
    assert d1["total"] >= 5 and d1["page"] == 1 and d1["page_size"] == 2
    assert "total_pages" in d1 and len(d1["items"]) == 2
    assert d1["items"][0]["id"] > d1["items"][1]["id"]
    assert p_oob.json()["items"] == []

    all_res = client.get("/api/v1/system/backups?page=1&page_size=100", headers=auth_headers_admin)
    assert all_res.status_code == 200
    ids = [i["id"] for i in all_res.json()["items"]]
    assert ids == sorted(ids, reverse=True)


@pytest.mark.parametrize("query", [
    "page=0",
    "page=-1",
    "page=abc",
    "page=1.5",
    "page_size=0",
    "page_size=-5",
    "page_size=101",
    "page_size=abc",
])
def test_list_backups_invalid_pagination_returns_400(client, auth_headers_admin, query):
    """AC-45.1: Tham số phân trang ngoài biên trả 400 VALIDATION_ERROR."""
    res = client.get(f"/api/v1/system/backups?{query}", headers=auth_headers_admin)
    assert res.status_code == 400 and res.json()["code"] == "VALIDATION_ERROR"


def test_backups_rbac_guard_and_access_denied_audit(client, db_session, treasurer_headers):
    """AC-45.1 / AC-44.2: Chỉ ADMIN active mới được tạo/xem backup; non-ADMIN bị 403 và ghi ACCESS_DENIED."""
    for method, url in [("post", "/api/v1/system/backups"), ("get", "/api/v1/system/backups")]:
        assert getattr(client, method)(url).status_code == 401
        assert getattr(client, method)(url, headers={"Authorization": "Bearer bad"}).status_code == 401

        for hdr in (
            _auth_headers(sub="2", username="accountant_test", role="ACCOUNTANT"),
            treasurer_headers,
            _auth_headers(sub="3", username="resident_101", role="RESIDENT"),
        ):
            r = getattr(client, method)(url, headers=hdr)
            assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN"

        admin = db_session.get(User, 1)
        admin.must_change_password = True
        db_session.commit()
        try:
            r_mcp = getattr(client, method)(url, headers=_auth_headers(must_change_password=True))
            assert r_mcp.status_code == 403 and r_mcp.json()["code"] == "PASSWORD_CHANGE_REQUIRED"
        finally:
            admin.must_change_password = False
            db_session.commit()

    assert db_session.query(AuditLog).filter(AuditLog.action == "ACCESS_DENIED").count() >= 2

    admin = db_session.get(User, 1)
    admin.is_active = False
    db_session.commit()
    try:
        assert client.post("/api/v1/system/backups", headers=_auth_headers()).status_code == 401
        assert client.get("/api/v1/system/backups", headers=_auth_headers()).status_code == 401
    finally:
        admin.is_active = True
        db_session.commit()


def test_backups_disallowed_methods_no_hard_delete(client, auth_headers_admin):
    """AC-45.1 / NFR-009: Không hỗ trợ PUT/PATCH/DELETE trên /system/backups (405)."""
    for method in ("put", "patch", "delete"):
        assert getattr(client, method)("/api/v1/system/backups", headers=auth_headers_admin).status_code == 405
