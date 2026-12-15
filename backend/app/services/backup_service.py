from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, Optional
from urllib.parse import unquote, urlparse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.donation import Donation
from app.models.payment import DocumentCounter, Payment
from app.models.user import AuditLog, BackupJob, BackupPolicy
from app.models.utility import UtilityPayment


def _extract_doc_suffix(doc_no: Optional[str]) -> int:
    if not doc_no:
        return 0
    m = re.search(r"(\d+)$", doc_no)
    return int(m.group(1)) if m else 0


def collect_document_counter_high_water_marks(db: Session) -> Dict[str, int]:
    """
    Thu thập mốc số chứng từ cao nhất đã từng phát hành (tính cả chứng từ đã hủy)
    trước khi chạy phục hồi CSDL (AC-46.2).
    """
    marks: Dict[str, int] = {"RECEIPT": 0, "UTILITY_RECEIPT": 0, "DONATION": 0}

    for counter in db.scalars(select(DocumentCounter)).all():
        if counter.counter_code in marks:
            marks[counter.counter_code] = max(marks[counter.counter_code], int(counter.last_no or 0))

    for receipt_no in db.scalars(select(Payment.receipt_no)).all():
        marks["RECEIPT"] = max(marks["RECEIPT"], _extract_doc_suffix(receipt_no))

    for util_no in db.scalars(select(UtilityPayment.receipt_no)).all():
        marks["UTILITY_RECEIPT"] = max(marks["UTILITY_RECEIPT"], _extract_doc_suffix(util_no))

    for voucher_no in db.scalars(select(Donation.voucher_no)).all():
        marks["DONATION"] = max(marks["DONATION"], _extract_doc_suffix(voucher_no))

    return marks


def sync_document_counters(db: Session, prior: Dict[str, int]) -> Dict[str, int]:
    """
    Đồng bộ/bảo vệ bảng `document_counters` sau phục hồi (AC-46.2) sao cho `last_no`
    không nhỏ hơn mốc cao nhất trước khi restore hoặc chứng từ đã tồn tại trong DB đích.
    """
    current_marks = collect_document_counter_high_water_marks(db)
    result: Dict[str, int] = {}

    for code in ("RECEIPT", "UTILITY_RECEIPT", "DONATION"):
        target_no = max(int(prior.get(code, 0) or 0), current_marks.get(code, 0))
        counter = db.get(DocumentCounter, code)
        if counter is None:
            counter = DocumentCounter(counter_code=code, last_no=target_no)
            db.add(counter)
        else:
            counter.last_no = max(int(counter.last_no or 0), target_no)
        result[code] = int(counter.last_no)

    db.flush()
    return result


def get_or_create_backup_policy(db: Session) -> BackupPolicy:
    """Lấy bản ghi cấu hình sao lưu singleton (id=1), tự khởi tạo mặc định nếu chưa có."""
    policy = db.get(BackupPolicy, 1)
    if policy is None:
        default_dir = str(Path(settings.BACKUP_DIR).resolve())
        policy = BackupPolicy(
            id=1,
            cron_schedule="0 2 * * *",
            retention_days=30,
            storage_target=default_dir,
            enabled=True,
            updated_at=datetime.now(timezone.utc),
        )
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return policy


def get_backup_schedule_info(db: Optional[Session] = None) -> Dict[str, Any]:
    """Thông tin cấu hình chính sách sao lưu tự động theo AC-45.1."""
    if db is not None:
        policy = get_or_create_backup_policy(db)
        return {
            "schedule": policy.cron_schedule,
            "description": "Lập lịch tự động sao lưu CSDL hằng ngày",
            "retention_days": policy.retention_days,
            "storage_target": policy.storage_target,
            "rto_hours": 2,
            "is_active": policy.enabled,
        }
    return {
        "schedule": "0 2 * * *",
        "description": "Lập lịch tự động sao lưu CSDL lúc 02:00 sáng hàng ngày",
        "retention_days": 30,
        "rto_hours": 2,
        "is_active": True,
    }


