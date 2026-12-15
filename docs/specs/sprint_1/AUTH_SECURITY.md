# Đặc tả cụm Xác thực Bảo mật

## Phiên bản hiện tại
v1.5

## Nội dung

### Người viết
Backend Developer, Database Specialist

### Phạm vi tính năng
Cụm tính năng Xác thực Bảo mật (`US-44`, `US-45`, `US-46`) là lớp hạ tầng nền tảng của Sprint 1 (`13/10/2026 - 30/10/2026` theo kế hoạch `Plan.pdf`; triển khai thực tế trên Git từ `03/11/2026` đến `27/11/2026` kèm cập nhật đến `13/12/2026` và hệ thống hóa tài liệu hồi cứu khớp mã nguồn hiện tại), bảo đảm an toàn truy cập toàn hệ thống, cơ chế sao lưu dữ liệu phục hồi thảm họa, và chuẩn hóa hợp đồng RESTful API cùng tính toàn vẹn giao dịch ACID trên toàn bộ mã nguồn Backend và Frontend.

- `US-44`: Kiến trúc bảo mật nền tảng, băm mật khẩu `bcrypt`, xác thực JWT, middleware RBAC `require_roles`, chống truy cập chéo hộ gia đình (IDOR), nhật ký kiểm toán bất biến `audit_logs`, cấu hình biến môi trường qua `.env` và bảo vệ tuyến đường Frontend (`ProtectedRoute`, `RoleRoute`).
- `US-45`: Sao lưu cơ sở dữ liệu PostgreSQL định kỳ và kích hoạt thủ công (`POST /api/v1/system/backups`, `GET /api/v1/system/backups`), chạy tiến trình `pg_dump` bất đồng bộ qua `BackgroundTasks` và hiển thị lịch sử sao lưu phân trang trên màn hình `/admin/backups`.
- `US-46`: Chuẩn hóa cấu trúc phản hồi REST `/api/v1`, bao lỗi thống nhất `Error` (`code`, `message`, `details`), phân trang chuẩn `PageMeta`, vòng đời phiên làm việc CSDL ACID (`get_db`, `get_db_context`) và xử lý ngoại lệ tập trung trên `FastAPI` cùng `ApiClient`.

### Kiến trúc áp dụng
- **Modular Layered Monolith**: Tách biệt tầng Router (`routers/system.py`, `main.py`), Middleware/Security (`core/security.py`, `core/rbac_middleware.py`), Service (`services/backup_service.py`), Schema (`schemas/common.py`, `schemas/system.py`) và ORM Model (`models/user.py`, `models/base.py`).
- **RBAC + IDOR Defense-in-Depth**: Middleware `get_current_user` xác thực JWT và kiểm tra danh sách token bị thu hồi; `require_roles` đối chiếu lại vai trò và cờ `must_change_password` trực tiếp trên CSDL; `check_household_access` chặn hành vi đọc chéo hộ của vai trò `RESIDENT` bằng mã lỗi `404 NOT_FOUND` để không làm lộ sự tồn tại của tài nguyên.
- **WORM Audit Trail**: Mọi thao tác bị từ chối quyền hoặc tác vụ nhạy cảm được ghi nhận vào bảng `audit_logs`, được bảo vệ ở tầng PostgreSQL bằng trigger `forbid_modification`, `forbid_delete` và chặn `TRUNCATE`.
- **Single ACID Session Lifecycle**: Mỗi HTTP request nhận 1 `Session` cô lập từ `get_db()` (tự động `rollback()` nếu phát sinh ngoại lệ và `close()` ở `finally`); tác vụ sao lưu nền `execute_pg_backup_job` tự khởi tạo phiên độc lập qua `SessionLocal()` với khối `try/commit/rollback/finally: db.close()` (trong khi `get_db_context()` được cung cấp sẵn cho các tác vụ/CLI độc lập khác).

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, Starlette 1.10.0, Pydantic 2.14.2, SQLAlchemy 2.1.6, PyJWT 2.15.1 (`HS256`), `bcrypt` 5.0.0, `python-dotenv` 1.2.4, `psycopg` 3.3.7.
- **Database**: PostgreSQL 16 (qua Docker Compose `compose.yaml` ánh xạ cổng `127.0.0.1:5432`, khởi tạo lược đồ `database/01_schema.sql`), công cụ sao lưu dòng lệnh `pg_dump`; môi trường kiểm thử tự động sử dụng SQLite `:memory:` với ánh xạ tương thích kiểu `INET` / `BigInteger`.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, React Router DOM 7.18.5, lớp `ApiClient` (`fetch` kết hợp `AbortController` timeout 8.000ms).

