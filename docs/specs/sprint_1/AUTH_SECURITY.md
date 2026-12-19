# Đặc tả cụm Xác thực Bảo mật

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Người viết
Backend Developer, Frontend Developer, Database & API Contract Specialist

### Phạm vi tính năng
Cụm tính năng Xác thực Bảo mật (`US-44`, `US-45`, `US-46`) là lớp hạ tầng nền tảng thuộc Sprint 1 (`13/10/2026 - 30/10/2026`), bảo đảm an toàn truy cập cho mô hình 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), cơ chế sao lưu/phục hồi thảm họa, chuẩn hóa hợp đồng REST `/api/v1` và tính toàn vẹn giao dịch ACID.

- `US-44`: Kiến trúc bảo mật nền tảng, băm mật khẩu `bcrypt` có salt, xác thực JWT, middleware RBAC 5 vai trò, chống truy cập chéo hộ (IDOR), nhật ký kiểm toán bất biến `audit_logs`, tuân thủ bảo vệ PII (`NFR-011`) và bảo vệ tuyến đường giao diện theo phân quyền.
- `US-45`: Chính sách sao lưu tự động hằng ngày lúc `02:00` (`GET/PATCH /api/v1/system/backup-policy`), kích hoạt sao lưu thủ công (`POST /api/v1/system/backups`), theo dõi chi tiết/lịch sử sao lưu (`GET /api/v1/system/backups`, `GET /api/v1/system/backups/{id}`), và khôi phục an toàn sang DB mới (`POST /api/v1/system/backups/{id}/restore`) bảo toàn chuỗi số chứng từ. *(RPO định lượng và tự động hóa cutover ghi nhận tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md) — `TD-05`, `TD-07`).*
- `US-46`: Chuẩn hóa cấu trúc phản hồi REST `/api/v1`, bao lỗi thống nhất `Error` (`code`, `message`, `details`), phân trang chuẩn `PageMeta`, vòng đời phiên làm việc CSDL ACID và quy chuẩn giao tiếp API thống nhất.

### Kiến trúc áp dụng
- **Modular Layered Monolith**: Tách biệt tầng Router, Middleware/Security (`JWT` + `RBAC` + `IDOR Guard`), Service (`BackupService`), Schema (`Error`, `PageMeta`, `BackupJob`, `BackupPolicy`) và ORM Model (`Role`, `User`, `AuditLog`, `BackupJob`, `BackupPolicy`, `DocumentCounter`).
- **RBAC 5 Vai trò (SoD) + IDOR Defense-in-Depth (`NFR-002`, `NFR-011`)**: Middleware xác thực JWT kèm danh sách thu hồi phiên (dùng cho đăng xuất và tài khoản bị khóa), kiểm tra cờ `must_change_password`, đối chiếu trực tiếp vai trò hiệu lực trên CSDL cho 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) và ngăn truy cập trái thẩm quyền hoặc chéo hộ khác (`403 FORBIDDEN` kèm `AuditLog` `ACCESS_DENIED`).
- **WORM Audit Trail (`NFR-004`)**: Mọi thao tác từ chối quyền hoặc thay đổi nhạy cảm được ghi vào bảng `audit_logs` chỉ cho phép thêm mới (bảo vệ bằng trigger PostgreSQL chặn `UPDATE`, `DELETE`, `TRUNCATE`).
- **Single ACID Session, Idempotency & Backup/Restore Safety (`NFR-008`)**: Mỗi HTTP request chạy trong một DB transaction cô lập (rollback tự động khi có lỗi); các endpoint ghi nhận giao dịch thu tiền bắt buộc header `Idempotency-Key`; sao lưu ghi nguyên tử (`.partial` $\rightarrow$ `pg_restore --list` $\rightarrow$ `.sha256` $\rightarrow$ `.dump` tại volume độc lập); phục hồi giải nén ra DB mới tách biệt (không chạy `--clean` đè DB sống đang mở pool), đồng bộ `document_counters.last_no` theo mốc `prior` và hỗ trợ cắt chuyển trong giới hạn `RTO <= 2 giờ`.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, PyJWT (`HS256`), `bcrypt` (cost factor $\ge 12$), `pg_dump` / `pg_restore`, bộ lập lịch cron `02:00` sáng.
- **Database**: PostgreSQL 15+ (`roles`, `users`, `audit_logs`, `backup_policies`, `backup_jobs`, `document_counters`).
- **Frontend**: React, TypeScript, lớp định tuyến bảo vệ (`ProtectedRoute`, `RoleRoute`), `ApiClient` REST `/api/v1`.

