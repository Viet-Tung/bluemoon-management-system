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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-44` / `AC-44.1` | `SecurityModule` (`get_password_hash`, `verify_password`, `validate_password_strength`), `Settings` (`BCRYPT_ROUNDS`, `MIN_PASSWORD_LENGTH`) | Băm `bcrypt` cost `>= 12`, kiểm tra độ mạnh mật khẩu `>= 8` ký tự gồm chữ và số, không ghi mật khẩu rõ vào `AuditLog` |
| `US-44` / `AC-44.2` | `RBACMiddleware` (`require_roles`, `check_household_access`), `AuditLog` | Chặn sai vai trò/chéo hộ trả `403 FORBIDDEN` và ghi `AuditLog (ACCESS_DENIED)` trên phiên DB độc lập |
| `US-44` / `AC-44.3` | `RBACMiddleware.get_current_user`, `RBACMiddleware.require_roles`, `check_household_access` | Vận hành qua HTTPS/TLS, chặn `must_change_password` (`403 PASSWORD_CHANGE_REQUIRED`) ngoài `/auth`, kiểm soát truy cập PII theo vai trò (`NFR-011`) |
| `US-45` / `AC-45.1` | `BackupPolicy`, `BackupService` (`get_backup_policy`, `update_backup_policy`, `run_scheduled_backup`), `SystemRouter` | `GET/PATCH /api/v1/system/backup-policy` (chỉ `ADMIN`), lịch cron `02:00`, `retention_days >= 30`, lưu trữ độc lập |
| `US-45` / `AC-45.2` | `SystemRouter.restore_backup`, `BackupService` (`create_restore_job`, `execute_pg_restore_job`, `sync_document_counters`), `DocumentCounter` | `POST /api/v1/system/backups/{id}/restore` chặn `409 BACKUP_NOT_SUCCEEDED` / `RESTORE_IN_PROGRESS`, phục hồi sang DB mới `bluemoon_restored` và đồng bộ bộ đếm theo mốc `prior` |
| `US-45` / `AC-45.3` | `SystemRouter` (`create_backup`, `list_backups`, `get_backup_job`), `BackupService` (`create_backup_job`, `execute_pg_backup_job`), `BackupJob` | `POST /api/v1/system/backups` trả `202 Accepted` chạy nền `pg_dump`; `GET /backups` và `GET /backups/{id}` theo dõi trạng thái |
| `US-46` / `AC-46.1` | `Settings`, `core/database.py` (`get_db`), `main.py` | Connection pool cấu hình đáp ứng tối thiểu `20` người dùng đồng thời (`NFR-010`) và các ngưỡng thời gian `NFR-005` |
| `US-46` / `AC-46.2` | `core/database.py` (`get_db`), `schemas/common.py` (`Error`, `PageMeta`), `DocumentCounter`, `AppAPIException` | Giao dịch ACID theo từng request, rollback khi lỗi, hỗ trợ `Idempotency-Key`, cấp số chứng từ qua khóa dòng `document_counters` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC mặc định | Lớp lõi bảo mật thiết kế theo 4 vai trò (`ADMIN` kiêm `BQT`) | Khởi tạo theo mô hình 4 vai trò và 2 endpoint `/system/backups` | `CR-DB-01` |
| Cấu hình & IP | Chưa chuẩn hóa `.env` và kiểm tra IP | Chuẩn hóa nạp `.env`, kiểu `INET` và `sanitize_ip_address` | `US-44` |
| Thu hồi JWT | Chưa có blacklist thu hồi phiên | Thêm `revoke_token` / `is_token_revoked` trong `SecurityModule` | `US-44` |
| Tác vụ sao lưu | Chưa chạy nền `pg_dump` | Chuyển `pg_dump` sang tác vụ nền bất đồng bộ | `US-45` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC 5 vai trò | Thiết kế theo 4 vai trò (`ADMIN` kiêm `BQT`) | Đồng bộ 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) | `CR-DB-01`, `CR-BE-01` |
| Mã lỗi chuẩn hóa | Chưa thống nhất đủ mã `403`/`500` | Chuẩn hóa `ADMIN_LOCKED`, `FORBIDDEN`, `INTERNAL_ERROR` | `CR-BE-01` |
| Chính sách mật khẩu | Chưa nêu ràng buộc chữ và số | Quy định mật khẩu tối thiểu `8` ký tự gồm chữ và số | `CR-BE-01`, `AC-44.1` |
| `Idempotency-Key` | Chưa mô tả lưu khóa chống trùng | Mô tả cột `idempotency_key UNIQUE` và khóa dòng `document_counters` | `CR-BE-01`, `AC-46.2` |
| `AuditLog (ACCESS_DENIED)` | Chung phiên `get_db()`, có nguy cơ mất khi rollback | Ghi `ACCESS_DENIED` trên phiên/transaction DB độc lập | `CR-BE-01`, `AC-44.2` |
| Connection pool | Chưa nêu định mức tải đồng thời | Cấu hình pool đáp ứng tối thiểu `20` người dùng đồng thời | `NFR-010`, `AC-46.1` |
| `main.py` | Còn route `/test/*` và mount trùng ngoài `/api/v1` | Đã gỡ; chỉ mount router dưới tiền tố `/api/v1` | `CR-BE-01` |
| `BackupPolicy` | Chưa có bảng và endpoint cấu hình lịch | Bổ sung `backup_policies`, `get_backup_policy`, `update_backup_policy`, cron động | `CR-DB-01`, `CR-BE-01` |
| `BackupJob` | Thiếu các trường mở rộng của vòng đời tác vụ | Bổ sung `job_type`, `trigger_type`, `source_backup_id`, `storage_location`, `expires_at`, `created_at` | `CR-DB-01`, `CR-BE-01` |
| Sao lưu nguyên tử | Chưa nêu cơ chế file tạm và checksum | Ghi `.partial` → `pg_restore --list` → `.sha256` → đổi tên `.dump` (cron `02:00`) | `CR-BE-01`, `AC-45.1` |
| `restore_backup` | Chưa có quy trình phục hồi an toàn | Phục hồi sang DB mới `bluemoon_restored`, lưu mốc `prior` + `sync_document_counters` | `CR-BE-01`, `AC-45.2` |
| `API_CONTRACT.md` | Tham chiếu `docs/API_CONTRACT.md` | Đã gỡ; dùng `docs/openapi.yaml` làm nguồn chuẩn | `CR-BE-01` |
