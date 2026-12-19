# Thiết kế Backend cụm Xác thực Bảo mật

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUTH_SECURITY.md](../../../specs/sprint_1/AUTH_SECURITY.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Xác thực Bảo mật tổ chức thành các module lõi dùng chung (`core/`), mô hình dữ liệu (`models/user.py`), lược đồ API (`schemas/{common.py, system.py}`), dịch vụ sao lưu/phục hồi (`services/backup_service.py`) và router hệ thống (`routers/system.py`):

```text
backend/app/
├── main.py                       # FastAPI app, CORS, global exception handlers, /api/v1/health, router mounts (chỉ tiền tố /api/v1)
├── core/
│   ├── config.py                 # Settings (.env, JWT, bcrypt, backup dir, pg_dump/pg_restore, scheduler)
│   ├── database.py               # Engine, SessionLocal, get_db() ACID session lifecycle
│   ├── security.py               # Bcrypt, JWT HS256, revocation store, password policy, temp password generator
│   └── rbac_middleware.py        # Chuẩn hóa IP INET, AppAPIException, get_current_user, require_roles, check_household_access
├── models/
│   └── user.py                   # Role (5 vai trò), User, AuditLog, BackupPolicy, BackupJob (+ DocumentCounter)
├── schemas/
│   ├── common.py                 # ErrorDetail, Error, PageMeta
│   └── system.py                 # JobType, TriggerType, BackupStatus, BackupJob, BackupJobPage, BackupPolicy, BackupPolicyUpdate
├── services/
│   └── backup_service.py         # Lập lịch cron 02:00, backup/restore bất đồng bộ, dọn bản sao cũ, đồng bộ document_counters
└── routers/
    └── system.py                 # /api/v1/system/backups*, /api/v1/system/backup-policy
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class Settings {
        +str API_V1_STR
        +List CORS_ORIGINS
        +str DATABASE_URL
        +str JWT_SECRET
        +str JWT_ALGORITHM
        +int ACCESS_TOKEN_EXPIRE_MINUTES
        +int BCRYPT_ROUNDS
        +int MIN_PASSWORD_LENGTH
        +int MAX_FAILED_LOGIN_ATTEMPTS
        +int ACCOUNT_LOCKOUT_MINUTES
        +str BACKUP_DIR
        +str PG_DUMP_PATH
        +str PG_RESTORE_PATH
    }
    class SecurityModule {
        +revoke_token(token, exp) void
        +is_token_revoked(token) bool
        +get_password_hash(password) str
        +verify_password(plain, hashed) bool
        +create_access_token(data, expires_delta) str
        +decode_access_token(token) Dict
        +validate_password_strength(password) Tuple
        +generate_secure_temporary_password(length) str
    }
    class RBACMiddleware {
        +get_current_user(request, credentials, db) User
        +require_roles(allowed_roles) Callable
        +check_household_access(household_id, current_user, db, request) void
    }
    class BackupPolicy {
        +str cron_schedule
        +int retention_days
        +str storage_target
        +bool enabled
        +datetime updated_at
    }
    class BackupJob {
        +int id
        +str job_type
        +str trigger_type
        +int source_backup_id
        +str status
        +int requested_by
        +datetime requested_at
        +datetime finished_at
        +int size_bytes
        +str storage_location
        +datetime expires_at
        +str error_message
    }
    class BackupService {
        +get_backup_policy(db) BackupPolicy
        +update_backup_policy(db, payload, actor_id, request) BackupPolicy
        +create_backup_job(db, requested_by, trigger_type) BackupJob
        +create_restore_job(db, source_backup_id, requested_by) BackupJob
        +execute_pg_backup_job(job_id) void
        +execute_pg_restore_job(job_id, prior) void
        +sync_document_counters(db, prior) void
        +cleanup_expired_backups(db) int
    }
    class SystemRouter {
        +create_backup(request, background_tasks, current_user, db) BackupJob
        +list_backups(page, page_size, status, current_user, db) BackupJobPage
        +get_backup_job(id, current_user, db) BackupJob
        +get_backup_policy(current_user, db) BackupPolicy
        +update_backup_policy(req, request, current_user, db) BackupPolicy
        +restore_backup(id, request, background_tasks, current_user, db) BackupJob
    }
    RBACMiddleware --> SecurityModule
    SystemRouter --> BackupService
    BackupService --> BackupPolicy
    BackupService --> BackupJob
```

#### Settings / Core Infrastructure
##### Thuộc tính
- Nhóm biến cấu hình môi trường (`DATABASE_URL`, `JWT_SECRET`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `BCRYPT_ROUNDS`, `MIN_PASSWORD_LENGTH`, `MAX_FAILED_LOGIN_ATTEMPTS`, `ACCOUNT_LOCKOUT_MINUTES`, `BACKUP_DIR`, `PG_DUMP_PATH`, `PG_RESTORE_PATH`).
##### Phương thức
- Nạp biến môi trường từ `.env`, cấu hình connection pool CSDL đáp ứng tải đồng thời tối thiểu `20` người dùng (`NFR-010`) và các ngưỡng thời gian `NFR-005` (`<= 1s / 2s / 3s / 10s`), đồng thời cung cấp dependency `get_db()` bảo đảm mỗi HTTP request mở một session độc lập, tự rollback khi có ngoại lệ và đóng sau xử lý.
- Điểm lắp ghép `main.py` gắn router thống nhất dưới tiền tố chuẩn `/api/v1` theo hợp đồng [openapi.yaml](../../../openapi.yaml).
- Hỗ trợ cơ chế `Idempotency-Key` (lưu cột `idempotency_key text UNIQUE` trực tiếp trên các bảng giao dịch như `payments`, `utility_payments`) và cấp số chứng từ nguyên tử `next_document_no` bằng row-level lock trên `document_counters` (`AC-46.2`, `NFR-008`).

#### SecurityModule & RBACMiddleware
##### Thuộc tính
- Kho lưu trữ JWT thu hồi theo thời hạn token (`revoke_token` / `is_token_revoked`) và bộ xử lý lỗi chuẩn hóa `AppAPIException` (`Error` dùng mã `UPPER_SNAKE_CASE`, `500 INTERNAL_ERROR`).
##### Phương thức
- Bảo mật mật khẩu & đường truyền (`AC-44.1`, `AC-44.3`): băm `bcrypt` cost $\ge 12$, chính sách mật khẩu tối thiểu `8` ký tự gồm chữ và số (`^(?=.*[A-Za-z])(?=.*\d).{8,}$`), tuyệt đối không lưu hoặc ghi mật khẩu rõ vào `audit_logs`/log ứng dụng, vận hành sau kênh HTTPS/TLS.
- `get_current_user`: giải mã JWT, kiểm tra blacklist thu hồi, truy vấn trực tiếp bảng `users` + `roles` (đảm bảo đổi vai trò có hiệu lực ngay lập tức), trả `403 ADMIN_LOCKED` hoặc thu hồi phiên nếu tài khoản đã bị khóa.
- `require_roles(*allowed_roles)`: kiểm tra `must_change_password` (`403 PASSWORD_CHANGE_REQUIRED`), kiểm tra vai trò thuộc 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), ghi `AuditLog (ACCESS_DENIED)` trên một phiên/transaction độc lập (tránh bị rollback của `get_db()` làm mất log bảo mật) kèm chuẩn hóa địa chỉ IPv4/IPv6 vào cột `INET`.
- `check_household_access`: cho phép vai trò quản trị phù hợp quy định truy cập dữ liệu hộ (tuân thủ phân tách PII theo `NFR-011`) và giới hạn `RESIDENT` chỉ đọc dữ liệu gắn với `current_user.household_id`; mọi vi phạm trả `403 FORBIDDEN` kèm ghi `AuditLog (ACCESS_DENIED)`.

