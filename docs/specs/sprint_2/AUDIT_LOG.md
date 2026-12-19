# Đặc tả cụm Nhật ký Thao tác

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhật ký Thao tác (`US-32`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026`), cung cấp màn hình và API tra cứu, lọc đa tiêu chí lịch sử kiểm toán bất biến `audit_logs` phục vụ quản trị kỹ thuật (`ADMIN`) điều tra khi có sai lệch dữ liệu hoặc tranh chấp tài chính.

- `US-32`: Truy xuất và lọc nhật ký kiểm toán (`GET /api/v1/audit-logs`) theo người thực hiện (`user_id`), mã hành động (`action`), loại thực thể (`entity_type`) và khoảng thời gian (`from` - `to`); hiển thị chi tiết thời gian, người dùng (`user_id`, `username`, `user_full_name`), hành động, đối tượng, dữ liệu cũ $\rightarrow$ mới (`old_value`, `new_value`), lý do, địa chỉ IP và `user_agent` trên màn hình `/admin/audit-logs`.

### Kiến trúc áp dụng
- **WORM Append-Only Storage (`NFR-004`)**: Tầng PostgreSQL ([01_schema.sql](../../../database/01_schema.sql)) gắn trigger bất biến chặn toàn bộ lệnh `UPDATE`, `DELETE` và `TRUNCATE` trên bảng `audit_logs`, bảo đảm mọi dữ liệu đã ghi không thể chỉnh sửa hoặc xóa.
- **Read-Only Audit Query Layer (`Ma trận R23`, `D-11`)**: Endpoint `GET /api/v1/audit-logs` tách riêng cho vai trò **`ADMIN`** (Quản trị kỹ thuật); `BQT`, `ACCOUNTANT`, `TREASURER` và `RESIDENT` bị chặn với `403 FORBIDDEN` + ghi nhận sự kiện `ACCESS_DENIED`.
- **PostgreSQL `INET` Coercion & Debounced Filtering**: Kiểu cột `INET` chuẩn hóa địa chỉ IP (kèm validator tuần tự hóa sang chuỗi JSON an toàn); tầng giao diện dùng debounce `300ms`, đồng bộ bộ lọc với phân trang `PAGE_SIZE = 20` và hiển thị đối chiếu JSON `old_value`/`new_value`.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, SQLAlchemy ORM (`AuditLog`, nối `User` lấy `username`/`user_full_name`), Pydantic (`AuditLog`, `AuditLogPage`, `PageMeta`).
- **Database**: PostgreSQL 15+ (`audit_logs` với cột `ip_address INET`, `old_value`/`new_value JSONB`, trigger WORM).
- **Frontend**: React, TypeScript, màn hình Nhật ký hoạt động (`/admin/audit-logs` — `AuditLogsPage`).

### Danh sách User Story

#### US-32

##### Mô tả nhu cầu
Quản trị kỹ thuật (`ADMIN`) cần xem và lọc lịch sử các thao tác nhạy cảm trên toàn hệ thống (tạo/khóa/đổi vai trò tài khoản, thay đổi hộ/nhân khẩu/phương tiện, cấu hình khoản thu/đơn giá/miễn giảm, tạo/chốt kỳ thu, ghi nhận/hủy thu tiền & quỹ, duyệt đề nghị cư dân, sao lưu/phục hồi...) để điều tra khi có sai lệch dữ liệu hoặc tranh chấp tài chính.

##### Tiêu chí nghiệm thu
- `AC-32.1`: `GET /api/v1/audit-logs` (`ADMIN`) hiển thị và trả đầy đủ thời gian (`created_at`), người dùng (`user_id`, `username`, `user_full_name`), hành động (`action`), đối tượng (`entity_type`, `entity_id`), giá trị cũ $\rightarrow$ mới (`old_value`, `new_value`), lý do (`reason`), IP và `user_agent`; cho phép lọc theo khoảng ngày (`from`, `to`), người dùng (`user_id`), hành động (`action`) và đối tượng (`entity_type`).
- `AC-32.2`: Dữ liệu nhật ký đã ghi không thể chỉnh sửa hoặc xóa bởi bất kỳ vai trò nào kể cả `ADMIN` (không cung cấp UI/endpoint `POST`/`PUT`/`PATCH`/`DELETE` và bảo vệ WORM tại CSDL).
- Chỉ tài khoản `ADMIN` đã hoàn tất đổi mật khẩu lần đầu được truy xuất `GET /api/v1/audit-logs`; `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` nhận `403 FORBIDDEN` kèm ghi nhận nhật ký bảo mật (`ACCESS_DENIED`).

### Đặc tả Use Case

#### UC-32

##### Tác nhân
Quản trị kỹ thuật (`ADMIN`).

##### Luồng xử lý chính
1. Quản trị kỹ thuật (`ADMIN`) truy cập tuyến đường `/admin/audit-logs` (bảo vệ bởi `ProtectedRoute` và `RoleRoute(['ADMIN'])`).
2. Giao diện gửi `GET /api/v1/audit-logs?page=1&page_size=20` thông qua `ApiClient`.
3. `ADMIN` có thể lọc theo mã hành động (`action`), loại thực thể (`entity_type`), `user_id`, khoảng ngày `from` - `to`, hoặc tìm nhanh cục bộ trên trang hiện tại.
4. Khi nhập các ô lọc văn bản, giao diện chờ `300ms` debounce, đặt lại `page = 1` và truy vấn lại `GET /api/v1/audit-logs`.
5. Backend kiểm tra `from <= to` (nếu sai trả `400 VALIDATION_ERROR`), áp dụng bộ lọc UTC (`00:00:00+00:00` đến `23:59:59.999999+00:00`), nối thông tin người thao tác (`username`, `user_full_name`), sắp xếp `created_at DESC, id DESC` và trả về `AuditLogPage`.
6. `ADMIN` chọn một dòng nhật ký để mở hộp thoại chi tiết so sánh JSON `old_value`, `new_value`, `reason`, `ip_address` và `user_agent`.

##### Ngoại lệ
- Truyền `from > to` $\rightarrow$ `400 VALIDATION_ERROR` với chi tiết trường `from`.
- Vai trò khác `ADMIN` (`BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) hoặc còn `must_change_password = True` $\rightarrow$ `403 FORBIDDEN` hoặc `403 PASSWORD_CHANGE_REQUIRED` kèm `AuditLog (ACCESS_DENIED)`.
- Gửi yêu cầu `POST`/`PUT`/`PATCH`/`DELETE` tới `/api/v1/audit-logs` $\rightarrow$ HTTP `405 Method Not Allowed`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN mo man hinh AuditLogsPage] --> B[Nhap bo loc action entity user from to]
    B --> C[Debounce 300ms va reset page ve 1]
    C --> D[ApiClient gui GET api v1 audit-logs]
    D --> E{from lon hon to}
    E -- Co --> F[Tra 400 VALIDATION_ERROR]
    E -- Khong --> G[Truy van AuditLog + User UTC desc va phan trang]
    G --> H[Hien thi bang va Modal JSON old_value new_value]