### Danh sách User Story

#### US-44

##### Mô tả nhu cầu
Đội phát triển và hệ thống cần hạ tầng bảo mật nền tảng đáp ứng yêu cầu băm mật khẩu an toàn, truyền tải HTTPS, phiên JWT có thể thu hồi, kiểm soát RBAC 5 vai trò, chống truy cập chéo hộ (IDOR) và nhật ký kiểm toán bất biến `audit_logs`.

##### Tiêu chí nghiệm thu
- `AC-44.1`: Ở cả 3 ngữ cảnh tạo tài khoản mới, đăng nhập và đổi mật khẩu, mật khẩu lưu dạng băm `bcrypt` có salt (rounds $\ge 12$), tuyệt đối không lưu hoặc ghi nhật ký (`audit_logs` và log ứng dụng) dưới dạng văn bản rõ; đáp ứng chính sách độ mạnh mật khẩu tối thiểu `8` ký tự gồm chữ và số (`^(?=.*[A-Za-z])(?=.*\d).{8,}$`, `NFR-001`, `D-13`).
- `AC-44.2`: Mọi truy cập trái thẩm quyền vai trò hoặc truy cập chéo tài nguyên của hộ khác đều bị từ chối với `403 FORBIDDEN` và tự động ghi bản ghi `audit_logs` với `action = "ACCESS_DENIED"` (`NFR-002`).
- `AC-44.3`: Toàn bộ dữ liệu tài khoản và thông tin cá nhân trên màn hình đăng nhập cũng như khi tra cứu/cập nhật sau đăng nhập đều truyền qua kênh mã hóa HTTPS/TLS (`NFR-001`); tài khoản chưa đổi mật khẩu lần đầu (`must_change_password = True`) bị chặn `403 PASSWORD_CHANGE_REQUIRED` ngoài cụm `/auth`; dữ liệu PII nhạy cảm (số CCCD, ngày sinh, cảnh báo cư trú cá nhân) chỉ hiển thị cho vai trò được phân quyền (`BQT` và `RESIDENT` chính chủ, chặn `ADMIN`/`ACCOUNTANT`/`TREASURER` theo `NFR-011`).
- Bảng `audit_logs` bất biến ở tầng CSDL (chặn `UPDATE`, `DELETE`, `TRUNCATE`); địa chỉ IP chuẩn hóa trước khi lưu vào cột kiểu `INET`.
- Giao diện bảo vệ toàn bộ tuyến nội bộ bằng `ProtectedRoute` và `RoleRoute` đúng Ma trận phân quyền 5 vai trò.

#### US-45

##### Mô tả nhu cầu
Quản trị kỹ thuật (`ADMIN`) cần thiết lập lịch sao lưu CSDL tự động hằng ngày lúc `02:00`, chủ động tạo bản sao lưu theo yêu cầu, xem lịch sử/chi tiết sao lưu và thực hiện phục hồi khi có sự cố mà không làm trùng số chứng từ.