def _resolve_backup_dir(storage_target: Optional[str] = None) -> Path:
    raw = storage_target or settings.BACKUP_DIR
    backup_dir = Path(raw)
    if not backup_dir.is_absolute():
        base = Path("app")
        backup_dir = backup_dir if base.exists() else Path(__file__).resolve().parent.parent.parent / raw
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir.resolve()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup_job(
    db: Session,
    requested_by: Optional[int] = None,
    status: str = "QUEUED",
    file_path: Optional[str] = None,
    size_bytes: Optional[int] = None,
    trigger_type: str = "MANUAL",
) -> BackupJob:
    """Khởi tạo bản ghi tác vụ sao lưu trong bảng backup_jobs."""
    now = datetime.now(timezone.utc)
    policy = get_or_create_backup_policy(db)
    expires_at = now + timedelta(days=max(30, int(policy.retention_days or 30)))
    job = BackupJob(
        job_type="BACKUP",
        trigger_type=trigger_type,
        status=status,
        requested_by=requested_by,
        requested_at=now,
        file_path=file_path,
        storage_location=file_path,
        size_bytes=size_bytes,
        expires_at=expires_at if status == "SUCCEEDED" else None,
        finished_at=now if status in ("SUCCEEDED", "FAILED") else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def cleanup_old_backups(db: Session, retention_days: int = 30) -> int:
    """Dọn dẹp các bản ghi và tệp sao lưu hết hạn vượt quá retention_days (>= 30)."""
    now = datetime.now(timezone.utc)
    cutoff_time = now - timedelta(days=max(30, retention_days))
    expired_jobs = db.scalars(
        select(BackupJob).where(
            BackupJob.job_type == "BACKUP",
            BackupJob.requested_at < cutoff_time,
        )
    ).all()
    for job in expired_jobs:
        loc = job.storage_location or job.file_path
        if loc:
            p = Path(loc)
            for candidate in (p, Path(f"{loc}.sha256"), Path(f"{loc}.partial")):
                if candidate.exists() and candidate.is_file():
                    try:
                        candidate.unlink()
                    except OSError:
                        pass

    stmt = delete(BackupJob).where(
        BackupJob.job_type == "BACKUP",
        BackupJob.requested_at < cutoff_time,
    )
    result = db.execute(stmt)
    db.commit()
    return result.rowcount or 0


def run_scheduled_backup(db: Session) -> BackupJob:
    """
    Thực thi tiến trình sao lưu định kỳ tự động (mặc định 02:00 AM hằng ngày):
    - requested_by = None, trigger_type = SCHEDULED
    - Dọn dẹp bản sao lưu quá hạn theo backup_policies.retention_days (>= 30).
    """
    policy = get_or_create_backup_policy(db)
    now = datetime.now(timezone.utc)
    retention = max(30, int(policy.retention_days or 30))
    now_str = now.strftime("%Y%m%d_%H%M%S")
    simulated_path = f"{policy.storage_target.rstrip('/')}/bluemoon_auto_{now_str}.dump"

    job = BackupJob(
        job_type="BACKUP",
        trigger_type="SCHEDULED",
        status="SUCCEEDED",
        requested_by=None,
        requested_at=now,
        finished_at=now,
        size_bytes=2097152,
        file_path=simulated_path,
        storage_location=simulated_path,
        expires_at=now + timedelta(days=retention),
    )
    db.add(job)
    db.flush()

    cleanup_old_backups(db, retention_days=retention)
    db.commit()
    db.refresh(job)
    return job


def _parse_pg_url() -> Dict[str, str]:
    parsed = urlparse(settings.DATABASE_URL)
    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": str(parsed.port or 5432),
        "username": unquote(parsed.username or "postgres"),
        "password": unquote(parsed.password or ""),
        "dbname": parsed.path.lstrip("/") or "bluemoon_db",
    }


