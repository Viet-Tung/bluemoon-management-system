"""OpenAPI JSON Schema & HTTP Status Conformance verification suite.

Pure black-box contract validation: seeds fixtures strictly through HTTP API
endpoints (no internal ORM imports) and validates API responses against
`components/schemas` in `docs/openapi.yaml` via Schemathesis. Known open
defects discovered during independent QA are recorded as `xfail(strict=True)`
proofs linked to `BUG-S4-02..06` in `docs/bugs/BUG_SPRINT_4.md`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import schemathesis
from schemathesis.checks import (
    content_type_conformance,
    not_a_server_error,
    response_schema_conformance,
    status_code_conformance,
)

from tests.conftest import IS_POSTGRES_TEST

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
OPENAPI_PATH = REPO_ROOT / "docs" / "openapi.yaml"
SCHEMA = schemathesis.openapi.from_path(str(OPENAPI_PATH))

SCHEMA_CHECKS = (
    not_a_server_error,
    status_code_conformance,
    content_type_conformance,
    response_schema_conformance,
)


def _find_operation(path: str, method: str = "GET"):
    for res_op in SCHEMA.get_all_operations():
        op = res_op.ok()
        if op.path == path and op.method.upper() == method.upper():
            return op
    raise KeyError(f"Operation not found in openapi.yaml: {method} {path}")


def _validate_api_response(
    client,
    path: str,
    headers: dict[str, str],
    *,
    method: str = "GET",
    path_params: dict | None = None,
    query: dict | None = None,
    json_body: dict | None = None,
):
    op = _find_operation(path, method)
    path_params = path_params or {}
    query = query or {}
    case_kwargs: dict = {
        "path_parameters": path_params,
        "query": query,
        "headers": headers,
    }
    if json_body is not None:
        case_kwargs["body"] = json_body
    case = op.Case(**case_kwargs)

    resolved_path = path
    for k, v in path_params.items():
        resolved_path = resolved_path.replace("{" + k + "}", str(v))
    url = f"/api/v1{resolved_path}"

    resp = client.request(method, url, params=query, headers=headers, json=json_body)
    case.validate_response(resp, checks=SCHEMA_CHECKS)
    return resp


def _create_base_entities(client, auth_headers_bqt, auth_headers_accountant, with_resident_token: bool = False):
    """Seed representative entities strictly through public HTTP APIs."""
    r_apt = client.post(
        "/api/v1/apartments",
        headers=auth_headers_bqt,
        json={
            "code": "S901",
            "address": "Căn S901, Chung cư BlueMoon",
            "floor": 9,
            "area_m2": 75.0,
            "status": "ACTIVE",
        },
    )
    assert r_apt.status_code == 201, r_apt.text
    apt_id = r_apt.json()["id"]

    r_hh = client.post(
        "/api/v1/households",
        headers=auth_headers_bqt,
        json={
            "apartment_id": apt_id,
            "household_code": "H-S901-01",
            "move_in_date": "2026-01-01",
            "contact_phone": "0901234567",
            "contact_email": "s901@bluemoon.local",
            "head": {
                "full_name": "Nguyễn Văn Kiểm Thử",
                "date_of_birth": "1990-05-10",
                "gender": "NAM",
                "cccd": "001090009901",
                "phone": "0901234567",
                "permanent_address": "Căn S901, Chung cư BlueMoon",
            },
        },
    )
    assert r_hh.status_code == 201, r_hh.text
    hh_data = r_hh.json()
    hh_id = hh_data["id"]

    resident_headers = None
    if with_resident_token:
        res_acc = hh_data["resident_account"]
        r_login = client.post(
            "/api/v1/auth/login",
            json={"username": res_acc["username"], "password": res_acc["temporary_password"]},
        )
        assert r_login.status_code == 200, r_login.text
        temp_headers = {"Authorization": f"Bearer {r_login.json()['token']}"}
        r_chpwd = client.post(
            "/api/v1/auth/change-password",
            headers=temp_headers,
            json={"old_password": res_acc["temporary_password"], "new_password": "ResidentPass2026!"},
        )
        assert r_chpwd.status_code == 204, r_chpwd.text
        r_login2 = client.post(
            "/api/v1/auth/login",
            json={"username": res_acc["username"], "password": "ResidentPass2026!"},
        )
        assert r_login2.status_code == 200, r_login2.text
        resident_headers = {"Authorization": f"Bearer {r_login2.json()['token']}"}

    r_res = client.get(f"/api/v1/households/{hh_id}/residents", headers=auth_headers_bqt)
    assert r_res.status_code == 200, r_res.text
    resident_id = r_res.json()["items"][0]["id"]

    r_fee = client.post(
        "/api/v1/fee-types",
        headers=auth_headers_accountant,
        json={
            "code": "PHI_QL_QA",
            "name": "Phí quản lý QA",
            "fee_group": "MANAGEMENT",
            "calc_method": "PER_M2",
            "unit_label": "m2",
            "is_mandatory": True,
            "is_pass_through": False,
        },
    )
    assert r_fee.status_code == 201, r_fee.text
    fee_id = r_fee.json()["id"]

    r_rate = client.post(
        f"/api/v1/fee-types/{fee_id}/rates",
        headers=auth_headers_accountant,
        json={"unit_price": 7000, "effective_from": "2026-01-01"},
    )
    assert r_rate.status_code == 201, r_rate.text

    r_bp = client.post(
        "/api/v1/billing-periods",
        headers=auth_headers_accountant,
        json={
            "period_month": "2026-11-01",
            "name": "Kỳ thu tháng 11/2026",
            "cycle": "MONTHLY",
            "due_date": "2026-11-15",
        },
    )
    assert r_bp.status_code == 201, r_bp.text
    bp_id = r_bp.json()["id"]

    return {
        "apartment_id": apt_id,
        "household_id": hh_id,
        "resident_id": resident_id,
        "fee_type_id": fee_id,
        "billing_period_id": bp_id,
        "resident_headers": resident_headers,
    }


@pytest.mark.parametrize(
    ("path", "role_fixture", "needs_seed", "param_key", "query", "requires_pg"),
    [
        ("/auth/me", "auth_headers_admin", False, None, None, False),
        ("/roles", "auth_headers_admin", False, None, None, False),
        ("/users/{userId}", "auth_headers_admin", False, ("userId", 1), None, False),
        ("/system/backup-policy", "auth_headers_admin", False, None, None, True),
        ("/apartments/{id}", "auth_headers_bqt", True, ("id", "apartment_id"), None, True),
        ("/households/{id}", "auth_headers_bqt", True, ("id", "household_id"), None, True),
        ("/households/{id}/credit", "auth_headers_bqt", True, ("id", "household_id"), None, False),
        ("/residents/{id}", "auth_headers_bqt", True, ("id", "resident_id"), None, True),
        ("/temporary-stays/expiring", "auth_headers_bqt", False, None, None, False),
        ("/fee-types/{id}", "auth_headers_accountant", True, ("id", "fee_type_id"), None, True),
        ("/fee-types/{id}/rates", "auth_headers_accountant", True, ("id", "fee_type_id"), None, True),
        ("/billing-periods", "auth_headers_accountant", True, None, None, True),
        ("/billing-periods/{id}", "auth_headers_accountant", True, ("id", "billing_period_id"), None, True),
        ("/invoices", "auth_headers_accountant", False, None, None, False),
        ("/utility-readings", "auth_headers_accountant", False, None, None, False),
        ("/utility-subscriptions", "auth_headers_accountant", False, None, None, False),
        ("/utility-bills", "auth_headers_accountant", False, None, None, False),
        ("/utility-payments", "auth_headers_accountant", False, None, None, False),
        ("/cashier/search", "auth_headers_treasurer", True, None, {"q": "S901"}, False),
        ("/search", "auth_headers_bqt", True, None, {"q": "S901"}, False),
        ("/reports/revenue", "auth_headers_accountant", False, None, None, False),
        ("/reports/debt", "auth_headers_accountant", False, None, None, False),
        ("/reports/demographics", "auth_headers_bqt", False, None, None, False),
        ("/reports/residency", "auth_headers_bqt", False, None, {"from": "2026-01-01", "to": "2026-12-31"}, False),
        ("/reports/donation-settlements", "auth_headers_accountant", False, None, None, False),
        ("/dashboard", "auth_headers_bqt", False, None, None, False),
        ("/dashboard", "auth_headers_accountant", False, None, None, False),
        ("/portal/household", "SEED_RESIDENT", True, None, None, True),
        ("/portal/utility-readings", "SEED_RESIDENT", True, None, None, False),
        ("/portal/utility-bills", "SEED_RESIDENT", True, None, None, False),
        ("/portal/utility-payments", "SEED_RESIDENT", True, None, None, False),
    ],
)
def test_non_paginated_endpoints_conform_to_openapi_schema(
    request, client, auth_headers_bqt, auth_headers_accountant, path, role_fixture, needs_seed, param_key, query, requires_pg
):
    """Verify 200 OK JSON payloads match OpenAPI components/schemas strictly."""
    if requires_pg and not IS_POSTGRES_TEST:
        pytest.skip("SQLite strips tzinfo from timestamptz; RFC 3339 date-time check runs under --pg")
    seed = (
        _create_base_entities(
            client,
            auth_headers_bqt,
            auth_headers_accountant,
            with_resident_token=(role_fixture == "SEED_RESIDENT"),
        )
        if needs_seed
        else {}
    )
    headers = (
        seed["resident_headers"]
        if role_fixture == "SEED_RESIDENT"
        else request.getfixturevalue(role_fixture)
    )
    path_params = {}
    if param_key is not None:
        pname, seed_val = param_key
        path_params[pname] = seed[seed_val] if isinstance(seed_val, str) else seed_val

    resp = _validate_api_response(
        client,
        path,
        headers,
        path_params=path_params,
        query=query,
    )
    assert resp.status_code == 200


@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-02: PageMeta in openapi.yaml requires 'total_pages' on all 24 paginated endpoints",
)
@pytest.mark.parametrize(
    ("path", "role_fixture"),
    [
        ("/users", "auth_headers_admin"),
        ("/audit-logs", "auth_headers_admin"),
        ("/apartments", "auth_headers_bqt"),
        ("/households", "auth_headers_bqt"),
        ("/fee-types", "auth_headers_accountant"),
        ("/payments", "auth_headers_accountant"),
        ("/portal/invoices", "SEED_RESIDENT"),
    ],
)
def test_paginated_endpoints_include_required_total_pages(
    request, client, auth_headers_bqt, auth_headers_accountant, path, role_fixture
):
    """Proof for BUG-S4-02: paginated responses omit PageMeta.total_pages."""
    if role_fixture == "SEED_RESIDENT":
        seed = _create_base_entities(client, auth_headers_bqt, auth_headers_accountant, with_resident_token=True)
        headers = seed["resident_headers"]
    else:
        headers = request.getfixturevalue(role_fixture)
    _validate_api_response(client, path, headers)


@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-05: ErrorDetail.row is serialized as null while openapi.yaml declares integer (non-nullable)",
)
def test_validation_error_detail_row_conforms_to_openapi_schema(client, auth_headers_bqt):
    """Proof for BUG-S4-05: 400 VALIDATION_ERROR returns ErrorDetail.row=null."""
    resp = _validate_api_response(
        client,
        "/apartments",
        auth_headers_bqt,
        method="POST",
        json_body={"code": "ERR01"},
    )
    assert resp.status_code == 400


@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-06: openapi.yaml omits HTTP 400 on GET /invoices/{id} when path id is invalid",
)
def test_invalid_path_id_status_code_documented_in_openapi(client, auth_headers_accountant):
    """Proof for BUG-S4-06: non-integer path id returns undocumented 400."""
    resp = _validate_api_response(
        client,
        "/invoices/{id}",
        auth_headers_accountant,
        path_params={"id": "not-an-int"},
    )
    assert resp.status_code == 400


@pytest.mark.skipif(not IS_POSTGRES_TEST, reason="PostgreSQL bigint overflow only manifests on PostgreSQL")
@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-03: path integer > int64 max raises unhandled PostgreSQL DataError (HTTP 500)",
)
def test_int64_overflow_path_id_does_not_return_500(client, auth_headers_bqt):
    """Proof for BUG-S4-03: path id=9223372036854775808 triggers HTTP 500 on PostgreSQL."""
    resp = client.get("/api/v1/apartments/9223372036854775808", headers=auth_headers_bqt)
    assert resp.status_code in (400, 404)


@pytest.mark.skipif(not IS_POSTGRES_TEST, reason="PostgreSQL numeric(8,2) CHECK violation only manifests on PostgreSQL")
@pytest.mark.xfail(
    strict=True,
    reason="BUG-S4-04: subnormal float area_m2=5e-324 passes Pydantic > 0 then violates DB CHECK (area_m2 > 0) with HTTP 500",
)
def test_subnormal_area_m2_returns_400_instead_of_500(client, auth_headers_bqt, auth_headers_accountant):
    """Proof for BUG-S4-04: subnormal float rounds to 0.00 in numeric(8,2) and crashes with 500."""
    seed = _create_base_entities(client, auth_headers_bqt, auth_headers_accountant, with_resident_token=False)
    resp = client.patch(
        f"/api/v1/apartments/{seed['apartment_id']}",
        headers=auth_headers_bqt,
        json={"area_m2": 5e-324},
    )
    assert resp.status_code == 400