##### Tiêu chí nghiệm thu
- `AC-45.1`: Thiết lập và duy trì chính sách sao lưu tự động lúc `02:00` hằng ngày (`cron_schedule`), lưu giữ tối thiểu `30` ngày (`retention_days >= 30`) tại vị trí lưu trữ độc lập qua `GET/PATCH /api/v1/system/backup-policy` (chỉ `ADMIN`).
- `AC-45.2`: Kích hoạt phục hồi qua `POST /api/v1/system/backups/{id}/restore` (chỉ áp dụng với bản sao `SUCCEEDED`, chặn `409 BACKUP_NOT_SUCCEEDED` / `RESTORE_IN_PROGRESS`), xác minh SHA-256 & cấu trúc archive, trích xuất mốc `prior` (`RECEIPT`, `UTILITY_RECEIPT`, `DONATION`), phục hồi ra DB mới tách biệt (`bluemoon_restored` — không ghi đè DB sống đang mở pool), chạy `sync_document_counters(prior)` + ghi `AuditLog (RESTORE_BACKUP)` trên DB mới để kỹ thuật viên cắt chuyển `DATABASE_URL` trong giới hạn `RTO <= 2 giờ` (`NFR-003`, `D-13`, `AC-46.2`, `NFR-008`). *(Biên `TD-05`, `TD-07` tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md)).*
- `AC-45.3`: `POST /api/v1/system/backups` (`ADMIN`) tạo bản ghi `BackupJob` (`job_type = BACKUP`, `trigger_type = MANUAL`, `status = QUEUED`), ghi `AuditLog (CREATE_BACKUP)`, kích hoạt chạy nền tạo bản sao đầy đủ và trả `202 Accepted`; `GET /api/v1/system/backups` & `GET /api/v1/system/backups/{id}` cho phép theo dõi trạng thái (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`) và kết quả trên màn hình quản trị sao lưu.

#### US-46

##### Mô tả nhu cầu
Đội phát triển cần chuẩn hóa hợp đồng RESTful `/api/v1`, cấu trúc thông báo lỗi, phân trang chuẩn và tính toàn vẹn giao dịch ACID khi có nhiều thao tác đồng thời hoặc gián đoạn kết nối.

##### Tiêu chí nghiệm thu
- `AC-46.1`: Bảo đảm hiệu năng đáp ứng tải tối thiểu `20` người dùng thuộc các vai trò thao tác đồng thời vào giờ cao điểm (tra cứu và thu tiền) với thời gian tải trang $\le 3$ giây và hệ thống không bị treo (`NFR-010`, `D-13`); đồng thời đáp ứng ngưỡng `NFR-005` / `D-01` trên quy mô `1.000` hộ / `5.000` nhân khẩu (tìm kiếm $\le 1\text{s}$, Trang chủ điều hành & cập nhật trạng thái công nợ $\le 2\text{s}$, xuất báo cáo $\le 3\text{s}$, tạo kỳ thu `1.000` hộ $\le 10\text{s}$).
- `AC-46.2`: Mọi giao dịch tài chính và cập nhật nhiều bảng chạy trong một DB Transaction ACID; mất kết nối giữa chừng rollback toàn bộ không để lại dữ liệu dở dang; sinh số chứng từ qua khóa dòng `document_counters` không trùng hay nhảy số; các endpoint thu tiền (`POST /payments`, `POST /utility-payments`, `POST /donations`) bắt buộc header `Idempotency-Key` (`8..100` ký tự, trùng payload trả lại kết quả cũ, khác payload trả `409 IDEMPOTENCY_KEY_REUSED`); tỷ lệ sẵn sàng hệ thống đạt tối thiểu `99%` (`NFR-008`, `D-13`).
- Mọi phản hồi phân trang dùng `PageMeta`; mọi lỗi trả về cấu trúc thống nhất `Error(code, message, details)`.

### Đặc tả Use Case

#### UC-44

##### Tác nhân
Mọi người dùng (đã/chưa xác thực), Quản trị kỹ thuật (`ADMIN`), Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Client gửi HTTP request kèm header `Authorization: Bearer <JWT>`.
2. Lớp bảo mật tách Bearer token, kiểm tra danh sách thu hồi token, giải mã chữ ký JWT `HS256` và truy vấn trạng thái hiện hành của người dùng (`is_active`, `role`) từ CSDL.
3. Middleware RBAC kiểm tra cờ `must_change_password` (trừ nhóm `/auth/logout`, `/auth/me`, `/auth/change-password`) và đối chiếu vai trò hiện tại với danh sách vai trò hợp lệ trong 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).
4. Với tài nguyên gắn `household_id`, lớp kiểm soát quyền hộ cho phép vai trò quản trị phù hợp quy định đi qua và giới hạn `RESIDENT` chỉ xem đúng `household_id` của chính mình.
5. Khi có vi phạm quyền hoặc sự kiện bảo mật, hệ thống chuẩn hóa địa chỉ IPv4/IPv6 và ghi bản ghi vào `audit_logs`.

##### Ngoại lệ
- Thiếu token, token sai chữ ký, hết hạn hoặc đã thu hồi $\rightarrow$ `401 UNAUTHENTICATED`.
- Chưa đổi mật khẩu lần đầu khi gọi endpoint nghiệp vụ $\rightarrow$ `403 PASSWORD_CHANGE_REQUIRED` + ghi `AuditLog (ACCESS_DENIED)`.
- Tài khoản bị khóa bởi `ADMIN` $\rightarrow$ `403 ADMIN_LOCKED`.
- Sai vai trò hoặc truy cập chéo dữ liệu hộ khác $\rightarrow$ `403 FORBIDDEN` + ghi `AuditLog (ACCESS_DENIED)`.

#### UC-45

##### Tác nhân
Quản trị kỹ thuật (`ADMIN`), Hệ thống lập lịch tự động (`cron 02:00`).

##### Luồng xử lý chính
1. `ADMIN` mở màn hình Sao lưu & Phục hồi (`/admin/backups`), xem chính sách sao lưu hiện tại (`GET /api/v1/system/backup-policy`) và lịch sử các phiên (`GET /api/v1/system/backups`).
2. `ADMIN` có thể điều chỉnh lịch, số ngày lưu giữ ($\ge 30$), đích lưu trữ hoặc bật/tắt tự động qua `PATCH /api/v1/system/backup-policy`.
3. Khi bấm sao lưu ngay (`POST /api/v1/system/backups`) hoặc tới giờ cron `02:00`, hệ thống tạo bản ghi `BackupJob` (`job_type = BACKUP`, `trigger_type = MANUAL/SCHEDULED`, `status = QUEUED`), ghi `AuditLog`, thực thi `pg_dump` ở tiến trình nền và cập nhật `SUCCEEDED` kèm `size_bytes`, `storage_location`, `expires_at`.
4. Khi chọn một bản sao `SUCCEEDED` và kích hoạt phục hồi (`POST /api/v1/system/backups/{id}/restore`), hệ thống xác minh `.sha256` & `pg_restore --list`, trích xuất mốc `prior` (`RECEIPT`, `UTILITY_RECEIPT`, `DONATION`), phục hồi toàn vẹn sang một DB mới tách biệt (`bluemoon_restored`), chạy `sync_document_counters(prior)` + ghi `AuditLog (RESTORE_BACKUP)` trên DB mới và cập nhật trạng thái job kèm đích DB để quản trị kỹ thuật cắt chuyển kết nối (`DATABASE_URL` & khởi động lại dịch vụ trong giới hạn `RTO <= 2 giờ`).

##### Ngoại lệ
- Vai trò khác `ADMIN` (`BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) $\rightarrow$ `403 FORBIDDEN`.
- `retention_days < 30` hoặc thông số chính sách không hợp lệ $\rightarrow$ `400 VALIDATION_ERROR`.
- Phục hồi từ bản sao chưa `SUCCEEDED` $\rightarrow$ `409 BACKUP_NOT_SUCCEEDED`; đang có tiến trình restore khác chạy $\rightarrow$ `409 RESTORE_IN_PROGRESS`.

