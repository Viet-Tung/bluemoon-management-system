# Đặc tả cụm Nhật ký Thao tác

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhật ký Thao tác (`US-32`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026` theo kế hoạch `Plan.pdf`; khởi tạo mã nguồn Backend ngày `04/11/2026`, bổ sung sửa lỗi và giao diện tích hợp từ `21/11/2026` đến `27/11/2026`), cung cấp màn hình và API tra cứu, lọc đa tiêu chí lịch sử kiểm toán bất biến `audit_logs` phục vụ truy vết các thao tác nhạy cảm trên toàn hệ thống.

- `US-32`: Truy xuất và lọc nhật ký kiểm toán theo người thực hiện (`user_id`), mã hành động (`action`), loại thực thể (`entity_type`) và khoảng thời gian (`from` - `to`); hiển thị chi tiết dữ liệu cũ $\rightarrow$ mới (`old_value`, `new_value`), lý do, địa chỉ IP và `user_agent` trên màn hình `/admin/audit-logs`.

### Kiến trúc áp dụng
- **WORM Append-Only Storage**: Tầng PostgreSQL (`database/01_schema.sql`) gắn trigger `trg_audit_logs_immutable` (`forbid_modification`, `forbid_delete`) và `trg_audit_logs_no_truncate`, đảm bảo bảng `audit_logs` chỉ cho phép chèn mới và không thể sửa hay xóa qua API hoặc SQL thông thường.
- **Read-Only Audit Query Layer**: Endpoint `GET /api/v1/audit-logs` tách riêng tại `backend/app/routers/audit_logs.py` chỉ cấp quyền cho vai trò `ADMIN` thông qua `require_roles("ADMIN")`.
- **PostgreSQL INET Coercion & Debounced Filtering**: Kiểu ORM `INET().with_variant(String(50), "sqlite")` đi kèm `@field_validator("ip_address", mode="before")` để ép đối tượng `ipaddress` trả về từ PostgreSQL sang chuỗi JSON hợp lệ; tầng Frontend áp dụng debounce `300ms` và giữ toàn bộ bộ lọc đồng bộ phân trang `PAGE_SIZE = 20`.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `func.count`), Pydantic 2.14.2 (`PageMeta`, `field_validator`).
- **Database**: PostgreSQL 16 (bảng `audit_logs`, cột `ip_address INET`, `old_value`/`new_value JSONB`, trigger WORM); SQLite `:memory:` khi chạy kiểm thử tự động.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `AuditLogsPage.tsx`, `Modal`, `ApiClient.getAuditLogs`.

### Danh sách User Story

#### US-32

##### Mô tả nhu cầu
Ban Quản Trị (`ADMIN`) cần xem và lọc lịch sử các thao tác nhạy cảm (đổi đơn giá, đổi chủ hộ, chuyển nhượng căn hộ, khóa tài khoản, hủy biên lai, điều chỉnh chỉ số, xuất/hủy phiếu...) để giám sát minh bạch và truy vết trách nhiệm khi có sai lệch dữ liệu.

##### Tiêu chí nghiệm thu
- `AC-32.1`: Mỗi bản ghi lưu đầy đủ người thực hiện (`user_id`), thời điểm (`created_at`), hành động (`action`), loại và mã đối tượng (`entity_type`, `entity_id`), giá trị cũ $\rightarrow$ giá trị mới (`old_value`, `new_value`), lý do, IP và `user_agent`.
- Chỉ tài khoản `ADMIN` đã đổi mật khẩu lần đầu được truy xuất `GET /api/v1/audit-logs`; `ACCOUNTANT`, `TREASURER`, `RESIDENT` nhận HTTP `403 FORBIDDEN`.
- Không tồn tại bất kỳ endpoint `POST`, `PUT`, `PATCH`, `DELETE` nào chỉnh sửa hoặc xóa bản ghi `audit_logs`.

### Đặc tả Use Case

#### UC-32

##### Tác nhân
Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Quản trị viên truy cập tuyến đường `/admin/audit-logs` (bảo vệ bởi `ProtectedRoute` và `RoleRoute(['ADMIN'])`).
2. `AuditLogsPage` gửi `GET /api/v1/audit-logs?page=1&page_size=20` thông qua `ApiClient.getAuditLogs`.
3. Quản trị viên có thể nhập lọc theo mã hành động (`action` kèm `<datalist id="audit-actions">`), loại thực thể (`entity_type` kèm `<datalist id="audit-entities">`), `user_id`, khoảng ngày `from` - `to`, hoặc lọc nhanh cục bộ (`quickFilter`) trên trang hiện tại.
4. Khi gõ vào các ô lọc văn bản, giao diện chờ `300ms` debounce, reset `page = 1` và gọi lại `GET /api/v1/audit-logs`.
5. Backend kiểm tra nếu `from_date > to_date` thì trả `400 VALIDATION_ERROR`; ngược lại kết hợp các điều kiện lọc trên `AuditLog` (trong đó `from_date` gắn `00:00:00+00:00`, `to_date` gắn `23:59:59.999999+00:00`), sắp xếp `created_at DESC, id DESC`, trả `AuditLogPage`.
6. Quản trị viên bấm vào một dòng nhật ký để mở modal chi tiết hiển thị JSON `old_value`, `new_value`, `reason`, `ip_address` và `user_agent`.

##### Ngoại lệ
- Truyền `from > to` $\rightarrow$ Backend trả HTTP `400 VALIDATION_ERROR` với chi tiết trường `from`.
- Người dùng không phải `ADMIN` hoặc còn `must_change_password = True` $\rightarrow$ trả HTTP `403 FORBIDDEN` hoặc `403 PASSWORD_CHANGE_REQUIRED`.
- Người dùng cố gửi yêu cầu `DELETE`/`PATCH` tới `/api/v1/audit-logs` $\rightarrow$ HTTP `405 Method Not Allowed`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN mo man hinh AuditLogsPage] --> B[Nhap bo loc action entity user from to]
    B --> C[Debounce 300ms va reset page ve 1]
    C --> D[ApiClient.getAuditLogs gui GET audit-logs]
    D --> E{from lon hon to}
    E -- Co --> F[Tra 400 VALIDATION_ERROR]
    E -- Khong --> G[Truy van AuditLog UTC desc va phan trang]
    G --> H[Hien thi bang va Modal JSON old_value new_value]
```

### Dữ liệu xử lý
- **`audit_logs`**: `id` (`BIGINT PK`), `user_id` (`FK -> users.id`, nullable cho sự kiện hệ thống), `action` (`text` trên PostgreSQL / `String(100)` trên ORM), `entity_type` (`text` trên PostgreSQL / `String(100)` trên ORM), `entity_id` (`text` trên PostgreSQL / `String(100)` trên ORM), `old_value` (`JSONB`), `new_value` (`JSONB`), `reason` (`TEXT`), `ip_address` (`INET`), `user_agent` (`TEXT`), `created_at` (`TIMESTAMPTZ`).

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/audit-logs`: Vai trò `ADMIN`; query `page` (`>= 1`), `page_size` (`1..100`), `user_id` (`int`), `action` (`str`), `entity_type` (`str`), `from` (`YYYY-MM-DD`), `to` (`YYYY-MM-DD`); trả `200 OK` (`AuditLogPage`), `400 VALIDATION_ERROR`, `401 UNAUTHENTICATED`, `403 FORBIDDEN`.

### Thiết kế giao diện
- **Màn hình Nhật ký hoạt động (`/admin/audit-logs` — `AuditLogsPage.tsx`)**: Bố trí trong nhóm `Quản trị hệ thống` của `Sidebar` (chỉ `ADMIN`), gồm thanh lọc server (`action`, `entity_type`, `user_id`, `from`, `to`), thanh tìm nhanh cục bộ (`quickFilter`), bảng danh sách `PAGE_SIZE = 20`, phân trang `Trang trước`/`Trang sau` và Modal xem chi tiết JSON `old_value`/`new_value`.

### Tiêu chuẩn hoàn thành
- Toàn bộ `82` ca kiểm thử trong `backend/tests/test_us32_audit_log.py` đạt trạng thái `passed`.
- Đảm bảo lọc UTC đúng ngày, phân trang khớp `total`, ép kiểu `ip_address` sạch trên PostgreSQL và không có thao tác sửa/xóa bản ghi kiểm toán.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả và API tra cứu nhật ký thao tác `US-32`.

#### Nội dung mới
- Khởi tạo đặc tả nghiệp vụ `US-32` cùng router `backend/app/routers/audit_logs.py` cung cấp endpoint `GET /api/v1/audit-logs` phân quyền `ADMIN`.
- Thiết lập schema `AuditLogResponse`, `AuditLogPage` và bộ kiểm thử `test_us32_audit_log.py` (`1.034` dòng) bao phủ lọc, phân trang và kiểm soát truy cập bất biến WORM.

### v1.1

#### Nội dung cũ
- Giao diện trước đó mới là giao diện phác thảo cục bộ ban đầu chưa thuộc phạm vi tích hợp chính thức.
- Cột `AuditLog.ip_address` khai báo kiểu `String(50)` chưa tương thích kiểu `INET` của PostgreSQL và schema `AuditLogResponse` chưa chuyển đổi đối tượng `INET` sang chuỗi JSON.

#### Nội dung mới
- Thu hồi giao diện phác thảo cục bộ ban đầu ngoài phạm vi Sprint 1 để chuẩn bị lộ trình tích hợp màn hình chính thức kết nối API.
- Nâng cấp cột `AuditLog.ip_address` trong `models/user.py` sang `INET().with_variant(String(50), "sqlite")` và bổ sung validator `coerce_ip_to_str` trong `schemas/audit_log.py`.

### v1.2

#### Nội dung cũ
- Qua kiểm thử truy vấn khoảng thời gian, bộ lọc ngày `from` và `to` trong `audit_logs.py` tạo `datetime.combine` dạng naive không gắn `tzinfo=timezone.utc`, gây sai lệch múi giờ khi đối chiếu cột `timestamptz` (`BUG_BE_US_32_AUDIT_TZ_01`).

#### Nội dung mới
- Bổ sung `tzinfo=timezone.utc` cho `start_dt` và `end_dt` trong `backend/app/routers/audit_logs.py` nhằm bảo đảm truy vấn khoảng ngày theo chuẩn UTC.
- Chuẩn hóa gọi `sanitize_ip_address` khi ghi nhận địa chỉ IP vào bảng `audit_logs`.

### v1.3

#### Nội dung cũ
- Chưa có màn hình quản trị nhật ký thao tác kết nối API thực tế; trong quá trình tích hợp giao diện phát hiện `AuditLogsPage.tsx` gọi API trực tiếp mỗi khi gõ lọc, gợi ý `<datalist>` chứa mã hành động chưa khớp Backend (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`) và dashboard còn hiển thị nhãn trạng thái sao lưu bằng tiếng Anh (`BUG_FE_US_32_AUDIT_DEBOUNCE_04`).

#### Nội dung mới
- Xây dựng hoàn chỉnh màn hình `AuditLogsPage.tsx` (`/admin/audit-logs`) kết nối `GET /api/v1/audit-logs`, bổ sung debounce `300ms` cho các ô lọc văn bản, đồng bộ danh sách gợi ý `AUDIT_ACTION_OPTIONS`/`AUDIT_ENTITY_OPTIONS` và Việt hóa trạng thái sao lưu.
- Hoàn thiện rà soát đặc tả cuối Sprint, đồng bộ với `docs/openapi.yaml`, lược đồ CSDL `audit_logs` và bộ kiểm thử tích hợp (`82` ca đạt `passed`).
