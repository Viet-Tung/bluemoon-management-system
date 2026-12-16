"""Kiểm tra tự động sai lệch 2 chiều giữa FastAPI và docs/openapi.yaml (CR-BE-07)."""

from dataclasses import dataclass
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[2]
OPENAPI_YAML_PATH = REPO_ROOT / "docs" / "openapi.yaml"

KNOWN_NON_SPEC_ROUTES: Set[Tuple[str, str]] = set()

_PARAM_PATTERN = re.compile(r"\{[^}]+\}")
_HTTP_METHODS = ("get", "post", "put", "patch", "delete")
_COMPONENT_PARAM_REF = {
    "Page": ("query", "page"),
    "PageSize": ("query", "page_size"),
    "Format": ("query", "format"),
    "Id": ("path", "id"),
    "IdempotencyKey": ("header", "idempotency-key"),
}


@dataclass(frozen=True)
class SpecOperationMeta:
    operation_id: Optional[str]
    roles: Tuple[str, ...]
    query_params: Tuple[str, ...]
    header_params: Tuple[str, ...]


def _normalize_path(path: str) -> str:
    return _PARAM_PATTERN.sub("{id}", path)


def _extract_spec_metadata() -> Dict[Tuple[str, str], SpecOperationMeta]:
    lines = OPENAPI_YAML_PATH.read_text(encoding="utf-8").splitlines()
    in_paths = False
    cur_path: Optional[str] = None
    cur_method: Optional[str] = None
    cur_section: Optional[str] = None
    raw: Dict[Tuple[str, str], Dict[str, object]] = {}

    for idx, line in enumerate(lines):
        if line == "paths:":
            in_paths = True
            continue
        if in_paths and line and not line.startswith(" "):
            break
        if not in_paths:
            continue

        pm = re.match(r"^  (/[^:]+):\s*$", line)
        if pm:
            cur_path = _normalize_path(pm.group(1))
            cur_method = None
            cur_section = None
            continue

        mm = re.match(r"^    (get|post|put|patch|delete):\s*$", line)
        if mm and cur_path:
            cur_method = mm.group(1)
            cur_section = None
            raw[(cur_path, cur_method)] = {
                "operation_id": None,
                "roles": [],
                "query_params": set(),
                "header_params": set(),
            }
            continue

        if not cur_method or cur_path is None:
            continue

        entry = raw[(cur_path, cur_method)]
        opm = re.match(r"^      operationId:\s*(\S+)\s*$", line)
        if opm:
            entry["operation_id"] = opm.group(1)
            continue

        if line == "      x-roles:":
            cur_section = "roles"
            continue
        if line == "      parameters:":
            cur_section = "params"
            continue
        if re.match(r"^      [a-zA-Z]", line):
            cur_section = None
            continue

        if cur_section == "roles":
            rm = re.match(r"^      - ([A-Z_]+)\s*$", line)
            if rm:
                entry["roles"].append(rm.group(1))  # type: ignore[union-attr]
        elif cur_section == "params":
            ref_m = re.match(r"^      - \$ref:\s*'#/components/parameters/(\w+)'", line)
            if ref_m and ref_m.group(1) in _COMPONENT_PARAM_REF:
                loc, name = _COMPONENT_PARAM_REF[ref_m.group(1)]
                if loc == "query":
                    entry["query_params"].add(name)  # type: ignore[union-attr]
                elif loc == "header":
                    entry["header_params"].add(name)  # type: ignore[union-attr]
                continue
            name_m = re.match(r"^      - name:\s*(\S+)", line)
            if name_m:
                pname = name_m.group(1)
                in_loc = "query"
                for look_idx in range(idx + 1, min(idx + 5, len(lines))):
                    im = re.match(r"^\s+in:\s*(\S+)", lines[look_idx])
                    if im:
                        in_loc = im.group(1)
                        break
                if in_loc == "query":
                    entry["query_params"].add(pname)  # type: ignore[union-attr]
                elif in_loc == "header":
                    entry["header_params"].add(pname.lower())  # type: ignore[union-attr]

    return {
        k: SpecOperationMeta(
            operation_id=v["operation_id"],  # type: ignore[arg-type]
            roles=tuple(sorted(v["roles"])),  # type: ignore[arg-type]
            query_params=tuple(sorted(v["query_params"])),  # type: ignore[arg-type]
            header_params=tuple(sorted(v["header_params"])),  # type: ignore[arg-type]
        )
        for k, v in raw.items()
    }