#### UC-46

##### Tác nhân
Client (Frontend / Hệ thống tích hợp), FastAPI Server, PostgreSQL Database.

##### Luồng xử lý chính
1. Request đi vào `/api/v1/*` được cấp một phiên làm việc CSDL cô lập theo từng request.
2. Dữ liệu vào được kiểm tra kiểu/ràng buộc qua schema; xử lý nghiệp vụ đọc/ghi DB trong cùng một transaction ACID.
3. Hoàn tất thành công $\rightarrow$ commit transaction và trả JSON chuẩn theo schema (hoặc `PageMeta`).
4. Phát sinh lỗi nghiệp vụ/validation/hệ thống $\rightarrow$ rollback sạch transaction, đóng gói phản hồi `Error(code, message, details)`.

##### Ngoại lệ
- Sai dữ liệu đầu vào $\rightarrow$ `400 VALIDATION_ERROR` kèm `details` theo trường.
- Xung đột dữ liệu/trạng thái nghiệp vụ $\rightarrow$ `409 Conflict` kèm mã lỗi `UPPER_SNAKE_CASE` chuẩn.
- Lỗi máy chủ $\rightarrow$ rollback toàn bộ và trả `500 INTERNAL_ERROR` (không lộ stacktrace).

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Client gui HTTP Request kem Bearer JWT] --> B{Token hop le va chua thu hoi}
    B -- Khong --> C[Tra 401 UNAUTHENTICATED]
    B -- Co --> D{Tai khoan active}
    D -- Khong --> E[Tra 403 ADMIN_LOCKED]
    D -- Co --> F{Bat buoc doi mat khau lan dau}
    F -- Co va ngoai /auth --> G[Ghi AuditLog ACCESS_DENIED tra 403 PASSWORD_CHANGE_REQUIRED]
    F -- Khong hoac trong /auth --> H{Vai tro trong 5 Role va quyen ho hop le}
    H -- Sai quyen --> I[Ghi AuditLog ACCESS_DENIED tra 403 FORBIDDEN]
    H -- Hop le --> J[Thuc thi trong ACID Transaction]
    J --> K{Phat sinh ngoai le}
    K -- Co --> L[Rollback Transaction tra Error JSON]
    K -- Khong --> M[Commit va tra ket qua hoac 202 cho Backup/Restore]