### Danh sách User Story

#### US-44

##### Mô tả nhu cầu
Hệ thống cần hạ tầng bảo mật nền tảng đáp ứng các yêu cầu phi chức năng về băm mật khẩu an toàn, phiên JWT có khả năng thu hồi, kiểm soát phân quyền RBAC trên API và giao diện, chống dò quét IDOR, cùng nhật ký kiểm toán bất biến `audit_logs` phục vụ truy vết bảo mật.

##### Tiêu chí nghiệm thu
- Mật khẩu băm bằng `bcrypt` với hệ số chi phí cấu hình qua `BCRYPT_ROUNDS` (mặc định `12`) và chính sách độ mạnh tối thiểu `MIN_PASSWORD_LENGTH = 8` (gồm chữ hoa, chữ thường, chữ số).
- Khi cư dân (`RESIDENT`) truy cập tài nguyên thuộc hộ gia đình khác `household_id` của mình qua `check_household_access`, hệ thống từ chối bằng HTTP `404 NOT_FOUND` (chống IDOR) và ghi bản ghi `audit_logs` với `action = "ACCESS_DENIED"`.
- Middleware `require_roles(...)` từ chối request thiếu/sai token (`401 UNAUTHENTICATED`), token đã bị thu hồi sau `logout` (`401 UNAUTHENTICATED`), tài khoản đang có `must_change_password = True` (`403 PASSWORD_CHANGE_REQUIRED` trừ cụm `/auth`), hoặc vai trò không đủ thẩm quyền (`403 FORBIDDEN`) kèm ghi `audit_logs`.
- Bảng `audit_logs` chỉ cho phép thêm mới (append-only): từ chối cập nhật, xóa bản ghi và `TRUNCATE` ở tầng trigger PostgreSQL; trường `ip_address` chuẩn hóa qua `sanitize_ip_address` trước khi lưu cột kiểu `INET`.
- Frontend bảo vệ route bằng `ProtectedRoute` và `RoleRoute`, chặn truy cập chéo vai trò tới `/admin/backups`.

#### US-45

##### Mô tả nhu cầu
Quản trị viên (`ADMIN`) cần tính năng kích hoạt sao lưu cơ sở dữ liệu thủ công theo yêu cầu và theo dõi trạng thái, dung lượng các phiên sao lưu tự động hoặc thủ công để đảm bảo an toàn dữ liệu vận hành.

##### Tiêu chí nghiệm thu
- Chỉ vai trò `ADMIN` được gọi `POST /api/v1/system/backups` và `GET /api/v1/system/backups`; mọi vai trò khác nhận `403 FORBIDDEN`.
- `POST /api/v1/system/backups` tạo bản ghi `BackupJob` trạng thái `QUEUED`, ghi `AuditLog` (`action = "CREATE_BACKUP"`), đăng ký tác vụ nền `execute_pg_backup_job` và trả HTTP `202 Accepted`.
- Tiến trình nền chuyển trạng thái `RUNNING` $\rightarrow$ thực thi `pg_dump` ghi tệp `.dump` vào `BACKUP_DIR` $\rightarrow$ cập nhật `SUCCEEDED`, `finished_at`, `size_bytes`, `file_path`; nếu lỗi cập nhật `FAILED` và `error_message`.
- `GET /api/v1/system/backups` trả về `BackupJobPage` phân trang (`page`, `page_size`, `total`, `items`) sắp xếp mới nhất trước.
- Giao diện `/admin/backups` (`SystemBackupPage`) hiển thị bảng lịch sử phân trang (`PAGE_SIZE = 20`), tổng số chính xác theo `total` từ API, nhãn trạng thái `SUCCEEDED`/`RUNNING`/`QUEUED`/`FAILED` và nút kích hoạt sao lưu ngay.

#### US-46

##### Mô tả nhu cầu
Toàn bộ dịch vụ Backend và Frontend cần thống nhất khung hợp đồng RESTful `/api/v1`, cấu trúc thông báo lỗi, phân trang chuẩn và cơ chế giao dịch ACID ở tầng kết nối CSDL để làm chuẩn phát triển chung cho toàn đội.

