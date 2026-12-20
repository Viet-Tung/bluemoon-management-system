# Báo cáo lỗi Sprint 1 Đợt 4

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_28_TOKEN_REVOKE_01

#### Khái quát lỗi
Sau khi gọi `POST /api/v1/auth/logout`, JWT token cũ vẫn tiếp tục gọi được các endpoint được bảo vệ do chưa có cơ chế thu hồi token.

#### Cách tái hiện
1. Đăng nhập lấy JWT access token.
2. Gọi `POST /api/v1/auth/logout` kèm header `Authorization: Bearer <token>` nhận `204 No Content`.
3. Dùng lại chính `<token>` đó gọi `GET /api/v1/auth/me`: hệ thống vẫn trả `200 OK` thay vì `401 UNAUTHENTICATED`.

### BUG_BE_US_44_TESTCLIENT_INET_02

#### Khái quát lỗi
Ghi `AuditLog` lấy thẳng `request.client.host` (như chuỗi `'testclient'` hoặc giá trị không phải IP) khiến PostgreSQL từ chối khi chèn vào cột kiểu `INET`.

#### Cách tái hiện
1. Chạy API phát sinh bản ghi `AuditLog` qua `TestClient` hoặc proxy có `request.client.host` không phải địa chỉ IPv4/IPv6 hợp lệ trên PostgreSQL.
2. Hệ thống lỗi kiểu dữ liệu `INET` khi thực hiện commit vào bảng `audit_logs`.

### BUG_BE_US_30_SELF_LOCK_PATCH_03

#### Khái quát lỗi
Quản trị viên có thể tự vô hiệu hóa tài khoản của chính mình qua `PATCH /api/v1/users/{userId}` với `is_active = false`, và hàm `create_user` chưa bắt `IntegrityError` đồng thời.

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN` có `id = X`.
2. Gửi `PATCH /api/v1/users/{X}` với `{"is_active": false}`: hệ thống cho phép tự khóa mà không trả `409 CANNOT_LOCK_SELF` và không ghi `AuditLog`.
3. Gửi song song 2 request `POST /api/v1/users` trùng `username`: request thứ 2 văng lỗi 500 thay vì `409 DUPLICATE_USERNAME`.

### BUG_BE_US_01_APARTMENT_DEBT_CHECK_04

#### Khái quát lỗi
Hàm `check_household_has_debt` kiểm tra sai tên trạng thái hóa đơn (`PARTIALLY_PAID`/`OVERDUE` thay vì `PARTIAL`), tạo hộ mới gán cứng `Role(id=4)` và thiếu bắt `IntegrityError` cho căn hộ/hộ trùng.

#### Cách tái hiện
1. Hộ có hóa đơn trạng thái `PARTIAL`, gọi `POST /api/v1/households/{id}/deactivate` hoặc `transfer`: hàm kiểm tra nợ bỏ sót nếu chỉ dựa vào `status`.
2. Chạy trên PostgreSQL có bảng `roles` dùng `GENERATED ALWAYS AS IDENTITY`: nhánh tạo fallback `Role(id=4, ...)` bị lỗi chèn `IDENTITY`.
3. Gửi đồng thời 2 request `POST /api/v1/apartments` hoặc `POST /api/v1/households` trùng mã: lỗi `IntegrityError` không được chuyển sang `409`.

### BUG_BE_US_12_PROVIDER_VALIDATION_05

#### Khái quát lỗi
Endpoint tạo/sửa khoản thu `fee_types` chưa kiểm tra `provider_id` tồn tại trong `service_providers` và thiếu bắt `IntegrityError` khi trùng mã `fee_types.code`.

#### Cách tái hiện
1. Gửi `POST /api/v1/fee-types` hoặc `PATCH /api/v1/fee-types/{id}` với `provider_id = 999999` không tồn tại (hoặc gửi đồng thời 2 request `POST /api/v1/fee-types` trùng `code`).
2. Hệ thống văng lỗi khóa ngoại DB / trùng khóa (`500`) thay vì trả `400 VALIDATION_ERROR` (hoặc `409 DUPLICATE_FEE_CODE`).