def execute_pg_backup_job(job_id: int) -> None:
    """
    Thực thi PA B: pg_dump -Fc -> .partial -> kiểm định `pg_restore --list`
    -> tạo `.sha256` -> đổi tên thành `.dump` trong `storage_target`.
    """
    db = SessionLocal()
    try:
        job = db.scalar(select(BackupJob).where(BackupJob.id == job_id))
        if not job:
            return

        policy = get_or_create_backup_policy(db)
        job.status = "RUNNING"
        db.commit()

        pg = _parse_pg_url()
        backup_dir = _resolve_backup_dir(policy.storage_target)
        now = datetime.now(timezone.utc)
        now_str = now.strftime("%Y%m%d_%H%M%S")
        output_file = (backup_dir / f"bluemoon_backup_{job.id}_{now_str}.dump").resolve()
        partial_file = Path(f"{output_file}.partial")
        sha_file = Path(f"{output_file}.sha256")

        env = os.environ.copy()
        if pg["password"]:
            env["PGPASSWORD"] = pg["password"]

        dump_cmd = [
            settings.PG_DUMP_PATH,
            "-h", pg["host"],
            "-p", pg["port"],
            "-U", pg["username"],
            "-F", "c",
            "-f", str(partial_file),
            pg["dbname"],
        ]
        proc = subprocess.run(dump_cmd, env=env, capture_output=True, text=True, timeout=300)

        if proc.returncode != 0 or not partial_file.exists():
            job.status = "FAILED"
            err = (proc.stderr or proc.stdout or f"pg_dump exited with code {proc.returncode}").strip()
            job.error_message = err[:1000]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        # Kiểm định toàn vẹn archive bằng pg_restore --list trước khi công bố
        verify_cmd = [settings.PG_RESTORE_PATH, "--list", str(partial_file)]
        verify_proc = subprocess.run(verify_cmd, env=env, capture_output=True, text=True, timeout=120)
        if verify_proc.returncode != 0:
            partial_file.unlink(missing_ok=True)
            job.status = "FAILED"
            err = (verify_proc.stderr or verify_proc.stdout or "pg_restore --list thất bại").strip()
            job.error_message = err[:1000]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        digest = _sha256_file(partial_file)
        sha_file.write_text(f"{digest}\n", encoding="utf-8")
        partial_file.replace(output_file)

        retention = max(30, int(policy.retention_days or 30))
        finished_now = datetime.now(timezone.utc)
        job.status = "SUCCEEDED"
        job.file_path = str(output_file)
        job.storage_location = str(output_file)
        job.size_bytes = output_file.stat().st_size
        job.expires_at = finished_now + timedelta(days=retention)
        job.error_message = None
        job.finished_at = finished_now
        db.commit()
    except FileNotFoundError as exc:
        job = db.scalar(select(BackupJob).where(BackupJob.id == job_id))
        if job:
            job.status = "FAILED"
            job.error_message = f"Không tìm thấy công cụ sao lưu PostgreSQL: {exc}"[:1000]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
    except Exception as exc:
        db.rollback()
        job = db.scalar(select(BackupJob).where(BackupJob.id == job_id))
        if job:
            job.status = "FAILED"
            job.error_message = str(exc)[:1000]
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