##### Tiêu chí nghiệm thu
- Mọi endpoint nghiệp vụ sử dụng tiền tố `/api/v1`, định dạng JSON thống nhất, và cấu trúc lỗi chuẩn `Error` gồm `code`, `message`, `details` (`field`, `message`, `row`) khi phát sinh `AppAPIException`, `RequestValidationError` (`400 VALIDATION_ERROR`), `StarletteHTTPException` hoặc lỗi hệ thống `500 INTERNAL_SERVER_ERROR`.
- Phản hồi danh sách phân trang kế thừa `PageMeta` (`page >= 1`, `page_size` trong khoảng `1..100`, `total >= 0`).
- Các cấu hình nhạy cảm và kết nối PostgreSQL tự động nạp từ tệp `.env` gốc dự án trước khi fallback sang biến mặc định `Settings`.
- Dependency `get_db()` bảo đảm cô lập transaction per-request và `rollback()` tự động khi phát sinh ngoại lệ; `ApiClient` giới hạn thời gian chờ (`8000ms`), xử lý chuẩn `ApiError`, `REQUEST_TIMEOUT` (`408`), `BACKEND_OFFLINE` (`503`) và tự động thu hồi token khi nhận `401` ngoài `/auth/login`.

### Đặc tả Use Case

#### UC-44

##### Tác nhân
Mọi người dùng đã xác thực hoặc chưa xác thực, Quản trị viên (`ADMIN`), Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Client gửi HTTP request kèm header `Authorization: Bearer <JWT>` (từ `ApiClient` đọc `localStorage.bluemoon_token`).
2. `get_current_user` tách Bearer token, kiểm tra `is_token_revoked(token)` trong bộ nhớ khóa an toàn luồng `_REVOKED_LOCK`, giải mã chữ ký JWT theo `JWT_SECRET` và thuật toán `HS256`.
3. Hệ thống truy vấn lại bản ghi `User` từ DB, kiểm tra tài khoản tồn tại và `is_active = True` (còn trạng thái khóa tạm `locked_until` được kiểm tra tại `POST /api/v1/auth/login`).
4. `require_roles(...)` kiểm tra nếu `user.must_change_password = True` thì từ chối (`403 PASSWORD_CHANGE_REQUIRED`); đối với các endpoint được phép gọi trước khi đổi mật khẩu (`/auth/logout`, `/auth/me`, `/auth/change-password`), router sử dụng trực tiếp `Depends(get_current_user)` thay vì `require_roles(...)`. Tiếp theo `require_roles` đối chiếu `user.role.code` với tập vai trò cho phép.
5. Nếu endpoint tác động tài nguyên theo `household_id`, `check_household_access` cho phép `ADMIN`/`ACCOUNTANT`/`TREASURER` đi qua và chỉ cho phép `RESIDENT` truy cập đúng `user.household_id`.
6. Khi thao tác bị từ chối quyền hoặc phát sinh kiểm toán, hệ thống dùng `sanitize_ip_address` trích lọc địa chỉ IP hợp lệ (IPv4/IPv6) rồi ghi bản ghi vào bảng `audit_logs`.

##### Ngoại lệ
- Thiếu header Bearer, token sai chữ ký, hết hạn hoặc đã thu hồi qua `/auth/logout` $\rightarrow$ HTTP `401 UNAUTHENTICATED`.
- Tài khoản chưa đổi mật khẩu lần đầu gọi API quản trị $\rightarrow$ HTTP `403 PASSWORD_CHANGE_REQUIRED` + ghi `AuditLog (ACCESS_DENIED)`.
- Tài khoản `RESIDENT` truy cập dữ liệu của `household_id` khác hoặc vai trò không đủ thẩm quyền $\rightarrow$ `check_household_access` trả `404 NOT_FOUND`; `require_roles` trả `403 FORBIDDEN`; cả hai đều ghi `AuditLog (ACCESS_DENIED)`.

#### UC-45

##### Tác nhân
Quản trị viên (`ADMIN`).

