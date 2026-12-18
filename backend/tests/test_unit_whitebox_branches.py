"""White-box branch coverage & CFG basis-path unit test suite.

Targets uncovered control-flow branches across high-complexity and low-coverage
backend services, schemas, and system routers (`backup_service`, `revenue_report`,
`utility_service`, `validators`, `import_service`, `donation_settlement`,
`routers/system`, `routers/utilities`, `schemas/common`, `schemas/system`, `schemas/household`).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
from pathlib import Path
from types import SimpleNamespace

import openpyxl
from pydantic import ValidationError
import pytest

from app.core.rbac_middleware import AppAPIException
from app.models.billing import BillingPeriod, Invoice, InvoiceItem
from app.models.donation import Donation, DonationCampaign
from app.models.fee import FeeRate, FeeType, ServiceProvider
from app.models.payment import DocumentCounter, Payment, PaymentAllocation
from app.models.property import Apartment, Household
from app.models.user import BackupJob, BackupPolicy
from app.models.utility import UtilityBill, UtilityPayment, UtilityPaymentAllocation
from app.schemas.common import PageMeta, round_vnd, validate_positive_vnd
from app.schemas.household import (
    HeadMemberRelationUpdate,
    HouseholdCreate,
    HouseholdDeactivate,
    HouseholdUpdate,
    ResidentCreate,
)
from app.schemas.report import RevenueGroupBy
from app.schemas.system import BackupPolicyUpdate
from app.services import backup_service
from app.services.donation_settlement import (
    _settlement_subtitle,
    build_donation_settlements,
    export_settlement_pdf,
    export_settlement_xlsx,
)
from app.services.import_service import (
    _is_truthy,
    _normalize_gender,
    _parse_and_validate_excel,
    _parse_date,
)
from app.services.revenue_report import (
    _aggregate_period_mandatory_rows,
    _dt_to_vn_month,
    build_revenue_report,
    compute_period_collection_stats,
    export_revenue_pdf,
    export_revenue_xlsx,
)
from app.services.utility_service import (
    compute_tiered_utility_charge,
    compute_utility_collections,
    resolve_utility_reading_charge,
)
from app.services.validators import (
    calculate_age,
    canonical_plate,
    clean_optional_str,
    normalize_cccd_or_raise,
    normalize_vietnamese_text,
    validate_d08_cccd,
)
from tests.conftest import IS_POSTGRES_TEST


# =====================================================================
# 1. CFG BASIS PATHS — compute_tiered_utility_charge (utility_service.py, V(G)=12)
# =====================================================================


class TestUtilityServiceWhiteboxCFG:
    """Basis-path and branch tests for utility_service.py (100% branch target)."""

    def test_cfg_p1_empty_tier_rates_raises_409(self):
        with pytest.raises(AppAPIException) as exc:
            compute_tiered_utility_charge(Decimal("10"), [])
        assert exc.value.status_code == 409
        assert exc.value.code == "TARIFF_NOT_CONFIGURED"

    def test_cfg_p2_zero_consumption_returns_single_zero_tier(self):
        tiers = [{"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800}]
        breakdown, total = compute_tiered_utility_charge(Decimal("0"), tiers)
        assert len(breakdown) == 1
        assert breakdown[0]["quantity"] == 0.0
        assert breakdown[0]["amount"] == 0
        assert total == Decimal("0")

    def test_cfg_p3_p4_p5_discrete_and_open_ended_tiers(self):
        tiers = [
            {"tier_order": 1, "from_qty": 0, "to_qty": 50, "unit_price": 1800},
            {"tier_order": 2, "from_qty": 51, "to_qty": 100, "unit_price": 2000},
            {"tier_order": 3, "from_qty": 101, "to_qty": None, "unit_price": 2500},
        ]
        breakdown, total = compute_tiered_utility_charge(Decimal("120"), tiers)
        assert [b["quantity"] for b in breakdown] == [50.0, 50.0, 20.0]
        assert total == Decimal(50 * 1800 + 50 * 2000 + 20 * 2500)

    def test_cfg_p6_consumption_below_first_tier_from_qty_triggers_fallback(self):
        """Covers fallback `if not breakdown:` when consumption > 0 but < tier1.from_qty."""
        tiers = [{"tier_order": 1, "from_qty": 10, "to_qty": 50, "unit_price": 2000}]
        breakdown, total = compute_tiered_utility_charge(Decimal("5"), tiers)
        assert len(breakdown) == 1
        assert breakdown[0]["quantity"] == 0.0
        assert breakdown[0]["amount"] == 0
        assert total == Decimal("0")

    def test_resolve_utility_reading_charge_all_branches(self, db_session):
        # Override price branch
        up, bd, amt = resolve_utility_reading_charge(
            db_session,
            fee_type_id=9999,
            billing_month=date(2026, 11, 1),
            consumption=Decimal("10"),
            override_unit_price=3000,
        )
        assert up == Decimal("3000") and bd is None and amt == Decimal("30000")

        # Missing rate branch -> 409
        with pytest.raises(AppAPIException) as exc:
            resolve_utility_reading_charge(
                db_session, fee_type_id=9999, billing_month=date(2026, 11, 1), consumption=Decimal("10")
            )
        assert exc.value.code == "TARIFF_NOT_CONFIGURED"

        # Rate with neither tier_rates nor unit_price (defensive guard branch)
        ft = FeeType(
            code="WB_ELEC_NONE",
            name="Điện Whitebox",
            fee_group="UTILITY",
            calc_method="METERED",
            unit_label="kWh",
            is_mandatory=False,
            is_pass_through=True,
            status="ACTIVE",
        )
        db_session.add(ft)
        db_session.flush()
        fake_rate = SimpleNamespace(tier_rates=None, unit_price=None)
        orig_scalar = db_session.scalar
        db_session.scalar = lambda *a, **kw: fake_rate
        try:
            with pytest.raises(AppAPIException) as exc2:
                resolve_utility_reading_charge(
                    db_session, fee_type_id=ft.id, billing_month=date(2026, 11, 1), consumption=Decimal("5")
                )
            assert exc2.value.code == "TARIFF_NOT_CONFIGURED"
        finally:
            db_session.scalar = orig_scalar

    def test_compute_utility_collections_filters_and_null_guard(self, db_session):
        # Empty with filters
        assert compute_utility_collections(db_session, provider_id=1, billing_month=date(2026, 11, 1)) == {}

        # Null prov_id / b_month guard branch
        class _FakeResult:
            def all(self):
                return [(None, date(2026, 11, 1), Decimal("100")), (2, date(2026, 11, 1), Decimal("500"))]

        orig_execute = db_session.execute
        db_session.execute = lambda *a, **kw: _FakeResult()
        try:
            totals = compute_utility_collections(db_session)
            assert totals == {(2, date(2026, 11, 1)): Decimal("500")}
        finally:
            db_session.execute = orig_execute


# =====================================================================
# 2. CFG BASIS PATHS — validate_d08_cccd (validators.py, V(G)=12)
# =====================================================================


class TestValidatorsWhiteboxCFG:
    """Basis-path and branch coverage for validators.py (100% branch target)."""

    def test_helper_functions_all_branches(self):
        assert calculate_age(date(2012, 12, 20), ref_date=date(2026, 12, 19)) == 13
        assert calculate_age(date(2012, 12, 20), ref_date=date(2026, 12, 20)) == 14
        assert clean_optional_str(None) is None
        assert clean_optional_str("   ") is None
        assert clean_optional_str("  abc  ") == "abc"
        assert normalize_vietnamese_text(None) == ""
        assert normalize_vietnamese_text("") == ""
        assert normalize_vietnamese_text("Đặng Nguyễn Thị Ánh") == "dang nguyen thi anh"
        assert canonical_plate(None) is None
        assert canonical_plate("  - . ") is None
        assert canonical_plate("30a-123.45") == "30A12345"
        assert normalize_cccd_or_raise("  ") is None

    def test_cfg_p1_invalid_cccd_raises_400(self):
        with pytest.raises(AppAPIException) as exc:
            validate_d08_cccd(date(1990, 1, 1), "12345", None)
        assert exc.value.status_code == 400

    def test_cfg_p2_future_dob_raises_400(self):
        with pytest.raises(AppAPIException) as exc:
            validate_d08_cccd(date.today() + timedelta(days=1), "001090001234", None)
        assert exc.value.status_code == 400

    def test_cfg_p3_p4_dob_none_branches(self):
        # P3: dob is None, both cccd & reason missing -> 400
        with pytest.raises(AppAPIException) as exc:
            validate_d08_cccd(None, None, None)
        assert exc.value.status_code == 400
        # P4: dob is None, valid reason provided -> OK
        assert validate_d08_cccd(None, None, "Trẻ nhỏ chưa cấp") == (None, "Trẻ nhỏ chưa cấp")
        assert validate_d08_cccd(None, "001090001234", None) == ("001090001234", None)

    def test_cfg_p5_p6_adult_age_14_or_more(self):
        adult_dob = date.today().replace(year=date.today().year - 14)
        with pytest.raises(AppAPIException) as exc:
            validate_d08_cccd(adult_dob, None, "Không hợp lệ cho người lớn")
        assert exc.value.status_code == 400
        assert validate_d08_cccd(adult_dob, "001090001234", None) == ("001090001234", None)

    def test_cfg_p7_p8_p9_minor_under_14(self):
        minor_dob = date.today().replace(year=date.today().year - 5)
        with pytest.raises(AppAPIException):
            validate_d08_cccd(minor_dob, None, None, require_reason_for_minor=True)
        assert validate_d08_cccd(minor_dob, None, "Trẻ em dưới 14 tuổi") == (None, "Trẻ em dưới 14 tuổi")
        assert validate_d08_cccd(minor_dob, None, None, require_reason_for_minor=False) == (None, None)


# =====================================================================
# 3. CFG BASIS PATHS — backup_service.py & routers/system.py
# =====================================================================


class TestBackupServiceWhiteboxCFG:
    """Comprehensive isolated unit tests for backup_service.py (28% -> 90%+ target)."""

    def test_extract_doc_suffix_and_counter_sync(self, db_session):
        assert backup_service._extract_doc_suffix(None) == 0
        assert backup_service._extract_doc_suffix("NO_DIGITS") == 0
        assert backup_service._extract_doc_suffix("BL2026-000123") == 123

        existing_c = db_session.get(DocumentCounter, "RECEIPT")
        if existing_c is None:
            db_session.add(DocumentCounter(counter_code="RECEIPT", last_no=5))
        else:
            existing_c.last_no = 5
        db_session.flush()
        marks = backup_service.collect_document_counter_high_water_marks(db_session)
        assert marks["RECEIPT"] >= 5

        synced = backup_service.sync_document_counters(
            db_session, {"RECEIPT": 20, "UTILITY_RECEIPT": 11, "DONATION": 7}
        )
        assert synced == {"RECEIPT": 20, "UTILITY_RECEIPT": 11, "DONATION": 7}
        # Existing counters never move backward
        synced2 = backup_service.sync_document_counters(
            db_session, {"RECEIPT": 3, "UTILITY_RECEIPT": 2, "DONATION": 1}
        )
        assert synced2 == {"RECEIPT": 20, "UTILITY_RECEIPT": 11, "DONATION": 7}

    def test_schedule_info_dir_sha256_create_cleanup_scheduled(self, db_session, tmp_path):
        info_default = backup_service.get_backup_schedule_info(None)
        assert info_default["retention_days"] == 30
        info_db = backup_service.get_backup_schedule_info(db_session)
        assert info_db["schedule"] == "0 2 * * *"

        resolved = backup_service._resolve_backup_dir(str(tmp_path / "sub_bk"))
        assert resolved.exists()
        rel_resolved = backup_service._resolve_backup_dir(None)
        assert rel_resolved.exists()

        sample_file = tmp_path / "sample.dump"
        sample_file.write_bytes(b"bluemoon-backup-bytes")
        sha = backup_service._sha256_file(sample_file)
        assert len(sha) == 64

        j_ok = backup_service.create_backup_job(db_session, requested_by=1, status="SUCCEEDED", file_path=str(sample_file), size_bytes=21)
        assert j_ok.finished_at is not None and j_ok.expires_at is not None
        j_q = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        assert j_q.finished_at is None

        # Cleanup old backups removes expired files and DB rows (bulk datetime delete requires tz-aware PG)
        if IS_POSTGRES_TEST:
            old_file = tmp_path / "old.dump"
            old_file.write_bytes(b"old")
            Path(f"{old_file}.sha256").write_text("abc\n", encoding="utf-8")
            old_job = BackupJob(
                job_type="BACKUP",
                trigger_type="MANUAL",
                status="SUCCEEDED",
                requested_at=datetime.now(timezone.utc) - timedelta(days=45),
                file_path=str(old_file),
                storage_location=str(old_file),
            )
            db_session.add(old_job)
            db_session.commit()
            deleted = backup_service.cleanup_old_backups(db_session, retention_days=30)
            assert deleted >= 1
            assert not old_file.exists()

            sched_job = backup_service.run_scheduled_backup(db_session)
            assert sched_job.trigger_type == "SCHEDULED"
            assert sched_job.status == "SUCCEEDED"

    def test_execute_pg_backup_job_all_paths(self, db_session, monkeypatch, tmp_path):
        policy = backup_service.get_or_create_backup_policy(db_session)
        policy.storage_target = str(tmp_path)
        db_session.commit()

        # Non-existent job -> returns silently
        backup_service.execute_pg_backup_job(999999)

        # Path 1: pg_dump fails
        j1 = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        monkeypatch.setattr(backup_service.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stdout="", stderr="dump err"))
        backup_service.execute_pg_backup_job(j1.id)
        db_session.expire_all()
        assert db_session.get(BackupJob, j1.id).status == "FAILED"

        # Path 2: pg_dump creates .partial, pg_restore --list fails
        j2 = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        def _fake_dump_ok_verify_fail(cmd, **kw):
            if "-F" in cmd:
                Path(cmd[cmd.index("-f") + 1]).write_bytes(b"corrupt")
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            return SimpleNamespace(returncode=1, stdout="", stderr="invalid archive")

        monkeypatch.setattr(backup_service.subprocess, "run", _fake_dump_ok_verify_fail)
        backup_service.execute_pg_backup_job(j2.id)
        db_session.expire_all()
        assert db_session.get(BackupJob, j2.id).status == "FAILED"

        # Path 3: FileNotFoundError
        j3 = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        def _raise_fnf(*a, **kw):
            raise FileNotFoundError("pg_dump missing")
        monkeypatch.setattr(backup_service.subprocess, "run", _raise_fnf)
        backup_service.execute_pg_backup_job(j3.id)
        db_session.expire_all()
        assert "Không tìm thấy công cụ" in db_session.get(BackupJob, j3.id).error_message

        # Path 4: Generic exception
        j4 = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        def _raise_runtime(*a, **kw):
            raise RuntimeError("disk full")
        monkeypatch.setattr(backup_service.subprocess, "run", _raise_runtime)
        backup_service.execute_pg_backup_job(j4.id)
        db_session.expire_all()
        assert "disk full" in db_session.get(BackupJob, j4.id).error_message

        # Path 5: Full SUCCEEDED path
        j5 = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        def _fake_all_ok(cmd, **kw):
            if "-F" in cmd:
                Path(cmd[cmd.index("-f") + 1]).write_bytes(b"PGDMP-valid-archive")
            return SimpleNamespace(returncode=0, stdout="ok", stderr="")
        monkeypatch.setattr(backup_service.subprocess, "run", _fake_all_ok)
        backup_service.execute_pg_backup_job(j5.id)
        db_session.expire_all()
        res5 = db_session.get(BackupJob, j5.id)
        assert res5.status == "SUCCEEDED"
        assert Path(res5.file_path).exists()
        assert Path(f"{res5.file_path}.sha256").exists()

    def test_execute_pg_restore_job_all_12_cfg_basis_paths(self, db_session, monkeypatch, tmp_path):
        """Covers all 12 CFG basis paths of execute_pg_restore_job (V(G)=25)."""
        prior = {"RECEIPT": 10, "UTILITY_RECEIPT": 5, "DONATION": 2}

        # P1: restore_job missing or no source_backup_id
        backup_service.execute_pg_restore_job(999999, prior)

        # P2: source_job missing (mocked scalar to simulate orphaned source id)
        r_orphan = BackupJob(job_type="RESTORE", trigger_type="MANUAL", status="QUEUED", source_backup_id=None, requested_at=datetime.now(timezone.utc))
        db_session.add(r_orphan)
        db_session.commit()
        backup_service.execute_pg_restore_job(r_orphan.id, prior)

        # Helper to make source + restore pair
        def _make_pair(archive_path_str: str | None, target_loc: str = "bluemoon_restored_unit"):
            src = BackupJob(
                job_type="BACKUP",
                trigger_type="MANUAL",
                status="SUCCEEDED",
                requested_at=datetime.now(timezone.utc),
                file_path=archive_path_str,
                storage_location=archive_path_str,
                size_bytes=128,
            )
            db_session.add(src)
            db_session.flush()
            rst = BackupJob(
                job_type="RESTORE",
                trigger_type="MANUAL",
                source_backup_id=src.id,
                status="QUEUED",
                requested_at=datetime.now(timezone.utc),
                storage_location=target_loc,
            )
            db_session.add(rst)
            db_session.commit()
            return src, rst

        # P3: archive_raw is empty
        _, r3 = _make_pair(None)
        backup_service.execute_pg_restore_job(r3.id, prior)
        db_session.expire_all()
        assert db_session.get(BackupJob, r3.id).status == "FAILED"

        # P4: .dump or .sha256 missing
        _, r4 = _make_pair(str(tmp_path / "missing.dump"))
        backup_service.execute_pg_restore_job(r4.id, prior)
        db_session.expire_all()
        assert "Thiếu tệp" in db_session.get(BackupJob, r4.id).error_message

        # Create real archive + sha256
        arch = tmp_path / "good.dump"
        arch.write_bytes(b"PGDMP-body")
        sha_file = Path(f"{arch}.sha256")
        valid_sha = backup_service._sha256_file(arch)

        # P5: SHA-256 mismatch
        sha_file.write_text("0" * 64 + "\n", encoding="utf-8")
        _, r5 = _make_pair(str(arch))
        backup_service.execute_pg_restore_job(r5.id, prior)
        db_session.expire_all()
        assert "SHA-256" in db_session.get(BackupJob, r5.id).error_message

        # Restore valid SHA for remaining paths
        sha_file.write_text(f"{valid_sha}\n", encoding="utf-8")

        # P6: pg_restore --list fails
        _, r6 = _make_pair(str(arch))
        monkeypatch.setattr(backup_service.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=1, stdout="", stderr="bad list"))
        backup_service.execute_pg_restore_job(r6.id, prior)
        db_session.expire_all()
        assert db_session.get(BackupJob, r6.id).status == "FAILED"

        # P7 & P8: invalid target_db sanitized + createdb fails
        _, r7 = _make_pair(str(arch), target_loc="INVALID-DB-NAME;DROP")
        def _fail_at_createdb(cmd, **kw):
            if "--list" in cmd:
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            return SimpleNamespace(returncode=1, stdout="", stderr="createdb err")
        monkeypatch.setattr(backup_service.subprocess, "run", _fail_at_createdb)
        backup_service.execute_pg_restore_job(r7.id, prior)
        db_session.expire_all()
        assert "createdb err" in db_session.get(BackupJob, r7.id).error_message

        # P9: pg_restore fails
        _, r9 = _make_pair(str(arch))
        def _fail_at_restore(cmd, **kw):
            if "--exit-on-error" in cmd:
                return SimpleNamespace(returncode=1, stdout="", stderr="restore err")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        monkeypatch.setattr(backup_service.subprocess, "run", _fail_at_restore)
        backup_service.execute_pg_restore_job(r9.id, prior)
        db_session.expire_all()
        assert "restore err" in db_session.get(BackupJob, r9.id).error_message

        # P10: psql sync_document_counters fails
        _, r10 = _make_pair(str(arch))
        def _fail_at_psql(cmd, **kw):
            if "-c" in cmd:
                return SimpleNamespace(returncode=1, stdout="", stderr="sync err")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        monkeypatch.setattr(backup_service.subprocess, "run", _fail_at_psql)
        backup_service.execute_pg_restore_job(r10.id, prior)
        db_session.expire_all()
        assert "sync err" in db_session.get(BackupJob, r10.id).error_message

        # P11: Unexpected exception during subprocess
        _, r11 = _make_pair(str(arch))
        def _boom(cmd, **kw):
            raise OSError("subprocess crash")
        monkeypatch.setattr(backup_service.subprocess, "run", _boom)
        backup_service.execute_pg_restore_job(r11.id, prior)
        db_session.expire_all()
        assert "subprocess crash" in db_session.get(BackupJob, r11.id).error_message

        # P11b: Exception when restore_job cannot be reloaded after rollback (if restore_job False branch)
        class _VanishingSession:
            def __init__(self):
                self.calls = 0

            def scalar(self, *a, **kw):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("transient connection lost")
                return None

            def rollback(self):
                pass

            def close(self):
                pass

        orig_session_local = backup_service.SessionLocal
        monkeypatch.setattr(backup_service, "SessionLocal", lambda: _VanishingSession())
        backup_service.execute_pg_restore_job(r11.id, prior)
        monkeypatch.setattr(backup_service, "SessionLocal", orig_session_local)

        # P2b: source_job missing in DB while restore_job has source_backup_id
        _, r_missing_src = _make_pair(str(arch))
        orig_sess_cls = backup_service.SessionLocal

        class _MissingSourceProxy:
            def __init__(self, inner):
                self._inner = inner
                self._calls = 0

            def scalar(self, *a, **kw):
                self._calls += 1
                if self._calls == 2:
                    return None
                return self._inner.scalar(*a, **kw)

            def commit(self):
                return self._inner.commit()

            def rollback(self):
                return self._inner.rollback()

            def close(self):
                return self._inner.close()

        monkeypatch.setattr(backup_service, "SessionLocal", lambda: _MissingSourceProxy(orig_sess_cls()))
        backup_service.execute_pg_restore_job(r_missing_src.id, prior)
        monkeypatch.setattr(backup_service, "SessionLocal", orig_sess_cls)
        db_session.expire_all()
        assert db_session.get(BackupJob, r_missing_src.id).status == "FAILED"
        assert "không tìm thấy" in db_session.get(BackupJob, r_missing_src.id).error_message.lower()

        # P12: Full SUCCEEDED path (also exercises empty PG password branch)
        _, r12 = _make_pair(str(arch), target_loc="bluemoon_restored_ok")
        monkeypatch.setattr(
            backup_service,
            "_parse_pg_url",
            lambda: {"host": "127.0.0.1", "port": "5432", "username": "postgres", "password": "", "database": "bluemoon_db"},
        )
        monkeypatch.setattr(backup_service.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=0, stdout="", stderr=""))
        backup_service.execute_pg_restore_job(r12.id, prior)
        db_session.expire_all()
        final = db_session.get(BackupJob, r12.id)
        assert final.status == "SUCCEEDED"
        assert final.storage_location == "bluemoon_restored_ok"


class TestSystemRouterBranches:
    """Covers remaining uncovered branches in backend/app/routers/system.py."""

    def test_backup_list_status_filter_detail_policy_and_restore_guards(self, client, db_session, auth_headers_admin, monkeypatch):
        from app.routers import system as system_router_mod
        monkeypatch.setattr(system_router_mod, "execute_pg_restore_job", lambda *a, **kw: None)
        # Update backup policy (all 4 fields)
        r_pol = client.patch(
            "/api/v1/system/backup-policy",
            headers=auth_headers_admin,
            json={
                "cron_schedule": "30 3 * * *",
                "retention_days": 45,
                "storage_target": "./backups_custom",
                "enabled": False,
            },
        )
        assert r_pol.status_code == 200
        assert r_pol.json()["retention_days"] == 45
        assert r_pol.json()["enabled"] is False

        # Seed a QUEUED job and a SUCCEEDED job
        j_q = backup_service.create_backup_job(db_session, requested_by=1, status="QUEUED")
        j_ok = backup_service.create_backup_job(db_session, requested_by=1, status="SUCCEEDED", file_path="/tmp/a.dump", size_bytes=100)

        # listBackups valid & unknown status filter
        assert client.get("/api/v1/system/backups?status=succeeded", headers=auth_headers_admin).status_code == 200
        assert client.get("/api/v1/system/backups?status=custom_unknown", headers=auth_headers_admin).json()["total"] == 0

        # getBackupJob 200 & 404
        assert client.get(f"/api/v1/system/backups/{j_ok.id}", headers=auth_headers_admin).status_code == 200
        assert client.get("/api/v1/system/backups/999999", headers=auth_headers_admin).status_code == 404

        # restoreBackup 404 & 409 BACKUP_NOT_SUCCEEDED
        assert client.post("/api/v1/system/backups/999999/restore", headers=auth_headers_admin).status_code == 404
        r_bad = client.post(f"/api/v1/system/backups/{j_q.id}/restore", headers=auth_headers_admin)
        assert r_bad.status_code == 409 and r_bad.json()["code"] == "BACKUP_NOT_SUCCEEDED"

        # restoreBackup 202 then second concurrent restore -> 409 RESTORE_IN_PROGRESS
        r_acc = client.post(f"/api/v1/system/backups/{j_ok.id}/restore", headers=auth_headers_admin)
        assert r_acc.status_code == 202
        r_dup = client.post(f"/api/v1/system/backups/{j_ok.id}/restore", headers=auth_headers_admin)
        assert r_dup.status_code == 409 and r_dup.json()["code"] == "RESTORE_IN_PROGRESS"


# =====================================================================
# 4. CFG BASIS PATHS — revenue_report.py & donation_settlement.py
# =====================================================================


class TestRevenueAndSettlementWhiteboxCFG:
    """Covers uncovered branches in revenue_report.py (65.6% -> 90%+) and donation_settlement.py."""

    def test_dt_to_vn_month_branches(self):
        assert _dt_to_vn_month(None) is None
        assert _dt_to_vn_month(datetime(2026, 10, 31, 18, 0, 0, tzinfo=timezone.utc)) == date(2026, 11, 1)
        assert _dt_to_vn_month(datetime(2026, 11, 5, 10, 0, 0)) == date(2026, 11, 1)

    def test_compute_period_collection_stats_all_cfg_branches(self, db_session):
        # Branch 1: Empty period (0 invoices)
        bp_empty = BillingPeriod(
            period_month=date(2026, 8, 1),
            name="Kỳ rỗng 08/2026",
            cycle="MONTHLY",
            due_date=date(2026, 8, 15),
            status="OPEN",
            created_by=2,
        )
        db_session.add(bp_empty)
        db_session.commit()
        stats_empty = compute_period_collection_stats(db_session, bp_empty)
        assert stats_empty.receivable == 0 and stats_empty.collection_rate_pct == 0.0
        assert _aggregate_period_mandatory_rows(db_session, bp_empty, RevenueGroupBy.FEE_TYPE) == []

        # Branch 2: Period with paid, partial, unpaid + zero-receivable edge + other period skip
        apt1 = Apartment(code="WB01", address="Căn WB01", floor=1, area_m2=Decimal("50.00"), status="ACTIVE")
        apt2 = Apartment(code="WB02", address="Căn WB02", floor=1, area_m2=Decimal("50.00"), status="ACTIVE")
        apt3 = Apartment(code="WB03", address="Căn WB03", floor=1, area_m2=Decimal("50.00"), status="ACTIVE")
        db_session.add_all([apt1, apt2, apt3])
        db_session.flush()
        hh1 = Household(household_code="H-WB01", status="ACTIVE", contact_phone="0901", contact_email="wb1@local")
        hh2 = Household(household_code="H-WB02", status="ACTIVE", contact_phone="0902", contact_email="wb2@local")
        hh3 = Household(household_code="H-WB03", status="ACTIVE", contact_phone="0903", contact_email="wb3@local")
        db_session.add_all([hh1, hh2, hh3])
        db_session.flush()

        ft = FeeType(
            code="WB_QL",
            name="Phí QL WB",
            fee_group="MANAGEMENT",
            calc_method="PER_HOUSEHOLD",
            unit_label="hộ",
            is_mandatory=True,
            is_pass_through=False,
            status="ACTIVE",
        )
        db_session.add(ft)
        db_session.flush()

        bp1 = BillingPeriod(period_month=date(2026, 9, 1), name="Kỳ 09/2026", cycle="MONTHLY", due_date=date(2026, 9, 15), status="OPEN", created_by=2)
        bp2 = BillingPeriod(period_month=date(2026, 10, 1), name="Kỳ 10/2026", cycle="MONTHLY", due_date=date(2026, 10, 15), status="OPEN", created_by=2)
        bp3 = BillingPeriod(period_month=date(2026, 11, 1), name="Kỳ 11/2026", cycle="MONTHLY", due_date=date(2026, 11, 15), status="OPEN", created_by=2)
        db_session.add_all([bp1, bp2, bp3])
        db_session.flush()

        # Period 1: hh1 paid, hh2 partial, hh3 unpaid
        inv1 = Invoice(billing_period_id=bp1.id, household_id=hh1.id, apartment_id=apt1.id, apartment_area=Decimal("50.00"), fee_amount=Decimal("100000"), discount_amount=Decimal("0"), previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("100000"), paid_amount=Decimal("100000"), status="PAID")
        inv2 = Invoice(billing_period_id=bp1.id, household_id=hh2.id, apartment_id=apt2.id, apartment_area=Decimal("50.00"), fee_amount=Decimal("100000"), discount_amount=Decimal("0"), previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("100000"), paid_amount=Decimal("40000"), status="PARTIAL")
        inv3 = Invoice(billing_period_id=bp1.id, household_id=hh3.id, apartment_id=apt3.id, apartment_area=Decimal("50.00"), fee_amount=Decimal("100000"), discount_amount=Decimal("0"), previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("100000"), paid_amount=Decimal("0"), status="UNPAID")
        # Period 2: hh1 zero-receivable (100% exempt -> rec_int == 0, debt_int == 0 -> rate=100.0)
        inv_zero = Invoice(billing_period_id=bp2.id, household_id=hh1.id, apartment_id=apt1.id, apartment_area=Decimal("50.00"), fee_amount=Decimal("100000"), discount_amount=Decimal("100000"), previous_debt=Decimal("0"), credit_applied=Decimal("0"), total_due=Decimal("0"), paid_amount=Decimal("0"), status="PAID")
        db_session.add_all([inv1, inv2, inv3, inv_zero])
        db_session.flush()

        ii1 = InvoiceItem(invoice_id=inv1.id, fee_type_id=ft.id, description="QL", quantity=Decimal("1"), unit_price=Decimal("100000"), gross_amount=Decimal("100000"), discount_amount=Decimal("0"), net_amount=Decimal("100000"), credit_applied=Decimal("0"), paid_amount=Decimal("100000"))
        ii2 = InvoiceItem(invoice_id=inv2.id, fee_type_id=ft.id, description="QL", quantity=Decimal("1"), unit_price=Decimal("100000"), gross_amount=Decimal("100000"), discount_amount=Decimal("0"), net_amount=Decimal("100000"), credit_applied=Decimal("0"), paid_amount=Decimal("40000"))
        ii3 = InvoiceItem(invoice_id=inv3.id, fee_type_id=ft.id, description="QL", quantity=Decimal("1"), unit_price=Decimal("100000"), gross_amount=Decimal("100000"), discount_amount=Decimal("0"), net_amount=Decimal("100000"), credit_applied=Decimal("0"), paid_amount=Decimal("0"))
        ii_zero = InvoiceItem(invoice_id=inv_zero.id, fee_type_id=ft.id, description="QL", quantity=Decimal("1"), unit_price=Decimal("100000"), gross_amount=Decimal("100000"), discount_amount=Decimal("100000"), net_amount=Decimal("0"), credit_applied=Decimal("0"), paid_amount=Decimal("0"))
        db_session.add_all([ii1, ii2, ii3, ii_zero])
        db_session.flush()

        p1 = Payment(receipt_no="BL-WB-001", household_id=hh1.id, paid_at=datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc), amount=Decimal("120000"), allocated_amount=Decimal("100000"), credit_amount=Decimal("20000"), method="CASH", collected_by=6, status="VALID", idempotency_key="wb-pay-1")
        p2 = Payment(receipt_no="BL-WB-002", household_id=hh2.id, paid_at=datetime(2026, 9, 6, 10, 0, tzinfo=timezone.utc), amount=Decimal("40000"), allocated_amount=Decimal("40000"), credit_amount=Decimal("0"), method="BANK_TRANSFER", collected_by=2, status="VALID", idempotency_key="wb-pay-2")
        db_session.add_all([p1, p2])
        db_session.flush()
        db_session.add_all([
            PaymentAllocation(payment_id=p1.id, invoice_item_id=ii1.id, amount=Decimal("100000")),
            PaymentAllocation(payment_id=p2.id, invoice_item_id=ii2.id, amount=Decimal("40000")),
        ])

        # Also add utility + donation rows so build_revenue_report exercises all 3 streams across all group_by modes
        prov = ServiceProvider(name="EVN WB", service_type="ELECTRIC")
        ft_u = FeeType(code="WB_ELEC", name="Điện WB", fee_group="UTILITY", calc_method="METERED", unit_label="kWh", is_mandatory=True, is_pass_through=True, status="ACTIVE")
        camp = DonationCampaign(code="WB_CAMP", name="Quỹ WB", start_date=date(2026, 9, 1), end_date=date(2026, 12, 31), status="ACTIVE", created_by=2)
        db_session.add_all([prov, ft_u, camp])
        db_session.flush()

        ubill = UtilityBill(household_id=hh1.id, provider_id=prov.id, fee_type_id=ft_u.id, service_type="ELECTRIC", billing_month=date(2026, 9, 1), amount=Decimal("200000"), paid_amount=Decimal("0"), status="UNPAID", due_date=date(2026, 9, 20))
        db_session.add(ubill)
        db_session.flush()
        upay = UtilityPayment(receipt_no="TH-WB-001", household_id=hh1.id, provider_id=prov.id, billing_month=date(2026, 9, 1), paid_at=datetime(2026, 9, 10, 10, 0, tzinfo=timezone.utc), amount=Decimal("200000"), method="CASH", collected_by=6, status="VALID", idempotency_key="wb-upay-1")
        db_session.add(upay)
        db_session.flush()
        db_session.add(UtilityPaymentAllocation(utility_payment_id=upay.id, utility_bill_id=ubill.id, amount=Decimal("200000")))

        don = Donation(voucher_no="QT-WB-001", campaign_id=camp.id, household_id=hh1.id, amount=Decimal("50000"), method="CASH", donated_at=datetime(2026, 9, 12, 10, 0, tzinfo=timezone.utc), collected_by=6, status="VALID")
        db_session.add(don)
        db_session.commit()

        s1 = compute_period_collection_stats(db_session, bp1)
        assert s1.paid_households_count == 1 and s1.partial_households_count == 1 and s1.unpaid_households_count == 1
        s2 = compute_period_collection_stats(db_session, bp2)
        assert s2.receivable == 0 and s2.collection_rate_pct == 100.0
        s3 = compute_period_collection_stats(db_session, bp3)
        assert s3.receivable == 0 and s3.collection_rate_pct == 0.0

        # Exercise build_revenue_report across invalid range, 404 period, and all 4 group_by modes
        with pytest.raises(AppAPIException) as exc_dt:
            build_revenue_report(db_session, from_date=date(2026, 12, 1), to_date=date(2026, 1, 1))
        assert exc_dt.value.status_code == 400

        with pytest.raises(AppAPIException) as exc_nf:
            build_revenue_report(db_session, billing_period_id=999999)
        assert exc_nf.value.status_code == 404

        for gb in tuple(RevenueGroupBy):
            rep_p, _ = build_revenue_report(db_session, billing_period_id=bp1.id, group_by=gb)
            assert rep_p.total_receivable == 300000
            rep_range, _ = build_revenue_report(
                db_session,
                from_date=date(2026, 9, 1),
                to_date=date(2026, 9, 30),
                group_by=gb,
            )
            assert rep_range.management_collected == 160000
            assert rep_range.utility_collected == 200000
            assert rep_range.donation_collected == 50000

        # Export XLSX & PDF branches (with from/to, from-only, to-only, period)
        rep_all, p_obj = build_revenue_report(db_session, billing_period_id=bp1.id, group_by=RevenueGroupBy.FEE_TYPE)
        assert export_revenue_xlsx(rep_all, period=p_obj)[:2] == b"PK"
        assert export_revenue_pdf(rep_all, from_date=date(2026, 9, 1))[:5] == b"%PDF-"
        assert export_revenue_pdf(rep_all, to_date=date(2026, 9, 30))[:5] == b"%PDF-"

        # Donation settlement uncovered branches
        with pytest.raises(AppAPIException) as exc_ds1:
            build_donation_settlements(db_session, from_date=date(2026, 12, 1), to_date=date(2026, 1, 1))
        assert exc_ds1.value.status_code == 400
        with pytest.raises(AppAPIException) as exc_ds2:
            build_donation_settlements(db_session, campaign_id=999999)
        assert exc_ds2.value.status_code == 404

        ds = build_donation_settlements(db_session, campaign_id=camp.id, from_date=date(2026, 9, 1), to_date=date(2026, 9, 30))
        assert ds.grand_total_collected == 50000
        assert "Từ" in _settlement_subtitle(date(2026, 9, 1), date(2026, 9, 30))
        assert "Từ" in _settlement_subtitle(date(2026, 9, 1), None)
        assert "Đến" in _settlement_subtitle(None, date(2026, 9, 30))
        assert export_settlement_xlsx(ds, date(2026, 9, 1), date(2026, 9, 30))[:2] == b"PK"
        assert export_settlement_pdf(ds, date(2026, 9, 1), date(2026, 9, 30))[:5] == b"%PDF-"


# =====================================================================
# 5. SCHEMAS & IMPORT HELPERS WHITE-BOX BRANCHES
# =====================================================================


class TestSchemasAndImportHelpersBranches:
    """Covers uncovered validator branches in common.py, system.py, household.py, import_service.py."""

    def test_common_round_vnd_and_validate_positive_vnd(self):
        assert round_vnd(None) == 0
        assert round_vnd(Decimal("1234.5")) == 1235
        assert round_vnd(1234.5) == 1235
        assert round_vnd(500) == 500
        assert round_vnd("700") == 700

        assert validate_positive_vnd(" 1500 ", "Số tiền") == 1500
        for bad in (True, 12.5, "abc", None, 0, -5):
            with pytest.raises(ValueError):
                validate_positive_vnd(bad, "Số tiền")

        pm = PageMeta(page=1, page_size=20, total=41)
        assert pm.total_pages == 3

    def test_system_backup_policy_update_validators(self):
        p = BackupPolicyUpdate(cron_schedule=None, storage_target=None)
        assert p.cron_schedule is None and p.storage_target is None
        p2 = BackupPolicyUpdate(cron_schedule="0   2  *  *  *", storage_target="  /mnt/bk  ")
        assert p2.cron_schedule == "0 2 * * *" and p2.storage_target == "/mnt/bk"
        with pytest.raises(ValidationError):
            BackupPolicyUpdate(cron_schedule="0 2 * *")
        with pytest.raises(ValidationError):
            BackupPolicyUpdate(storage_target="   ")

    def test_household_schema_validators(self):
        base_head = {
            "full_name": "Nguyễn A",
            "date_of_birth": date(1990, 1, 1),
            "gender": "NAM",
            "permanent_address": "Hà Nội",
        }
        # Blank strings, bad gender, blank/bad cccd, blank/bad email
        with pytest.raises(ValidationError):
            ResidentCreate(**{**base_head, "full_name": "   "})
        with pytest.raises(ValidationError):
            ResidentCreate(**{**base_head, "gender": "UNKNOWN"})
        with pytest.raises(ValidationError):
            ResidentCreate(**{**base_head, "cccd": "123"})
        assert ResidentCreate(**{**base_head, "cccd": "   ", "no_cccd_reason": "  ", "email": "  "}).cccd is None
        with pytest.raises(ValidationError):
            ResidentCreate(**{**base_head, "email": "not-an-email"})

        with pytest.raises(ValidationError):
            HouseholdCreate(household_code="   ", apartment_id=1, contact_phone="0901", head=base_head)
        with pytest.raises(ValidationError):
            HouseholdCreate(household_code="H1", apartment_id=1, contact_phone="0901", contact_email="bad", head=base_head)
        assert HouseholdCreate(household_code="H1", apartment_id=1, contact_phone="0901", contact_email="   ", head=base_head).contact_email is None

        assert HouseholdUpdate(contact_email="   ").contact_email is None
        with pytest.raises(ValidationError):
            HouseholdUpdate(contact_email="bad-mail")
        with pytest.raises(ValidationError):
            HouseholdDeactivate(reason="   ")
        with pytest.raises(ValidationError):
            HeadMemberRelationUpdate(resident_id=1, relationship_to_head="   ")

    def test_import_service_helpers_and_fuzzy_headers(self, db_session):
        assert _parse_date(None) is None
        assert _parse_date(datetime(2026, 5, 1, 12, 0)) == date(2026, 5, 1)
        assert _parse_date(date(2026, 5, 1)) == date(2026, 5, 1)
        assert _parse_date("   ") is None
        assert _parse_date("01/05/2026") == date(2026, 5, 1)
        assert _parse_date("01-05-2026") == date(2026, 5, 1)
        assert _parse_date("invalid-date") is None
        assert _parse_date(12345) is None

        assert _is_truthy(None) is False
        assert _is_truthy(True) is True
        assert _is_truthy("CÓ") is True
        assert _is_truthy("KHÔNG") is False

        assert _normalize_gender(None) is None
        assert _normalize_gender("nam") == "NAM"
        assert _normalize_gender("Nữ") == "NU"
        assert _normalize_gender("Khác") == "KHAC"
        assert _normalize_gender("???") is None

        # Fuzzy/partial header fallback (lines 129-133)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append([
            "Cột Mã căn hộ (*)",
            "Cột Tầng (*)",
            "Cột Diện tích (m2) (*)",
            "Cột Mã hộ (*)",
            "Cột Họ và tên (*)",
            "Cột Ngày sinh (*)",
            "Cột Giới tính (*)",
            "Cột Số CCCD (*)",
            "Cột Là chủ hộ",
        ])
        ws.append(["IMP99", 5, 70, "H-IMP99", "Lê Văn Nhập", "15/05/1992", "Nam", "001092009999", "Có"])
        buf = io.BytesIO()
        wb.save(buf)
        parsed = _parse_and_validate_excel(buf.getvalue(), db_session)
        assert parsed["errors"] == []
        assert len(parsed["rows_data"]) == 1

    def test_import_service_excel_validation_and_rollback_branches(self, db_session, monkeypatch):
        from app.services.import_service import import_residents_excel
        from app.models.user import User, Role

        # 1. Empty workbook (header + blank row only) -> 400 VALIDATION_ERROR
        wb_empty = openpyxl.Workbook()
        ws_e = wb_empty.active
        ws_e.append(["apartment_code", "floor", "area_m2", "household_code", "full_name", "date_of_birth", "gender", "cccd", "no_cccd_reason", "is_head"])
        ws_e.append([None, "", "   ", None, None, None, None, None, None, None])
        buf_e = io.BytesIO()
        wb_empty.save(buf_e)
        with pytest.raises(AppAPIException) as exc_empty:
            _parse_and_validate_excel(buf_e.getvalue(), db_session)
        assert exc_empty.value.status_code == 400

        # 2. Multi-row workbook exercising every cell validation branch
        wb_err = openpyxl.Workbook()
        ws = wb_err.active
        ws.append([
            "apartment_code", "floor", "area_m2", "household_code",
            "full_name", "date_of_birth", "gender", "cccd", "no_cccd_reason", "is_head",
        ])
        # Blank row skipped
        ws.append([None, None, None, None, None, None, None, None, None, None])
        # Missing apt_code, floor=True (bool), area_m2=True (bool), missing hcode, missing name, invalid dob
        ws.append(["", True, True, "", "", "bad-date", "NAM", "", "", "Có"])
        # Non-positive floor, non-positive area, >=14 bad CCCD with ".0" suffix
        ws.append(["WB-ERR1", 0, -10, "H-WBERR1", "Trần A", "1990-01-01", "NAM", "12345.0", "", "Có"])
        # <14 bad CCCD
        ws.append(["WB-ERR2", 2, 55, "H-WBERR2", "Bé B", "2020-05-05", "NU", "999", "", "Không"])
        # <14 missing no_cccd_reason (column present -> error)
        ws.append(["WB-ERR2", 2, 55, "H-WBERR2", "Bé C", "2021-05-05", "NU", "", "", "Không"])
        # Same household_code mapped to different apartment_code
        ws.append(["WB-ERR3", 3, 60, "H-WBERR1", "Trần D", "1992-01-01", "NAM", "001092008888", "", "Không"])
        buf_err = io.BytesIO()
        wb_err.save(buf_err)
        parsed_err = _parse_and_validate_excel(buf_err.getvalue(), db_session)
        fields = {e["field"] for e in parsed_err["errors"]}
        assert {"apartment_code", "floor", "area_m2", "household_code", "full_name", "date_of_birth", "cccd", "no_cccd_reason"}.issubset(fields)

        # 3. Valid import with existing username collision (res_h_impcol -> res_h_impcol_1)
        res_role = db_session.query(Role).filter(Role.code == "RESIDENT").first()
        db_session.add(
            User(
                username="res_h_impcol",
                password_hash="x" * 60,
                full_name="Existing Collision",
                role_id=res_role.id,
                is_active=True,
                must_change_password=False,
                failed_login_count=0,
            )
        )
        db_session.commit()

        wb_ok = openpyxl.Workbook()
        ws_ok = wb_ok.active
        ws_ok.append(["apartment_code", "floor", "area_m2", "household_code", "full_name", "date_of_birth", "gender", "cccd", "is_head"])
        ws_ok.append(["IMP-COL1", 4, 68, "H_IMPCOL", "Phạm Văn Trùng", "1989-08-08", "NAM", "001089007777.0", "Có"])
        buf_ok = io.BytesIO()
        wb_ok.save(buf_ok)

        res_imp = import_residents_excel(buf_ok.getvalue(), db_session, current_user_id=1)
        assert res_imp.households_created == 1
        assert res_imp.created_accounts[0].username == "res_h_impcol_1"

        # 4. Unexpected DB error during import_excel_data -> rollback + 500
        wb_ok2 = openpyxl.Workbook()
        ws_ok2 = wb_ok2.active
        ws_ok2.append(["apartment_code", "floor", "area_m2", "household_code", "full_name", "date_of_birth", "gender", "cccd", "is_head"])
        ws_ok2.append(["IMP-FAIL1", 4, 68, "H_IMPFAIL1", "Phạm Lỗi", "1989-08-08", "NAM", "001089007778", "Có"])
        buf_ok2 = io.BytesIO()
        wb_ok2.save(buf_ok2)

        def _boom_commit():
            raise RuntimeError("simulated commit failure")

        monkeypatch.setattr(db_session, "commit", _boom_commit)
        with pytest.raises(AppAPIException) as exc_500:
            import_residents_excel(buf_ok2.getvalue(), db_session, current_user_id=1)
        assert exc_500.value.status_code == 500


# =====================================================================
# 6. UTILITIES ROUTER WHITE-BOX BRANCHES
# =====================================================================


class TestUtilitiesRouterBranches:
    """Covers uncovered query-filter, validation, conflict, and replay branches in routers/utilities.py."""

    def test_utilities_router_filter_subscription_bill_and_payment_branches(
        self, client, db_session, auth_headers_accountant, auth_headers_treasurer
    ):
        from app.models.property import ApartmentOccupancy

        apt = Apartment(code="UWB-101", address="Tầng 1, Chung cư BlueMoon", floor=1, area_m2=Decimal("65.00"), status="ACTIVE")
        hh = Household(household_code="H-UWB101", status="ACTIVE", contact_phone="0911222333")
        hh2 = Household(household_code="H-UWB102", status="ACTIVE", contact_phone="0911222334")
        prov_net = ServiceProvider(name="FPT WB", service_type="INTERNET", is_active=True)
        prov_inactive = ServiceProvider(name="Old ISP WB", service_type="INTERNET", is_active=False)
        ft_net = FeeType(
            code="WB_NET",
            name="Internet WB",
            fee_group="UTILITY",
            calc_method="PER_HOUSEHOLD",
            unit_label="tháng",
            is_mandatory=True,
            is_pass_through=True,
            status="ACTIVE",
        )
        ft_net_norate = FeeType(
            code="WB_NET_NR",
            name="Internet NoRate WB",
            fee_group="UTILITY",
            calc_method="PER_HOUSEHOLD",
            unit_label="tháng",
            is_mandatory=True,
            is_pass_through=True,
            status="ACTIVE",
        )
        ft_mgmt = FeeType(
            code="WB_MGMT_U",
            name="Quản lý WB",
            fee_group="MANAGEMENT",
            calc_method="PER_HOUSEHOLD",
            unit_label="tháng",
            is_mandatory=True,
            is_pass_through=False,
            status="ACTIVE",
        )
        db_session.add_all([apt, hh, hh2, prov_net, prov_inactive, ft_net, ft_net_norate, ft_mgmt])
        db_session.flush()
        db_session.add(ApartmentOccupancy(apartment_id=apt.id, household_id=hh.id, start_date=date(2026, 1, 1)))
        db_session.add(
            FeeRate(
                fee_type_id=ft_net.id,
                unit_price=Decimal("220000"),
                effective_from=date(2026, 1, 1),
            )
        )
        db_session.commit()

        # 1. GET filters on readings, subscriptions, bills, payments
        assert client.get(
            f"/api/v1/utility-readings?provider_id={prov_net.id}&fee_type_id={ft_net.id}&household_id={hh.id}",
            headers=auth_headers_accountant,
        ).status_code == 200
        assert client.get(
            f"/api/v1/utility-subscriptions?household_id={hh.id}&provider_id={prov_net.id}&status=ACTIVE",
            headers=auth_headers_accountant,
        ).status_code == 200
        assert client.get(
            f"/api/v1/utility-bills?billing_month=2026-09-01&provider_id={prov_net.id}&household_id={hh.id}&status=UNPAID",
            headers=auth_headers_accountant,
        ).status_code == 200
        assert client.get(
            f"/api/v1/utility-payments?household_id={hh.id}&provider_id={prov_net.id}&billing_month=2026-09-01&status=VALID",
            headers=auth_headers_accountant,
        ).status_code == 200

        # 2. Subscription creation error branches: inactive provider 404, missing fee_type 404, non-pass-through 400, no unit_price 400
        assert client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_inactive.id, "fee_type_id": ft_net.id, "effective_from": "2026-01-01"},
        ).status_code == 404
        assert client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_net.id, "fee_type_id": 999999, "effective_from": "2026-01-01"},
        ).status_code == 404
        assert client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_net.id, "fee_type_id": ft_mgmt.id, "effective_from": "2026-01-01"},
        ).status_code == 400
        assert client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_net.id, "fee_type_id": ft_net_norate.id, "effective_from": "2026-01-01"},
        ).status_code == 400

        # Create valid subscription (rate fallback from FeeRate), duplicate 409, generate bills (404 provider & valid provider), deactivate + 409 already inactive
        r_sub = client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_net.id, "fee_type_id": ft_net.id, "effective_from": "2026-01-01"},
        )
        assert r_sub.status_code == 201
        sub_id = r_sub.json()["id"]

        assert client.post(
            "/api/v1/utility-subscriptions",
            headers=auth_headers_accountant,
            json={"household_id": hh.id, "provider_id": prov_net.id, "fee_type_id": ft_net.id, "effective_from": "2026-01-01"},
        ).status_code == 409

        # Generate bills: 404 provider + valid provider_id
        assert client.post(
            "/api/v1/utility-bills/generate",
            headers=auth_headers_accountant,
            json={"billing_month": "2026-09-01", "provider_id": 999999, "due_date": "2026-09-20"},
        ).status_code == 404
        r_gen = client.post(
            "/api/v1/utility-bills/generate",
            headers=auth_headers_accountant,
            json={"billing_month": "2026-09-01", "provider_id": prov_net.id, "due_date": "2026-09-20"},
        )
        assert r_gen.status_code == 200
        assert r_gen.json()["bills_created"] >= 1

        # Deactivate subscription (200) then repeat (409)
        assert client.post(f"/api/v1/utility-subscriptions/{sub_id}/deactivate", headers=auth_headers_accountant).status_code == 200
        assert client.post(f"/api/v1/utility-subscriptions/{sub_id}/deactivate", headers=auth_headers_accountant).status_code == 409

        # Fetch created bill via GET /utility-bills/{id} (200)
        bill = db_session.query(UtilityBill).filter(
            UtilityBill.household_id == hh.id, UtilityBill.provider_id == prov_net.id
        ).first()
        assert bill is not None
        assert client.get(f"/api/v1/utility-bills/{bill.id}", headers=auth_headers_accountant).status_code == 200

        # 3. Utility payment validation, conflict, replay, and double-cancel branches
        base_pay = {
            "household_id": hh.id,
            "provider_id": prov_net.id,
            "billing_month": "2026-09-01",
            "amount": 220000,
            "method": "CASH",
            "note": "Thu tiền internet WB",
            "allocations": [{"utility_bill_id": bill.id, "amount": 220000}],
        }
        # Short Idempotency-Key -> 400
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "short"},
            json=base_pay,
        ).status_code == 400
        # BANK_TRANSFER without note -> 400
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-bank-nonote-01"},
            json={**base_pay, "method": "BANK_TRANSFER", "note": ""},
        ).status_code == 400
        # Provider not found -> 404
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-prov404-01"},
            json={**base_pay, "provider_id": 999999},
        ).status_code == 404
        # total_alloc > amount -> 409
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-overalloc-01"},
            json={**base_pay, "amount": 100000, "allocations": [{"utility_bill_id": bill.id, "amount": 220000}]},
        ).status_code == 409
        # total_alloc < amount -> 400
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-underalloc-01"},
            json={**base_pay, "amount": 220000, "allocations": [{"utility_bill_id": bill.id, "amount": 100000}]},
        ).status_code == 400
        # Missing utility_bill_id -> 404
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-bill404-01"},
            json={**base_pay, "allocations": [{"utility_bill_id": 999999, "amount": 220000}]},
        ).status_code == 404
        # Mismatched household_id -> 400
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-hhmismatch-01"},
            json={**base_pay, "household_id": hh2.id},
        ).status_code == 400
        # Allocation exceeds remaining -> 409
        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-exceedrem-01"},
            json={**base_pay, "amount": 300000, "allocations": [{"utility_bill_id": bill.id, "amount": 300000}]},
        ).status_code == 409

        # Valid payment (201) -> idempotent replay (200) -> pay already PAID bill (409) -> cancel (200) -> double cancel (409)
        idem_ok = "uwb-key-valid-pay-0001"
        r_pay = client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": idem_ok},
            json=base_pay,
        )
        assert r_pay.status_code == 201
        pay_id = r_pay.json()["id"]

        r_replay = client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": idem_ok},
            json=base_pay,
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["id"] == pay_id

        assert client.post(
            "/api/v1/utility-payments",
            headers={**auth_headers_treasurer, "Idempotency-Key": "uwb-key-paidbill-0002"},
            json=base_pay,
        ).status_code == 409

        assert client.post(
            f"/api/v1/utility-payments/{pay_id}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Hủy kiểm thử phân nhánh hộp trắng"},
        ).status_code == 200
        assert client.post(
            f"/api/v1/utility-payments/{pay_id}/cancel",
            headers=auth_headers_accountant,
            json={"cancel_reason": "Hủy lặp lại kiểm tra 409"},
        ).status_code == 409