```

### Dữ liệu xử lý
- **`audit_logs`**: `id`, `user_id`, `action`, `entity_type`, `entity_id`, `old_value` (`JSONB`), `new_value` (`JSONB`), `reason`, `ip_address` (`INET`), `user_agent`, `created_at` (chỉ thêm mới — WORM).
- **`backup_policies`**: `id`, `cron_schedule`, `retention_days` ($\ge 30$), `storage_target`, `enabled`, `updated_at`.
- **`backup_jobs`**: `id`, `job_type` (`BACKUP`, `RESTORE`), `trigger_type` (`MANUAL`, `SCHEDULED`), `source_backup_id`, `status` (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), `requested_by`, `requested_at`, `finished_at`, `size_bytes`, `storage_location` (`file_path`), `expires_at`, `error_message`, `created_at`.
- **`document_counters`**: `counter_code` (`RECEIPT`, `UTILITY_RECEIPT`, `DONATION`), `last_no` (tăng nguyên tử bằng row-level lock và đồng bộ sau restore).

### Hợp đồng API
Tuân thủ tuyệt đối đặc tả tại [docs/openapi.yaml](../../openapi.yaml):
- `GET /api/v1/system/backups` (`ADMIN`): `200 OK` `BackupJobPage` (`page`, `page_size`, `status`).
- `POST /api/v1/system/backups` (`ADMIN`): `202 Accepted` `BackupJob`.
- `GET /api/v1/system/backups/{id}` (`ADMIN`): `200 OK` `BackupJob`; `404 NOT_FOUND`.
- `GET /api/v1/system/backup-policy` (`ADMIN`): `200 OK` `BackupPolicy`.
- `PATCH /api/v1/system/backup-policy` (`ADMIN`): Body `BackupPolicyUpdate` $\rightarrow$ `200 OK` `BackupPolicy`; `400 VALIDATION_ERROR`.
- `POST /api/v1/system/backups/{id}/restore` (`ADMIN`): `202 Accepted` `BackupJob`; `404 NOT_FOUND`, `409 BACKUP_NOT_SUCCEEDED` / `RESTORE_IN_PROGRESS`.

- Các endpoint ghi nhận giao dịch thu tiền (`POST /api/v1/payments`, `POST /api/v1/utility-payments`, `POST /api/v1/donations`) bắt buộc header `Idempotency-Key` (trả `409 IDEMPOTENCY_KEY_REUSED` nếu tái sử dụng key với payload khác).

### Thiết kế giao diện
- **Bảo vệ tuyến đường & Khung ứng dụng**: `ProtectedRoute` điều hướng tài khoản chưa xác thực về `/login`; `RoleRoute` kiểm soát truy cập theo Ma trận phân quyền 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`); lớp gọi API chuẩn hóa timeout (`>= 15000ms` cho tác vụ nặng theo `NFR-005`), hỗ trợ `Idempotency-Key`, xử lý `401` tập trung và ánh xạ lỗi `Error`.
- **Tương thích & Khả dụng (`NFR-006`, `NFR-007`)**: Giao diện tiếng Việt rõ ràng, cỡ chữ và độ tương phản phù hợp người lớn tuổi, kiểm tra hợp lệ từng trường biểu mẫu kèm thông báo lỗi cụ thể; vận hành ổn định trên Chrome/Edge phiên bản mới nhất, hỗ trợ cố gắng Firefox/Safari và tương thích cơ bản trên máy tính bảng.
- **Màn hình Sao lưu & Phục hồi (`/admin/backups`)**: Dành riêng cho vai trò **`ADMIN`**; hiển thị thẻ cấu hình chính sách sao lưu tự động `02:00` (cho phép cập nhật qua `PATCH /system/backup-policy`), nút `Sao lưu ngay`, bảng lịch sử phân trang (`PAGE_SIZE = 20`) phân biệt `job_type`/`trigger_type`/trạng thái và nút `Phục hồi` cho bản sao `SUCCEEDED` (hiển thị hướng dẫn cắt chuyển DB đích sau khi tác vụ hoàn tất).

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-44.1..44.3`, `AC-45.1..45.3`, `AC-46.1..46.2` và `NFR-001..011` qua unit tests, integration tests PostgreSQL 15+ và kiểm thử hiệu năng/toàn vẹn kết nối.
- Bề mặt API chỉ phát hành qua tiền tố chuẩn `/api/v1` khớp hoàn toàn hợp đồng [openapi.yaml](../../openapi.yaml).
- Kiểm tra drift đối chiếu [openapi.yaml](../../openapi.yaml) đạt 100%, không hard delete, `audit_logs` bất biến, TypeScript/lint Frontend không lỗi.

### Sơ đồ trạng thái nghiệp vụ (`backup_jobs` & trạng thái khóa `users`)

```mermaid
stateDiagram-v2
    [*] --> QUEUED: POST /system/backups (ADMIN, 202)
    QUEUED --> RUNNING: worker thực thi pg_dump
    RUNNING --> SUCCEEDED: tạo tệp .dump + .sha256
    RUNNING --> FAILED: lỗi pg_dump / IO
    SUCCEEDED --> [*]: lưu trữ (>= 30 ngày)
    FAILED --> [*]