##### Luồng xử lý chính
1. Quản trị viên mở tuyến đường `/admin/backups` (được bảo vệ bởi `ProtectedRoute` và `RoleRoute(['ADMIN'])`).
2. `SystemBackupPage` gọi `GET /api/v1/system/backups?page=1&page_size=20` thông qua `ApiClient.getBackupJobs` và hiển thị bảng lịch sử sao lưu.
3. Quản trị viên bấm nút tạo bản sao lưu ngay; UI gửi `POST /api/v1/system/backups` qua `ApiClient.triggerBackup`.
4. Backend kiểm tra quyền `ADMIN`, khởi tạo bản ghi `backup_jobs` trạng thái `QUEUED` với `requested_by = current_user.id`, ghi `AuditLog (action = "CREATE_BACKUP")`, commit transaction; nếu `bind.dialect.name == "postgresql"`, router lên lịch chạy `execute_pg_backup_job(job.id)` qua `BackgroundTasks` và trả về HTTP `202 Accepted` kèm bản ghi `BackupJob`.
5. Trong nền, `execute_pg_backup_job` mở session `SessionLocal()`, chuyển trạng thái `RUNNING`, chạy `pg_dump` xuất tệp `.dump` vào `BACKUP_DIR`, cập nhật `size_bytes`, `file_path`, `finished_at` và trạng thái `SUCCEEDED` (lưu ý: nhánh `run_scheduled_backup` định kỳ hiện vẫn tạo đường dẫn mô phỏng `.sql.gz`).
6. UI thông báo kết quả khởi tạo tiến trình và cho phép làm mới hoặc chuyển trang danh sách sao lưu.

##### Ngoại lệ
- Người dùng không có quyền `ADMIN` $\rightarrow$ UI chuyển hướng khi qua `RoleRoute`; API trả `403 FORBIDDEN`.
- Tiến trình `pg_dump` trả về mã thoát khác 0, không tìm thấy nhị phân `PG_DUMP_PATH`, hết thời gian chờ 300 giây hoặc lỗi ngoại lệ $\rightarrow$ job chuyển trạng thái `FAILED` và lưu thông điệp vào `error_message`.

#### UC-46

##### Tác nhân
Frontend `ApiClient`, FastAPI Application Server, PostgreSQL Database.

##### Luồng xử lý chính
1. `Settings` nạp tự động biến môi trường từ tệp `.env` gốc (`override=False`) và `backend/.env`.
2. Khi có HTTP request, FastAPI định tuyến qua CORS (`CORS_ORIGINS`), cấp `Session` qua `Depends(get_db)` và ép kiểu đường dẫn.
3. Nếu xử lý thành công, endpoint trả về JSON theo Pydantic schema đã cấu hình `extra="ignore"` (hoặc phân trang kế thừa `PageMeta`).
4. Nếu phát sinh `AppAPIException`, `RequestValidationError`, `StarletteHTTPException` hoặc ngoại lệ hệ thống chưa bắt, bộ xử lý ngoại lệ tập trung trên `app` đóng gói phản hồi JSON chuẩn `Error(code, message, details)`.
5. Trên Frontend, `ApiClient.executeFetch` chuẩn hóa `Content-Type: application/json` (hoặc giữ nguyên boundary với `FormData`), đính Bearer token, áp dụng timeout `8000ms` và ánh xạ phản hồi lỗi thành `ApiError`.

##### Ngoại lệ
- Sai dữ liệu đầu vào Pydantic / tham số truy vấn $\rightarrow$ HTTP `400 VALIDATION_ERROR` kèm danh sách `details` chỉ rõ từng `field`.
- Quá thời gian chờ `8000ms` ở `ApiClient` $\rightarrow$ ném `ApiError('REQUEST_TIMEOUT', ..., 408)`; mất kết nối máy chủ API $\rightarrow$ `ApiError('BACKEND_OFFLINE', ..., 503)`.
- Lỗi chưa xác định ở Backend $\rightarrow$ `get_db()` thực hiện `db.rollback()`, trả HTTP `500 INTERNAL_SERVER_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Client gui HTTP Request kem Bearer JWT] --> B{Token hop le va chua thu hoi}
    B -- Khong --> C[Tra 401 UNAUTHENTICATED]
    B -- Co --> D{Tai khoan active va khong bi khoa}
    D -- Khong --> E[Tra 401 hoac 403]
    D -- Co --> F{Co can doi mat khau lan dau}
    F -- Co va Route yeu cau --> G[Ghi AuditLog ACCESS_DENIED va tra 403 PASSWORD_CHANGE_REQUIRED]
    F -- Khong hoac duoc mien --> H{Vai tro va quyen household hop le}
    H -- Sai vai tro --> I[Ghi AuditLog ACCESS_DENIED va tra 403 FORBIDDEN]
    H -- Truy cap cheo ho --> J[Ghi AuditLog ACCESS_DENIED va tra 404 NOT_FOUND]
    H -- Hop le --> K[Thuc thi Business Logic trong ACID Session get_db]
    K --> L{Phat sinh ngoai le}
    L -- Co --> M[Rollback Session va dong goi Error JSON]
    L -- Khong --> N[Commit hoac BackgroundTasks pg_dump va tra ket qua]
```