```

### Dữ liệu xử lý
- **`audit_logs`**: `id` (`BIGINT PK`), `user_id` (`FK -> users.id`, nullable cho sự kiện hệ thống; nạp kèm `username`, `user_full_name`), `action`, `entity_type`, `entity_id`, `old_value` (`JSONB`), `new_value` (`JSONB`), `reason` (`TEXT`), `ip_address` (`INET`), `user_agent` (`TEXT`), `created_at` (`TIMESTAMPTZ`).

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/audit-logs` (`ADMIN`): Query `page` (`>= 1`), `page_size` (`1..100`), `user_id` (`int`), `action` (`str`), `entity_type` (`str`), `from` (`YYYY-MM-DD`), `to` (`YYYY-MM-DD`) $\rightarrow$ `200 OK` (`AuditLogPage` gồm `items: AuditLog[]` có `username`, `user_full_name` và `PageMeta`), `400 VALIDATION_ERROR`, `401 UNAUTHENTICATED`, `403 FORBIDDEN`.

### Thiết kế giao diện
- **Màn hình Nhật ký hoạt động (`/admin/audit-logs` — `AuditLogsPage`)**: Bố trí trong nhóm *Quản trị hệ thống* của `Sidebar` (chỉ hiển thị cho `ADMIN`), gồm thanh lọc server (`action`, `entity_type`, `user_id`, `from`, `to`), thanh tìm nhanh cục bộ trên trang hiện tại, bảng danh sách `PAGE_SIZE = 20` hiển thị thời gian, người thao tác (`username` / `user_full_name`), hành động, đối tượng, lý do tóm tắt, IP và Modal đối chiếu JSON `old_value`/`new_value`.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-32.1`, `AC-32.2`, `NFR-004` qua unit tests và integration tests PostgreSQL 15+ (kiểm chứng WORM trigger, truy vấn khoảng ngày UTC và ép kiểu `ip_address INET`).
- `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` bị chặn `403 FORBIDDEN`; khớp 100% schema `AuditLog` trong [openapi.yaml](../../openapi.yaml).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Chưa có đặc tả và API tra cứu nhật ký thao tác `US-32`. | Khởi tạo đặc tả nghiệp vụ `US-32` cùng router `backend/app/routers/audit_logs.py` cung cấp endpoint `GET /api/v1/audit-logs` phân quyền `ADMIN`. | `US-32` |
| Nhật ký kiểm toán | — | Thiết lập schema `AuditLogResponse`, `AuditLogPage` và bộ kiểm thử `test_us32_audit_log.py` (`1.034` dòng) bao phủ lọc, phân trang và kiểm soát truy cập bất biến WORM. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Giao diện trước đó mới là giao diện phác thảo cục bộ ban đầu chưa thuộc phạm vi tích hợp chính thức. | Thu hồi giao diện phác thảo cục bộ ban đầu ngoài phạm vi Sprint 1 để chuẩn bị lộ trình tích hợp màn hình chính thức kết nối API. | Đồng bộ theo phiên bản |
| Nhật ký kiểm toán | Cột `AuditLog.ip_address` khai báo kiểu `String(50)` chưa tương thích kiểu `INET` của PostgreSQL và schema `AuditLogResponse` chưa chuyển đổi đối tượng `INET` sang chuỗi JSON. | Nâng cấp cột `AuditLog.ip_address` trong `models/user.py` sang `INET().with_variant(String(50), "sqlite")` và bổ sung validator `coerce_ip_to_str` trong `schemas/audit_log.py`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nhật ký kiểm toán | Qua kiểm thử truy vấn khoảng thời gian, bộ lọc ngày `from` và `to` trong `audit_logs.py` tạo `datetime.combine` dạng naive không gắn `tzinfo=timezone.utc`, gây sai lệch múi giờ khi đối chiếu cột `timestamptz` (`BUG_BE_US_32_AUDIT_TZ_01`). | Bổ sung `tzinfo=timezone.utc` cho `start_dt` và `end_dt` trong `backend/app/routers/audit_logs.py` nhằm bảo đảm truy vấn khoảng ngày theo chuẩn UTC. | `BUG_BE_US_32_AUDIT_TZ_01` |
| Nhật ký kiểm toán | — | Chuẩn hóa gọi `sanitize_ip_address` khi ghi nhận địa chỉ IP vào bảng `audit_logs`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sao lưu / Phục hồi | Chưa có màn hình quản trị nhật ký thao tác kết nối API thực tế; trong quá trình tích hợp giao diện phát hiện `AuditLogsPage.tsx` gọi API trực tiếp mỗi khi gõ lọc, gợi ý `<datalist>` chứa mã hành động chưa khớp Backend (`CREATE_HOUSEHOLD`, `CLOSE_PERIOD`) và dashboard còn hiển thị nhãn trạng thái sao lưu bằng tiếng Anh (`BUG_FE_US_32_AUDIT_DEBOUNCE_04`). | Xây dựng màn hình `AuditLogsPage.tsx` (`/admin/audit-logs`) kết nối `GET /api/v1/audit-logs`, bổ sung debounce `300ms` cho các ô lọc văn bản, đồng bộ danh sách gợi ý `AUDIT_ACTION_OPTIONS`/`AUDIT_ENTITY_OPTIONS` và Việt hóa trạng thái sao lưu. | `BUG_FE_US_32_AUDIT_DEBOUNCE_04` |
| Nhật ký kiểm toán | — | Cập nhật rà soát đặc tả cuối Sprint, đồng bộ với `docs/openapi.yaml`, lược đồ CSDL `audit_logs` và bộ kiểm thử tích hợp (`82` ca đạt `passed`). | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tham chiếu tài liệu | Đặc tả `v1.3` gọi nhầm `ADMIN` là `Ban Quản Trị (ADMIN)`, bỏ sót `BQT` trong nhóm vai trò bị `403 FORBIDDEN`, thiếu trường `username` và `user_full_name` trên `AuditLog`, còn tham chiếu tệp `API_CONTRACT.md`, chi tiết phiên bản công nghệ cụ thể và tên test file/số lượng ca kiểm thử trong thân đặc tả. | Đồng bộ chuẩn 4 SSOT (`CR-BE-01`, `CR-FE-01`): đổi danh xưng vai trò về **Quản trị kỹ thuật (`ADMIN`)** tách khỏi `BQT` (`D-11`, `T-10`), bổ sung chặn `BQT` (`403 FORBIDDEN`), bổ sung đủ `username`/`user_full_name` theo schema `AuditLog`, gán đủ `AC-32.1` & `AC-32.2` (`NFR-004`), gỡ liên kết `API_CONTRACT.md` và chuẩn hóa văn phong Spec-First. | `CR-BE-01`, `CR-FE-01`, `AC-32.1`, `AC-32.2`, `NFR-004` |