def _extract_spec_operations() -> Set[Tuple[str, str]]:
    return set(_extract_spec_metadata().keys())


def _extract_app_operations() -> Set[Tuple[str, str]]:
    schema = app.openapi()
    ops: Set[Tuple[str, str]] = set()
    for path, methods in schema.get("paths", {}).items():
        if not path.startswith("/api/v1/") or path.startswith("/api/v1/test/") or path == "/api/v1/health":
            continue
        rel_path = _normalize_path(path.removeprefix("/api/v1"))
        for method in methods:
            m_lower = method.lower()
            if m_lower in _HTTP_METHODS:
                ops.add((rel_path, m_lower))
    return ops


def _extract_app_roles() -> Dict[Tuple[str, str], Tuple[str, ...]]:
    app_roles: Dict[Tuple[str, str], Tuple[str, ...]] = {}

    def _collect(items: List[object], prefix: str = "") -> None:
        for rt in items:
            if hasattr(rt, "original_router"):
                ctx_prefix = rt.include_context.prefix or ""
                _collect(rt.original_router.routes, prefix + ctx_prefix)
            elif hasattr(rt, "dependant"):
                full_p = (prefix + rt.path).rstrip("/")
                if not full_p.startswith("/api/v1/") or full_p.startswith("/api/v1/test/") or full_p == "/api/v1/health":
                    continue
                norm_p = _normalize_path(full_p.removeprefix("/api/v1"))
                roles: Set[str] = set()

                def _walk(dep: object) -> None:
                    call = getattr(dep, "call", None)
                    if call is not None and hasattr(call, "_allowed_roles"):
                        roles.update(getattr(call, "_allowed_roles"))
                    for sub in getattr(dep, "dependencies", []) or []:
                        _walk(sub)

                _walk(rt.dependant)
                for m in getattr(rt, "methods", set()):
                    ml = m.lower()
                    if ml in _HTTP_METHODS:
                        app_roles[(norm_p, ml)] = tuple(sorted(roles))

    _collect(list(app.routes))
    return app_roles


def test_openapi_parser_coverage_sanity() -> None:
    """Đảm bảo parser đọc đủ 132 operations từ cả FastAPI và docs/openapi.yaml."""
    app_ops = _extract_app_operations()
    spec_ops = _extract_spec_operations()
    assert len(app_ops) == 132, f"Số operation FastAPI bất thường: {len(app_ops)}"
    assert len(spec_ops) == 132, f"Số operation OpenAPI bất thường: {len(spec_ops)}"


def test_bidirectional_route_parity_with_openapi_spec() -> None:
    """Kiểm tra 2 chiều: mọi route trong FastAPI thuộc OpenAPI VÀ mọi route trong OpenAPI đều đã cài đặt."""
    app_ops = _extract_app_operations()
    spec_ops = _extract_spec_operations()
    extra_in_app = sorted((app_ops - KNOWN_NON_SPEC_ROUTES) - spec_ops)
    missing_in_app = sorted(spec_ops - app_ops)
    assert extra_in_app == [], f"Route FastAPI dư/lệch khỏi docs/openapi.yaml: {extra_in_app}"
    assert missing_in_app == [], f"Route trong docs/openapi.yaml chưa cài đặt trên FastAPI: {missing_in_app}"