### Dữ liệu xử lý
- **`audit_logs`**: `id`, `user_id` (FK `users.id`), `action`, `entity_type`, `entity_id`, `old_value` (`JSON`), `new_value` (`JSON`), `reason`, `ip_address` (`INET`), `user_agent`, `created_at` (WORM bất biến qua trigger PostgreSQL).
- **`backup_jobs`**: `id`, `status` (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), `requested_by` (FK `users.id`), `requested_at`, `finished_at`, `size_bytes`, `file_path`, `error_message`, `created_at`.
- **Cấu trúc phản hồi chung**: `Error(code, message, details: List[ErrorDetail])`, `PageMeta(page, page_size, total)`, `TokenPayload(sub, username, role, household_id, must_change_password, exp, iat)`.

### Hợp đồng API
Tuân thủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml) và [docs/API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/health`: Kiểm tra trạng thái sống của dịch vụ API (`{"status": "ok", "app": ..., "version": "1.0.0"}`), công khai không yêu cầu token.
- `POST /api/v1/system/backups`: Vai trò `ADMIN` (`require_roles("ADMIN")`), trả `202 Accepted` với schema `BackupJob`, kích hoạt sao lưu bất đồng bộ và ghi `AuditLog (CREATE_BACKUP)`.
- `GET /api/v1/system/backups`: Vai trò `ADMIN`, tham số truy vấn `page` (`>= 1`), `page_size` (`1..100`), `status` (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), trả `200 OK` với schema `BackupJobPage`.
- Các route kiểm thử nội bộ bảo mật tại `main.py`: `GET /api/v1/test/admin-only` (`ADMIN`) và `GET /api/v1/test/households/{household_id}` (`check_household_access`).

### Thiết kế giao diện
- **Bảo vệ tuyến đường (`frontend/src/App.tsx`)**: `ProtectedRoute` chuyển hướng người dùng chưa đăng nhập về `/login`; `RoleRoute` kiểm tra `hasRole(...roles)` trước khi render trang con, chuyển về `/dashboard` nếu không đủ quyền.
- **Lớp giao tiếp HTTP (`frontend/src/api/index.ts`)**: `ApiClient.executeFetch` gắn token JWT, áp dụng `AbortController` `8000ms` (`15000ms` cho tải tệp nhị phân), tự xóa token và kích hoạt `onUnauthorized` khi gặp `401` (ngoại trừ `/auth/login`).
- **Màn hình Sao lưu CSDL (`/admin/backups` — `SystemBackupPage.tsx`)**: Giới hạn truy cập `['ADMIN']`, thẻ trạng thái hệ thống sao lưu, nút `Kích hoạt sao lưu ngay`, bảng danh sách lịch sử với `PAGE_SIZE = 20`, phân trang `Trang trước` / `Trang sau`, hiển thị `total` từ server và badge phân biệt 4 trạng thái `SUCCEEDED`, `RUNNING`, `QUEUED`, `FAILED`.

### Tiêu chuẩn hoàn thành
- 100% tiêu chí `AC-44.x`, `AC-45.x`, `AC-46.x` đạt yêu cầu kiểm thử tự động trong `test_us44_security.py`, `test_us45_system_backups.py` và `test_advanced_testing_sprint1.py`.
- Xác nhận đối chiếu hợp đồng API khớp `docs/openapi.yaml` qua `test_contract_drift.py`.
- Không sử dụng xóa cứng trên dữ liệu lịch sử; bảo đảm `audit_logs` bất biến; TypeScript kiểm tra tĩnh `tsc --noEmit` không lỗi.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả chính thức và thiết kế triển khai cho cụm Xác thực Bảo mật (`US-44`, `US-45`, `US-46`).

#### Nội dung mới
- Khởi tạo đặc tả và kiến trúc bảo mật nền tảng (`US-44`) gồm các mô hình `Role`, `User`, `AuditLog`, `BackupJob`, cùng middleware xác thực JWT, kiểm soát RBAC `require_roles` và phòng chống truy cập chéo hộ IDOR `check_household_access`.
- Thiết lập khung hợp đồng REST `/api/v1`, cấu trúc bao lỗi chuẩn `Error`/`PageMeta`, vòng đời phiên làm việc CSDL ACID (`get_db`, `get_db_context`) (`US-46`) và các endpoint sao lưu hệ thống `POST/GET /api/v1/system/backups` (`US-45`).

### v1.1

#### Nội dung cũ
- Cấu hình Backend chưa tự động nạp tệp `.env` gốc dự án và sử dụng mặc định hostname `localhost`.
- Trường `AuditLog.ip_address` khai báo kiểu `String(50)` trên ORM thay vì kiểu `INET` của `database/01_schema.sql`.
- `POST /api/v1/system/backups` chỉ tạo bản ghi `QUEUED`, chưa kích hoạt chạy tiến trình `pg_dump` ở chế độ nền.

#### Nội dung mới
- Tích hợp cấu hình kết nối với hạ tầng Docker PostgreSQL 16 (`compose.yaml` chuẩn hóa user `bluemoon_app`); xử lý `BUG_BE_US_44_ENV_AUTOLOAD_01` bằng cơ chế tự nạp `.env` gốc trong `core/config.py` và chuẩn hóa host `127.0.0.1`.
- Xử lý `BUG_BE_US_44_INET_TYPE_02`: chuyển kiểu `AuditLog.ip_address` sang `INET().with_variant(String(50), "sqlite")` đồng nhất với `database/01_schema.sql`.
- Xử lý `BUG_BE_US_45_PG_DUMP_03`: nối `BackgroundTasks` gọi `execute_pg_backup_job` thực thi công cụ `pg_dump` xuất tệp sao lưu `.dump` bất đồng bộ.

### v1.2

#### Nội dung cũ
- Giao diện quản trị sao lưu mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa kết nối API `/api/v1/system/backups`.

#### Nội dung mới
- Khởi tạo hệ thống design tokens giao diện và xây dựng màn hình `SystemBackupPage` (`/admin/backups`) từ bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu lên tích hợp `ApiClient` REST `/api/v1` thực tế, kết nối `GET/POST /api/v1/system/backups` với cấu hình phân trang ban đầu (`page: 1, page_size: 50`).

### v1.3

#### Nội dung cũ
- Tuyến đường `/admin/backups` trên Frontend chưa chặn truy cập chéo vai trò ở tầng router.

#### Nội dung mới
- Xử lý `BUG_FE_US_01_RBAC_DECIMAL_04`: bổ sung lớp bảo vệ `RoleRoute(['ADMIN'])` cho tuyến `/admin/backups` nhằm kiểm soát phân quyền giao diện ở tầng router.

### v1.4

#### Nội dung cũ
- JWT đã `logout` chưa bị chặn khi sử dụng lại trước thời điểm hết hạn token.
- `AuditLog.ip_address` tiếp nhận giá trị thô `'testclient'` hoặc chuỗi không chuẩn gây lỗi kiểu `INET` trên PostgreSQL.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_TOKEN_REVOKE_01`: bổ sung cơ chế thu hồi token theo luồng an toàn `_REVOKED_TOKENS` + `_REVOKED_LOCK` trong `core/security.py`.
- Xử lý `BUG_BE_US_44_TESTCLIENT_INET_02`: bổ sung hàm `sanitize_ip_address` trong `core/rbac_middleware.py` để chuẩn hóa địa chỉ IPv4/IPv6 trước khi ghi vào `audit_logs`.

### v1.5

#### Nội dung cũ
- `SystemBackupPage` giới hạn cố định 50 dòng không phân trang, đếm sai tổng số theo `jobs.length` và hiển thị thiếu phân biệt badge trạng thái.
- `ApiClient` chưa thống nhất luồng xử lý hết phiên khi gặp mã `401`.

#### Nội dung mới
- Chuẩn hóa callback `onUnauthorized` trong `ApiClient` khi nhận phản hồi `401` (ngoại trừ `/auth/login`) để tự động xóa token và chuyển về trạng thái chưa đăng nhập.
- Xử lý `BUG_FE_US_45_BACKUP_PAGINATION_03`: cập nhật phân trang `PAGE_SIZE = 20`, hiển thị đúng `total` từ API, hoàn thiện badge phân biệt 4 trạng thái (`SUCCEEDED`, `RUNNING`, `QUEUED`, `FAILED`) trên `SystemBackupPage`, kèm rà soát đồng bộ đặc tả với `docs/openapi.yaml`, CSDL và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
