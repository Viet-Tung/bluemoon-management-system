from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac_middleware import AppAPIException, require_roles, sanitize_ip_address
from app.models.user import AuditLog, BackupJob as BackupJobModel, User
from app.schemas.system import (
    BackupJob,
    BackupJobPage,
    BackupJobType,
    BackupPolicy,
    BackupPolicyUpdate,
    BackupStatus,
    BackupTriggerType,
)
from app.services.backup_service import (
    collect_document_counter_high_water_marks,
    execute_pg_backup_job,
    execute_pg_restore_job,
    get_or_create_backup_policy,
)

router = APIRouter(tags=["System"])


@router.post(
    "/backups",
    response_model=BackupJob,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Chạy sao lưu thủ công",
    description="Kích hoạt tiến trình sao lưu CSDL thủ công theo PA B (.partial + pg_restore --list + .sha256) (US-45). Phân quyền: ADMIN.",
    operation_id="createBackup",
)
def create_backup(
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupJob:
    """Kích hoạt sao lưu thủ công, trả về 202 Accepted và ghi AuditLog."""
    policy = get_or_create_backup_policy(db)
    now = datetime.now(timezone.utc)
    new_job = BackupJobModel(
        job_type=BackupJobType.BACKUP.value,
        trigger_type=BackupTriggerType.MANUAL.value,
        status=BackupStatus.QUEUED.value,
        requested_by=current_user.id,
        requested_at=now,
        storage_location=policy.storage_target,
        expires_at=now + timedelta(days=max(30, int(policy.retention_days or 30))),
    )
    db.add(new_job)
    db.flush()

    audit = AuditLog(
        user_id=current_user.id,
        action="CREATE_BACKUP",
        entity_type="SYSTEM",
        entity_id=str(new_job.id),
        new_value={"job_id": new_job.id, "job_type": new_job.job_type, "status": new_job.status},
        ip_address=sanitize_ip_address(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(audit)
    db.commit()
    db.refresh(new_job)

    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        background_tasks.add_task(execute_pg_backup_job, new_job.id)

    return BackupJob.model_validate(new_job)


@router.get(
    "/backups",
    response_model=BackupJobPage,
    status_code=status.HTTP_200_OK,
    summary="Lịch sử sao lưu",
    description="Truy xuất danh sách lịch sử các tác vụ sao lưu và phục hồi CSDL theo phân trang (US-45). Phân quyền: ADMIN.",
    operation_id="listBackups",
)
def list_backups(
    page: int = Query(default=1, ge=1, description="Số trang (bắt đầu từ 1)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Số lượng bản ghi trên một trang (tối đa 100)"),
    status_filter: Optional[str] = Query(default=None, alias="status", description="Lọc theo trạng thái sao lưu"),
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupJobPage:
    """Truy xuất lịch sử sao lưu/phục hồi CSDL phân trang, mới nhất lên đầu."""
    filters = []
    if status_filter is not None and status_filter.strip() != "":
        valid_statuses = {s.value for s in BackupStatus}
        upper_status = status_filter.strip().upper()
        if upper_status in valid_statuses:
            filters.append(BackupJobModel.status == upper_status)
        else:
            filters.append(BackupJobModel.status == status_filter.strip())

    total = db.scalar(select(func.count(BackupJobModel.id)).where(*filters)) or 0
    offset = (page - 1) * page_size
    stmt = (
        select(BackupJobModel)
        .where(*filters)
        .order_by(BackupJobModel.requested_at.desc(), BackupJobModel.id.desc())
        .offset(offset)
        .limit(page_size)
    )
    records = db.scalars(stmt).all()

    return BackupJobPage(
        items=[BackupJob.model_validate(r) for r in records],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get(
    "/backups/{id:int}",
    response_model=BackupJob,
    status_code=status.HTTP_200_OK,
    summary="Kiểm tra tiến độ tác vụ sao lưu hoặc phục hồi",
    description="Tra cứu chi tiết trạng thái một tác vụ sao lưu hoặc phục hồi CSDL (US-45). Phân quyền: ADMIN.",
    operation_id="getBackupJob",
)
def get_backup_job(
    id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupJob:
    job = db.get(BackupJobModel, id)
    if not job:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy tác vụ sao lưu/phục hồi với ID {id}.",
        )
    return BackupJob.model_validate(job)


@router.get(
    "/backup-policy",
    response_model=BackupPolicy,
    status_code=status.HTTP_200_OK,
    summary="Xem cấu hình lịch sao lưu tự động",
    description="Đọc cấu hình lịch sao lưu tự động hằng ngày (mặc định 02:00, giữ >= 30 ngày, US-45). Phân quyền: ADMIN.",
    operation_id="getBackupPolicy",
)
def get_backup_policy(
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupPolicy:
    policy = get_or_create_backup_policy(db)
    return BackupPolicy.model_validate(policy)


@router.patch(
    "/backup-policy",
    response_model=BackupPolicy,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật lịch sao lưu tự động",
    description="Cập nhật cấu hình cron, số ngày lưu giữ (>= 30) và vị trí lưu trữ độc lập (US-45, AC-45.1). Phân quyền: ADMIN.",
    operation_id="updateBackupPolicy",
)
def update_backup_policy(
    req: BackupPolicyUpdate,
    request: Request,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupPolicy:
    policy = get_or_create_backup_policy(db)
    old_val = {
        "cron_schedule": policy.cron_schedule,
        "retention_days": policy.retention_days,
        "storage_target": policy.storage_target,
        "enabled": policy.enabled,
    }

    if req.cron_schedule is not None:
        policy.cron_schedule = req.cron_schedule
    if req.retention_days is not None:
        policy.retention_days = req.retention_days
    if req.storage_target is not None:
        policy.storage_target = req.storage_target
    if req.enabled is not None:
        policy.enabled = req.enabled
    policy.updated_at = datetime.now(timezone.utc)

    audit = AuditLog(
        user_id=current_user.id,
        action="UPDATE_BACKUP_POLICY",
        entity_type="BACKUP_POLICY",
        entity_id="1",
        old_value=old_val,
        new_value={
            "cron_schedule": policy.cron_schedule,
            "retention_days": policy.retention_days,
            "storage_target": policy.storage_target,
            "enabled": policy.enabled,
        },
        reason="Cập nhật chính sách sao lưu tự động.",
        ip_address=sanitize_ip_address(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(audit)
    db.commit()
    db.refresh(policy)
    return BackupPolicy.model_validate(policy)


@router.post(
    "/backups/{id:int}/restore",
    response_model=BackupJob,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Khôi phục dữ liệu từ bản sao lưu (RTO <= 2 giờ)",
    description=(
        "Khởi tạo tác vụ phục hồi dữ liệu theo PA B sang CSDL đích độc lập (`bluemoon_restored_*`), "
        "tự động đồng bộ bộ đếm chứng từ (`sync_document_counters`) chống trùng số (AC-46.2) và ghi Audit Log (AC-45.2). "
        "Phân quyền: ADMIN."
    ),
    operation_id="restoreBackup",
)
def restore_backup(
    id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> BackupJob:
    source_job = db.get(BackupJobModel, id)
    if not source_job:
        raise AppAPIException(
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            message=f"Không tìm thấy bản sao lưu với ID {id}.",
        )

    if source_job.job_type != BackupJobType.BACKUP.value or source_job.status != BackupStatus.SUCCEEDED.value:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="BACKUP_NOT_SUCCEEDED",
            message="Chỉ được phép phục hồi từ bản sao lưu đã hoàn tất thành công (SUCCEEDED).",
        )

    active_restore = db.scalar(
        select(BackupJobModel).where(
            BackupJobModel.job_type == BackupJobType.RESTORE.value,
            BackupJobModel.status.in_([BackupStatus.QUEUED.value, BackupStatus.RUNNING.value]),
        )
    )
    if active_restore is not None:
        raise AppAPIException(
            status_code=status.HTTP_409_CONFLICT,
            code="RESTORE_IN_PROGRESS",
            message="Hệ thống đang thực hiện một tiến trình phục hồi khác, vui lòng chờ hoàn tất.",
        )

    prior_marks = collect_document_counter_high_water_marks(db)
    now = datetime.now(timezone.utc)
    target_db_name = f"bluemoon_restored_{now.strftime('%Y%m%d_%H%M%S')}"

    restore_job = BackupJobModel(
        job_type=BackupJobType.RESTORE.value,
        trigger_type=BackupTriggerType.MANUAL.value,
        source_backup_id=source_job.id,
        status=BackupStatus.QUEUED.value,
        requested_by=current_user.id,
        requested_at=now,
        storage_location=target_db_name,
    )
    db.add(restore_job)
    db.flush()

    audit = AuditLog(
        user_id=current_user.id,
        action="RESTORE_BACKUP",
        entity_type="BACKUP_JOB",
        entity_id=str(restore_job.id),
        new_value={
            "restore_job_id": restore_job.id,
            "source_backup_id": source_job.id,
            "target_database": target_db_name,
            "prior_document_counters": prior_marks,
        },
        reason=f"Khởi tạo phục hồi dữ liệu từ bản sao lưu #{source_job.id} sang CSDL '{target_db_name}'.",
        ip_address=sanitize_ip_address(request.client.host if request.client else None),
        user_agent=request.headers.get("user-agent"),
    )
    db.add(audit)
    db.commit()
    db.refresh(restore_job)

    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        background_tasks.add_task(execute_pg_restore_job, restore_job.id, prior_marks)

    return BackupJob.model_validate(restore_job)