def test_operation_ids_and_parameters_match_openapi_spec() -> None:
    """Kiểm tra operationId và query/header parameters trên toàn bộ 132 operations khớp docs/openapi.yaml."""
    spec_meta = _extract_spec_metadata()
    schema = app.openapi()

    app_ops_info: Dict[Tuple[str, str], Tuple[Optional[str], Set[str], Set[str]]] = {}
    for p, methods in schema.get("paths", {}).items():
        if not p.startswith("/api/v1/") or p.startswith("/api/v1/test/") or p == "/api/v1/health":
            continue
        np = _normalize_path(p.removeprefix("/api/v1"))
        for m, details in methods.items():
            ml = m.lower()
            if ml not in _HTTP_METHODS:
                continue
            q = {pm["name"] for pm in details.get("parameters", []) if pm.get("in") == "query"}
            h = {pm["name"].lower() for pm in details.get("parameters", []) if pm.get("in") == "header"}
            app_ops_info[(np, ml)] = (details.get("operationId"), q, h)

    op_id_mismatches = []
    param_mismatches = []
    for k, meta in sorted(spec_meta.items()):
        app_op_id, app_q, app_h = app_ops_info.get(k, (None, set(), set()))
        if meta.operation_id != app_op_id:
            op_id_mismatches.append((k, meta.operation_id, app_op_id))
        miss_q = set(meta.query_params) - app_q
        miss_h = set(meta.header_params) - app_h
        if miss_q or miss_h:
            param_mismatches.append((k, sorted(miss_q), sorted(miss_h)))

    assert op_id_mismatches == [], f"Lệch operationId: {op_id_mismatches}"
    assert param_mismatches == [], f"Thiếu query/header parameter: {param_mismatches}"


def test_rbac_roles_match_openapi_x_roles() -> None:
    """Kiểm tra ma trận phân quyền require_roles khớp 100% với x-roles trong docs/openapi.yaml."""
    spec_meta = _extract_spec_metadata()
    app_roles = _extract_app_roles()
    mismatches = [
        (k, meta.roles, app_roles.get(k))
        for k, meta in sorted(spec_meta.items())
        if meta.roles != app_roles.get(k)
    ]
    assert mismatches == [], f"Lệch ma trận x-roles: {mismatches}"


def test_backend_design_docs_match_existing_app_modules() -> None:
    """Chốt chặn 03A: đảm bảo phần Thân của 14 tài liệu Thiết kế BE không tham chiếu module .py không tồn tại."""
    app_root = REPO_ROOT / "backend" / "app"
    existing_rel = {p.relative_to(app_root).as_posix() for p in app_root.rglob("*.py")}
    existing_names = {p.name for p in app_root.rglob("*.py")}

    path_ref_pat = re.compile(r"\b(?:routers|services|schemas|models|core)/[a-z][a-z0-9_]*\.py\b")
    bare_py_pat = re.compile(r"\b[a-z][a-z0-9_]*\.py\b")

    missing_refs = []
    for design_file in sorted((REPO_ROOT / "docs" / "designs").glob("sprint_*/backend/*.md")):
        # Chỉ kiểm tra phần Thân hiện hành trước mục Change Log append-only
        active_body = design_file.read_text(encoding="utf-8").split("\n## Danh sách chỉnh sửa", 1)[0]
        for mod_rel in sorted(set(path_ref_pat.findall(active_body))):
            if mod_rel not in existing_rel:
                missing_refs.append((design_file.relative_to(REPO_ROOT).as_posix(), mod_rel))
        for fname in sorted(set(bare_py_pat.findall(active_body))):
            if fname.startswith("test_") or fname == "main.py":
                continue
            if fname not in existing_names:
                missing_refs.append((design_file.relative_to(REPO_ROOT).as_posix(), fname))

    assert missing_refs == [], f"Tài liệu thiết kế BE còn tham chiếu module không tồn tại: {missing_refs}"