#### BackupService & SystemRouter
##### Thuộc tính
- Router `/api/v1/system` giới hạn `require_roles("ADMIN")`.
##### Phương thức
- `get_backup_policy` / `update_backup_policy`: đọc và cập nhật `backup_policies` (`retention_days >= 30`, kiểm tra `storage_target` không rỗng tại vị trí độc lập, `cron_schedule` hợp lệ), đồng bộ lập lịch cron động khi policy đổi, ghi `AuditLog (UPDATE_BACKUP_POLICY)`.
- `create_backup`: khởi tạo `BackupJob(job_type="BACKUP", trigger_type="MANUAL", status="QUEUED")`, ghi `AuditLog`, chạy nền `pg_dump -Fc` ra tệp `.partial`, xác minh `pg_restore --list`, tính `.sha256` rồi mới đổi tên thành `.dump` trong Docker volume độc lập (`storage_target`), đặt `expires_at` theo `retention_days`.
- `run_scheduled_backup`: tác vụ định kỳ chạy theo `cron_schedule` (`0 2 * * *` mặc định lúc `02:00`), kích hoạt chu trình sao lưu nguyên tử trên và dọn bản sao lưu hết hạn (`retention_days >= 30`).
- `restore_backup`: kiểm tra `source_backup.status == "SUCCEEDED"` (`409 BACKUP_NOT_SUCCEEDED`), kiểm tra không có tác vụ restore đang `QUEUED`/`RUNNING` (`409 RESTORE_IN_PROGRESS`); thực hiện theo mô hình bán tự động an toàn (không `--clean` đè DB sống đang mở pool): xác minh `.sha256` & `pg_restore --list`, trích xuất mốc `prior` (`RECEIPT`, `UTILITY_RECEIPT`, `DONATION`), tạo DB mới (`bluemoon_restored` hoặc theo timestamp), chạy `pg_restore` vào DB mới rồi chạy `sync_document_counters(prior)` và ghi `AuditLog (RESTORE_BACKUP)` trực tiếp trên DB mới; cập nhật `BackupJob(RESTORE)` trên DB hiện tại thành `SUCCEEDED` kèm tên/URI DB đích trong `storage_location` để quản trị viên cắt chuyển `DATABASE_URL` & khởi động lại dịch vụ trong giới hạn `RTO <= 2 giờ`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as ADMIN Client
    participant R as SystemRouter
    participant M as RBACMiddleware
    participant B as BackupService
    participant DB as PostgreSQL

    C->>R: POST /api/v1/system/backups/{id}/restore
    R->>M: require_roles("ADMIN")
    M->>DB: Xac thuc User (ADMIN)
    R->>DB: Kiem tra BackupJob nguon (status == SUCCEEDED) va trang thai RESTORE
    alt Ban sao chua SUCCEEDED hoac dang restore
        R-->>C: 409 BACKUP_NOT_SUCCEEDED / RESTORE_IN_PROGRESS
    else Hop le
        R->>B: create_restore_job(db, source_id, admin_id)
        R-->>C: 202 Accepted BackupJob (RESTORE, QUEUED)
        B->>DB: Xac minh SHA-256 & trich xuat moc prior
        B->>DB: createdb bluemoon_restored + pg_restore (khong de DB song)
        B->>DB: Tren DB moi: sync_document_counters(prior) + INSERT audit_logs(RESTORE_BACKUP)
        B->>DB: Tren DB hien tai: UPDATE BackupJob(SUCCEEDED, storage_location=bluemoon_restored)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    roles ||--o{ users : "phan quyen"
    users ||--o{ audit_logs : "ghi vet"
    users ||--o{ backup_jobs : "yeu cau"
    backup_jobs ||--o{ backup_jobs : "source_backup_id"
    roles {
        smallint id PK
        text code UK
        text name
        text description
    }
    backup_policies {
        smallint id PK
        text cron_schedule
        integer retention_days
        text storage_target
        boolean enabled
        timestamptz updated_at
    }
    backup_jobs {
        bigint id PK
        text job_type
        text trigger_type
        bigint source_backup_id FK
        text status
        bigint requested_by FK
        timestamptz requested_at
        timestamptz finished_at
        bigint size_bytes
        text storage_location
        timestamptz expires_at
        text error_message
        timestamptz created_at
    }
    audit_logs {
        bigint id PK
        bigint user_id FK
        text action
        text entity_type
        text entity_id
        jsonb old_value
        jsonb new_value
        text reason
        inet ip_address
        text user_agent
        timestamptz created_at
    }
    document_counters {
        text counter_code PK
        bigint last_no
    }
```

#### Danh sách bảng
- **`roles`**: 5 vai trò độc lập (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).
- **`users`**: thông tin định danh, mật khẩu `bcrypt`, khóa ngoại `role_id`, `household_id`, trạng thái khóa.
- **`audit_logs`**: nhật ký WORM bất biến (trigger chặn `UPDATE`/`DELETE`/`TRUNCATE`), cột IP chuẩn `INET`.
- **`backup_policies`**: cấu hình lịch sao lưu tự động `02:00`, thời gian lưu $\ge 30$ ngày, đích lưu trữ.
- **`backup_jobs`**: nhật ký các tác vụ `BACKUP` và `RESTORE` (`MANUAL`/`SCHEDULED`, tham chiếu `source_backup_id`, `storage_location`, `expires_at`).
- **`document_counters`**: quản lý bộ đếm `RECEIPT`, `UTILITY_RECEIPT`, `DONATION` và đồng bộ lại sau khi khôi phục.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Thiết kế ban đầu cho lớp lõi bảo mật, mô hình 4 vai trò (`ADMIN` kiêm `BQT`), và 2 endpoint `/system/backups` thủ công. | Cập nhật cấu trúc `.env`, kiểu IP `INET`, blacklist thu hồi JWT, `sanitize_ip_address` và tiến trình nền `pg_dump`. | Khởi tạo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Thiết kế theo mô hình 4 vai trò, `main.py` còn route thử nghiệm `/test/*` và mount trùng không `/api/v1`, thiếu `BackupPolicy`, chi tiết `BackupJob` mở rộng và quy trình `restore` bảo vệ `document_counters`. | Cập nhật theo chuẩn 4 SSOT (`CR-DB-01`, `CR-BE-01`): đồng bộ **5 vai trò RBAC**, chuẩn hóa `ADMIN_LOCKED`/`FORBIDDEN`/`INTERNAL_ERROR`, quy định mật khẩu chữ+số, `Idempotency-Key`, cơ chế `AuditLog (ACCESS_DENIED)` độc lập session, connection pool `>= 20` users, dọn thiết kế `main.py` sạch `/api/v1`, bổ sung thiết kế `backup_policies` (cập nhật scheduler động), `BackupJob` (`job_type`, `trigger_type`, `source_backup_id`, `storage_location`, `expires_at`, `created_at`), sao lưu nguyên tử (`.partial` + `.sha256`, cron `02:00`) và thao tác `restore` sang DB mới (`bluemoon_restored`) kèm lưu mốc `prior` + `sync_document_counters`, gỡ tham chiếu `docs/API_CONTRACT.md`. | `CR-DB-01`, `CR-BE-01` |