```

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: tạo tài khoản nhân sự / cư dân
    ACTIVE --> TEMP_LOCKED: sai mật khẩu 5 lần (423 ACCOUNT_LOCKED, 15 phút)
    TEMP_LOCKED --> ACTIVE: hết thời gian khóa hoặc ADMIN mở khóa
    ACTIVE --> DISABLED: ADMIN khóa (is_active=false, 403 ADMIN_LOCKED)
    DISABLED --> ACTIVE: ADMIN mở khóa (is_active=true)
```

*(Ghi chú: `TEMP_LOCKED` và `DISABLED` biểu diễn trạng thái runtime từ `locked_until` và `is_active` trên bảng `users`.)*

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đặc tả nền tảng | Chưa có đặc tả cụm Xác thực Bảo mật | Khởi tạo đặc tả `US-44`, `US-45`, `US-46` | `US-44`, `US-45`, `US-46` |
| Xác thực & kiểm toán | Chưa quy định cơ chế JWT, RBAC, nhật ký | Thiết lập JWT, RBAC và `audit_logs` bất biến | `US-44` |
| Sao lưu | Chưa có đặc tả sao lưu CSDL | Khởi tạo luồng sao lưu thủ công `/system/backups` | `US-45` |

### v1.1..v1.5

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Cấu hình & IP | Chưa chuẩn hóa nạp môi trường và kiểu IP | Chuẩn hóa nạp `.env` và kiểu `INET` cho cột IP | `US-44` |
| Thu hồi phiên | Chưa thu hồi JWT khi đăng xuất | Bổ sung thu hồi JWT khi gọi `/logout` | `US-44` |
| Tác vụ sao lưu | Chưa chạy nền `pg_dump` | Chuyển `pg_dump` sang tiến trình nền `202 Accepted` | `US-45` |
| Phân trang UI | Chưa quy định cỡ trang màn sao lưu | Chuẩn hóa `PAGE_SIZE = 20` cho lịch sử sao lưu | `US-45` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Mô hình 4 vai trò (`ADMIN` kiêm `BQT`) | Tách 5 vai trò độc lập; `ADMIN` chỉ giữ quản trị hệ thống/bảo mật | `CR-DB-01`, `CR-BE-01`, `CR-FE-01` |
| Mã lỗi bảo mật | Chưa chuẩn hóa đủ mã `403`/`500` | Chuẩn hóa `403 ADMIN_LOCKED`, `403 FORBIDDEN` (anti-IDOR), `500 INTERNAL_ERROR` | `CR-BE-01`, `CR-FE-01` |
| Chính sách mật khẩu | Chưa nêu ràng buộc chữ và số | Tối thiểu `8` ký tự gồm cả chữ và số | `CR-BE-01`, `NFR-001` |
| Idempotency | Chưa mô tả khóa chống trùng thu tiền | Bắt buộc header `Idempotency-Key` cho endpoint thu tiền | `CR-BE-01`, `NFR-008` |
| `backup-policy` | Chưa có chính sách sao lưu định kỳ | Bổ sung `GET/PATCH /api/v1/system/backup-policy` (cron `02:00`, `>= 30` ngày) | `CR-DB-01`, `CR-BE-01`, `CR-FE-01` |
| `backups/{id}` | Chưa có endpoint chi tiết phiên sao lưu | Bổ sung `GET /api/v1/system/backups/{id}` | `CR-BE-01`, `CR-FE-01` |
| `restore` | Chưa có luồng phục hồi dữ liệu | Bổ sung `POST /backups/{id}/restore` sang DB mới `bluemoon_restored` | `CR-BE-01`, `CR-FE-01` |
| `document_counters` | Chưa bảo vệ bộ đếm khi khôi phục | Đồng bộ `RECEIPT`, `UTILITY_RECEIPT`, `DONATION` theo mốc `prior` | `CR-BE-01`, `NFR-008` |
| Yêu cầu phi chức năng | Chưa dẫn chiếu đầy đủ `NFR-005..011` | Bổ sung phủ `NFR-005..011` và mục tiêu `RTO <= 2 giờ` | `NFR-005..011` |
| Nợ kỹ thuật | Chưa tách phần hoãn sang sau Sprint 4 | Dẫn chiếu `TD-05`, `TD-07` tại `docs/TECHNICAL_DEBT.md` | `TD-05`, `TD-07` |
| `API_CONTRACT.md` | Tham chiếu `docs/API_CONTRACT.md` | Đã gỡ; dùng `docs/openapi.yaml` làm nguồn chuẩn | `CR-BE-01` |
| Route `/api/v1/test/*` | Tham chiếu endpoint thử nghiệm `/test/*` | Đã gỡ khỏi đặc tả phát hành | `CR-BE-01` |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `stateDiagram-v2` (`backup_jobs`) | Chỉ có `flowchart` luồng nghiệp vụ | Bổ sung sơ đồ trạng thái `QUEUED → RUNNING → SUCCEEDED / FAILED` | `01_schema.sql`, `US-45` |
| `stateDiagram-v2` (khóa `users`) | Chưa có sơ đồ trạng thái khóa tài khoản | Bổ sung sơ đồ `ACTIVE / TEMP_LOCKED / DISABLED` (`423 ACCOUNT_LOCKED`, `403 ADMIN_LOCKED`) | `AC-28.2`, `AC-28.4` |
