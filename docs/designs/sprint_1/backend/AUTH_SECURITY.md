# Thiết kế Backend cụm Xác thực Bảo mật

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUTH_SECURITY.md](../../../specs/sprint_1/AUTH_SECURITY.md) (`v1.5`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Xác thực Bảo mật nằm tại lớp lõi `backend/app/core/`, `backend/app/models/user.py`, `backend/app/schemas/{common.py, system.py}`, `backend/app/services/backup_service.py`, `backend/app/routers/system.py` và điểm lắp ghép ứng dụng `backend/app/main.py` (riêng tệp `compose.yaml` ở gốc dự án thuộc hạ tầng Cơ sở dữ liệu do `Database Specialist` quản trị cùng `database/01_schema.sql`; Backend kết nối tới PostgreSQL 16 qua `Settings.DATABASE_URL` và `.env`):

```text
backend/app/
├── main.py                       # FastAPI app, CORS, exception handlers, /health, router mounts
├── core/
│   ├── config.py                 # Settings nạp .env gốc -> backend/.env (override=False)
│   ├── database.py               # engine, SessionLocal, get_db(), get_db_context()
│   ├── security.py               # bcrypt, JWT HS256, token blacklist (_REVOKED_TOKENS), password strength
│   └── rbac_middleware.py        # sanitize_ip_address, AppAPIException, get_current_user, require_roles, check_household_access
├── models/
│   ├── base.py                   # Base (DeclarativeBase), TimestampMixin
│   └── user.py                   # Role, User, AuditLog, BackupJob
├── schemas/
│   ├── common.py                 # ErrorDetail, Error, PageMeta
│   └── system.py                 # BackupStatus, BackupJob, BackupJobPage
├── services/
│   └── backup_service.py         # create_backup_job, execute_pg_backup_job, run_scheduled_backup, cleanup_old_backups
└── routers/
    └── system.py                 # POST /api/v1/system/backups (202), GET /api/v1/system/backups (200)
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
    }
    class SecurityModule {
        +revoke_token(token, exp)
        +is_token_revoked(token) bool
        +get_password_hash(password) str
        +verify_password(plain, hashed) bool
        +create_access_token(data, expires_delta) str
        +decode_access_token(token) Dict
        +validate_password_strength(password) Tuple
        +generate_secure_temporary_password(length) str
    }
    class RBACMiddleware {
        +sanitize_ip_address(host) str
        +get_current_user(request, credentials, db) User
        +require_roles(allowed_roles) Callable
        +check_household_access(household_id, current_user, db, request) void
    }
    class AuditLog {
        +int id
        +int user_id
        +str action
        +str entity_type
        +str entity_id
        +Dict old_value
        +Dict new_value
        +str reason
        +str ip_address
        +str user_agent
        +datetime created_at
    }
    class BackupJob {
        +int id
        +str status
        +int requested_by
        +datetime requested_at
        +datetime finished_at
        +int size_bytes
        +str file_path
        +str error_message
        +datetime created_at
    }
    class BackupService {
        +get_backup_schedule_info() Dict
        +create_backup_job(db, requested_by) BackupJob
        +cleanup_old_backups(db, retention_days) int
        +run_scheduled_backup(db) BackupJob
        +execute_pg_backup_job(job_id) void
    }
    RBACMiddleware --> SecurityModule
    RBACMiddleware --> AuditLog
    BackupService --> BackupJob
```

#### Settings

##### Thuộc tính
- `APP_NAME`, `APP_ENV`, `APP_HOST`, `APP_PORT`, `DEBUG`, `API_V1_STR` (`/api/v1`), `CORS_ORIGINS`.
- `DATABASE_URL`, `DB_POOL_SIZE` (`10`), `DB_MAX_OVERFLOW` (`20`), `DB_POOL_TIMEOUT` (`30`).
- `JWT_SECRET`, `JWT_ALGORITHM` (`HS256`), `ACCESS_TOKEN_EXPIRE_MINUTES` (`480`), `BCRYPT_ROUNDS` (`12`), `MIN_PASSWORD_LENGTH` (`8`), `MAX_FAILED_LOGIN_ATTEMPTS` (`5`), `ACCOUNT_LOCKOUT_MINUTES` (`15`), `BACKUP_DIR`, `PG_DUMP_PATH`.

##### Phương thức
- Tự động thực thi `load_dotenv(BASE_DIR.parent / ".env", override=False)` rồi `load_dotenv(BASE_DIR / ".env", override=False)` khi nạp module `core/config.py`.

#### SecurityModule

##### Thuộc tính
- Cấu trúc bộ nhớ khóa luồng `_REVOKED_TOKENS` bảo vệ bởi `_REVOKED_LOCK` lưu các JWT đã đăng xuất cùng mốc hết hạn `exp`.

##### Phương thức
- `_prune_revoked_tokens_locked(now_ts)`: dọn các token đã hết hạn khỏi bộ nhớ thu hồi.
- `revoke_token(token, exp)`, `is_token_revoked(token)`: thu hồi và kiểm tra token khi xác thực.
- `get_password_hash(password)`, `verify_password(plain_password, hashed_password)`: băm và kiểm tra mật khẩu bằng `bcrypt`.
- `create_access_token(data, expires_delta)`, `decode_access_token(token)`: ký và giải mã token JWT `HS256`.
- `validate_password_strength(password)`, `generate_secure_temporary_password(length)`: kiểm tra độ mạnh mật khẩu (`>= 8` ký tự, chữ hoa, chữ thường, chữ số) và sinh mật khẩu tạm an toàn.

#### RBACMiddleware

##### Thuộc tính
- `AppAPIException(status_code, code, message, details, headers)`: ngoại lệ REST chuẩn hóa kế thừa `HTTPException`.

##### Phương thức
- `sanitize_ip_address(host)`: chuẩn hóa địa chỉ IPv4/IPv6 trước khi ghi cột `audit_logs.ip_address` (`INET`), trả `None` nếu giá trị như `'testclient'` không hợp lệ.
- `get_current_user(request, credentials, db)`: tách Bearer token, kiểm tra blacklist `_REVOKED_TOKENS`, giải mã JWT và truy vấn `User` kèm `Role` từ CSDL, kiểm tra tồn tại và `is_active` (`locked_until` được kiểm tra tại `POST /auth/login`).
- `require_roles(*allowed_roles)`: kiểm tra cờ `must_change_password` (`403 PASSWORD_CHANGE_REQUIRED`) và quyền vai trò (`403 FORBIDDEN`), tự ghi `AuditLog (ACCESS_DENIED)` khi vi phạm (không có tham số miễn trừ; các endpoint `/auth/logout`, `/auth/me`, `/auth/change-password` dùng trực tiếp `get_current_user`).
- `check_household_access(household_id, current_user, db, request)`: chặn `RESIDENT` truy cập khác `household_id` với `404 NOT_FOUND` (chống IDOR) và ghi `AuditLog (ACCESS_DENIED)`.

#### BackupService

##### Thuộc tính
- Đường dẫn thư mục sao lưu `settings.BACKUP_DIR` và tệp thực thi `settings.PG_DUMP_PATH`.

##### Phương thức
- `get_backup_schedule_info()`: trả thông tin lịch chạy sao lưu tự động định kỳ.
- `create_backup_job(db, requested_by)`: tạo bản ghi `BackupJob` trạng thái ban đầu `QUEUED`.
- `execute_pg_backup_job(job_id)`: tự mở phiên độc lập qua `SessionLocal()` (`try/commit/rollback/finally: db.close()`), chuyển `RUNNING`, chạy `pg_dump` sinh `.dump` vào `BACKUP_DIR`, cập nhật `SUCCEEDED` (`finished_at`, `size_bytes`, `file_path`) hoặc `FAILED` (`error_message`). Việc kiểm tra `bind.dialect.name == "postgresql"` trước khi đẩy tác vụ nền nằm tại `SystemRouter.create_backup`.
- `run_scheduled_backup(db)`, `cleanup_old_backups(db, retention_days)`: dọn bản sao lưu cũ; lưu ý `run_scheduled_backup` hiện vẫn tạo đường dẫn mô phỏng `.sql.gz` và chưa gọi `pg_dump`.

#### SystemRouter

##### Thuộc tính
- FastAPI `APIRouter` gắn tại `/api/v1/system` (và alias `/system` ẩn schema).

##### Phương thức
- `create_backup`: `POST /api/v1/system/backups` (`ADMIN`, `202 Accepted`), tạo job `QUEUED`, ghi `AuditLog (CREATE_BACKUP)`, đăng ký `background_tasks.add_task(execute_pg_backup_job, job.id)`.
- `list_backups`: `GET /api/v1/system/backups` (`ADMIN`, `200 OK`), hỗ trợ `page`, `page_size` và lọc theo `status_filter` (`alias="status"`) trả `BackupJobPage`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin Client
    participant R as SystemRouter
    participant M as RBACMiddleware
    participant B as BackupService
    participant DB as PostgreSQL

    C->>R: POST /api/v1/system/backups (Bearer JWT)
    R->>M: require_roles("ADMIN")
    M->>DB: Truy van User + Role
    DB-->>M: User (ADMIN, must_change_password=false)
    R->>B: create_backup_job(db, current_user.id)
    B->>DB: INSERT backup_jobs (status=QUEUED)
    R->>DB: INSERT audit_logs (action=CREATE_BACKUP, ip=sanitize_ip)
    R->>DB: COMMIT
    opt bind.dialect.name == postgresql
        R-->>B: BackgroundTasks.add_task(execute_pg_backup_job, job.id)
    end
    R-->>C: 202 Accepted (BackupJob)
    B->>DB: SessionLocal() UPDATE status=RUNNING
    B->>B: Subprocess pg_dump -> .dump file
    B->>DB: UPDATE status=SUCCEEDED, finished_at, size_bytes, file_path (close SessionLocal)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    roles ||--o{ users : "co"
    users ||--o{ audit_logs : "thuc hien"
    users ||--o{ backup_jobs : "yeu cau"
    roles {
        smallint id PK
        varchar code UK
        varchar name
        text description
    }
    users {
        bigint id PK
        varchar username UK
        varchar password_hash
        smallint role_id FK
        bigint household_id
        boolean is_active
        boolean must_change_password
        datetime last_login_at
        datetime password_changed_at
    }
    audit_logs {
        bigint id PK
        bigint user_id FK
        varchar action
        varchar entity_type
        varchar entity_id
        jsonb old_value
        jsonb new_value
        text reason
        inet ip_address
        text user_agent
        timestamptz created_at
    }
    backup_jobs {
        bigint id PK
        varchar status
        bigint requested_by FK
        timestamptz requested_at
        timestamptz finished_at
        bigint size_bytes
        text file_path
        text error_message
        timestamptz created_at
    }
```

#### Danh sách bảng
- **`roles`**: 4 vai trò chuẩn (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `code` duy nhất.
- **`users`**: lưu định danh người dùng, mật khẩu băm `bcrypt`, khóa ngoại `role_id`, `household_id` (`ux_users_household`), trạng thái kích hoạt và khóa tạm thời.
- **`audit_logs`**: nhật ký bất biến lưu vết truy cập và thay đổi; khóa ngoại `user_id` $\rightarrow$ `users.id`; bảo vệ ở tầng PostgreSQL bằng `trg_audit_logs_immutable` (`forbid_modification`, `forbid_delete`) và `trg_audit_logs_no_truncate`.
- **`backup_jobs`**: quản lý hàng đợi và kết quả các phiên sao lưu (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), khóa ngoại `requested_by` $\rightarrow$ `users.id`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế chi tiết lớp lõi bảo mật, giao dịch CSDL ACID và dịch vụ sao lưu (`US-44`, `US-45`, `US-46`).

#### Nội dung mới
- Thiết kế các module lõi `core/config.py`, `core/database.py`, `core/security.py`, `core/rbac_middleware.py` và điểm lắp ghép ứng dụng `main.py` với xử lý ngoại lệ tập trung, khung phản hồi `Error`/`PageMeta` và cô lập phiên ACID qua `get_db`/`get_db_context`.
- Thiết kế các mô hình `Role`, `User`, `AuditLog`, `BackupJob` (`models/user.py`), schema `schemas/{common.py, system.py}`, dịch vụ `services/backup_service.py` và router `routers/system.py` (`POST/GET /api/v1/system/backups`).

### v1.1

#### Nội dung cũ
- `Settings` chưa tự động nạp `.env` gốc dự án và sử dụng mặc định hostname `localhost`.
- `AuditLog.ip_address` khai báo `String(50)` trên ORM thay vì kiểu `INET` của PostgreSQL.
- `SystemRouter.create_backup` chưa gọi chạy nền `execute_pg_backup_job`.

#### Nội dung mới
- Tích hợp cấu hình kết nối với hạ tầng Docker PostgreSQL 16 (`compose.yaml` do Database Specialist quản trị với chuỗi kết nối `bluemoon_app`); xử lý `BUG_BE_US_44_ENV_AUTOLOAD_01` bằng cơ chế tự nạp `.env` gốc trước `backend/.env` (`override=False`) trong `core/config.py` và chuẩn hóa host `127.0.0.1`.
- Xử lý `BUG_BE_US_44_INET_TYPE_02`: chuyển kiểu `AuditLog.ip_address` sang `INET().with_variant(String(50), "sqlite")` đồng nhất với `database/01_schema.sql`.
- Xử lý `BUG_BE_US_45_PG_DUMP_03`: nối `BackgroundTasks` trong `SystemRouter.create_backup` gọi `execute_pg_backup_job` chạy `pg_dump` ở chế độ nền.

### v1.2

#### Nội dung cũ
- Chưa có danh sách thu hồi token JWT khi đăng xuất và chưa lọc chuỗi IP không hợp lệ trước khi chèn vào cột kiểu `INET`.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_TOKEN_REVOKE_01`: bổ sung `_REVOKED_TOKENS`, `_REVOKED_LOCK`, `revoke_token` và `is_token_revoked` vào `core/security.py` để vô hiệu hóa JWT đã đăng xuất.
- Xử lý `BUG_BE_US_44_TESTCLIENT_INET_02`: bổ sung hàm `sanitize_ip_address` vào `core/rbac_middleware.py` để trích lọc địa chỉ IPv4/IPv6 hợp lệ trước khi ghi vào cột `audit_logs.ip_address`.

### v1.3

#### Nội dung cũ
- Tài liệu thiết kế chưa phản ánh tham số lọc `status` tại `GET /api/v1/system/backups`, ranh giới sở hữu `compose.yaml` thuộc Database Specialist, cột `password_changed_at` và vòng đời `SessionLocal()` trong `execute_pg_backup_job`.

#### Nội dung mới
- Rà soát thiết kế chuẩn xác trước nghiệm thu Sprint 1: đồng bộ toàn bộ lớp, phương thức (`status_filter` tại `GET /api/v1/system/backups`, tham số `request` trên `get_current_user`), ranh giới sở hữu `compose.yaml`, cột `password_changed_at`, vòng đời `SessionLocal()` trong `execute_pg_backup_job`, các schema `Error`/`PageMeta`/`BackupJobPage` và thiết kế CSDL khớp với đặc tả `AUTH_SECURITY.md` (`v1.5`), `docs/openapi.yaml`, lược đồ CSDL và kết quả kiểm thử liên thông.