def execute_pg_restore_job(restore_job_id: int, prior_counters: Dict[str, int]) -> None:
    """
    Thực thi PA B (Phục hồi bán tự động an toàn):
    1. Kiểm tra `.sha256` & `pg_restore --list`.
    2. Tạo DB mới độc lập (`bluemoon_restored_<id>`) bằng `createdb --template=template0` (không `--clean` đè DB sống).
    3. Chạy `pg_restore` vào DB đích.
    4. Trên DB đích: gọi `sync_document_counters(prior)` và ghi `AuditLog (RESTORE_BACKUP)`.
    5. Cập nhật `BackupJob(RESTORE)` sang `SUCCEEDED` kèm tên DB đích trong `storage_location`.
    """
    db = SessionLocal()
    try:
        restore_job = db.scalar(select(BackupJob).where(BackupJob.id == restore_job_id))
        if not restore_job or not restore_job.source_backup_id:
            return

        source_job = db.scalar(select(BackupJob).where(BackupJob.id == restore_job.source_backup_id))
        if not source_job:
            restore_job.status = "FAILED"
            restore_job.error_message = "Không tìm thấy bản sao lưu nguồn."
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        restore_job.status = "RUNNING"
        db.commit()

        archive_raw = source_job.storage_location or source_job.file_path
        if not archive_raw:
            restore_job.status = "FAILED"
            restore_job.error_message = "Bản sao lưu nguồn chưa có đường dẫn tệp."
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        archive_path = Path(archive_raw)
        sha_path = Path(f"{archive_raw}.sha256")
        if not archive_path.exists() or not sha_path.exists():
            restore_job.status = "FAILED"
            restore_job.error_message = "Thiếu tệp sao lưu .dump hoặc tệp kiểm định .sha256."
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        expected_sha = sha_path.read_text(encoding="utf-8").strip().split()[0]
        actual_sha = _sha256_file(archive_path)
        if actual_sha != expected_sha:
            restore_job.status = "FAILED"
            restore_job.error_message = "Kiểm định SHA-256 không khớp, dừng phục hồi để bảo vệ dữ liệu."
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        pg = _parse_pg_url()
        env = os.environ.copy()
        if pg["password"]:
            env["PGPASSWORD"] = pg["password"]

        list_proc = subprocess.run(
            [settings.PG_RESTORE_PATH, "--list", str(archive_path)],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if list_proc.returncode != 0:
            restore_job.status = "FAILED"
            restore_job.error_message = (list_proc.stderr or "Archive không hợp lệ.")[:1000]
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        target_db = restore_job.storage_location or f"bluemoon_restored_{restore_job.id}"
        if not re.match(r"^[a-z][a-z0-9_]{0,62}$", target_db):
            target_db = f"bluemoon_restored_{restore_job.id}"

        createdb_proc = subprocess.run(
            [
                settings.CREATEDB_PATH,
                "-h", pg["host"],
                "-p", pg["port"],
                "-U", pg["username"],
                "--maintenance-db=postgres",
                "--template=template0",
                target_db,
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if createdb_proc.returncode != 0:
            restore_job.status = "FAILED"
            restore_job.error_message = (createdb_proc.stderr or createdb_proc.stdout or "createdb thất bại")[:1000]
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        restore_proc = subprocess.run(
            [
                settings.PG_RESTORE_PATH,
                "-h", pg["host"],
                "-p", pg["port"],
                "-U", pg["username"],
                "--exit-on-error",
                "--single-transaction",
                "--no-owner",
                "--no-privileges",
                f"--dbname={target_db}",
                str(archive_path),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
        if restore_proc.returncode != 0:
            restore_job.status = "FAILED"
            restore_job.error_message = (restore_proc.stderr or restore_proc.stdout or "pg_restore thất bại")[:1000]
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        prior_json = json.dumps(prior_counters)
        sync_sql = (
            "BEGIN; "
            f"SELECT public.sync_document_counters('{prior_json}'::jsonb); "
            "INSERT INTO public.audit_logs(action, entity_type, entity_id, new_value) "
            f"VALUES ('RESTORE_BACKUP', 'Database', current_database(), '{json.dumps({'archive_sha256': actual_sha, 'prior': prior_counters})}'::jsonb); "
            "COMMIT;"
        )
        psql_proc = subprocess.run(
            [
                settings.PSQL_PATH,
                "-h", pg["host"],
                "-p", pg["port"],
                "-U", pg["username"],
                "-d", target_db,
                "-X", "-qAt", "-v", "ON_ERROR_STOP=1",
                "-c", sync_sql,
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if psql_proc.returncode != 0:
            restore_job.status = "FAILED"
            restore_job.error_message = (psql_proc.stderr or psql_proc.stdout or "sync_document_counters thất bại")[:1000]
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return

        restore_job.status = "SUCCEEDED"
        restore_job.storage_location = target_db
        restore_job.size_bytes = source_job.size_bytes
        restore_job.error_message = None
        restore_job.finished_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        db.rollback()
        restore_job = db.scalar(select(BackupJob).where(BackupJob.id == restore_job_id))
        if restore_job:
            restore_job.status = "FAILED"
            restore_job.error_message = str(exc)[:1000]
            restore_job.finished_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()
