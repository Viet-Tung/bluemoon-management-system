# Báo cáo lỗi Sprint 1 Đợt 1

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_31_PASSWORD_GUARD_01

#### Khái quát lỗi
Middleware phân quyền không chặn người dùng còn cờ `must_change_password = True` khi gọi các API quản trị sau lần đăng nhập đầu tiên.

#### Cách tái hiện
1. Tạo tài khoản nhân sự mới hoặc cấp lại mật khẩu tạm (`must_change_password = True`), đăng nhập lấy JWT token qua `POST /api/v1/auth/login`.
2. Dùng token đó gọi `GET /api/v1/roles` hoặc endpoint quản trị gắn `require_roles(...)` mà chưa gọi `POST /api/v1/auth/change-password`.
3. Thực tế hệ thống cho qua (hoặc chỉ kiểm tra role) thay vì trả `403 FORBIDDEN` với mã `PASSWORD_CHANGE_REQUIRED` và ghi `audit_logs`.

### BUG_BE_US_30_INT_PATH_02

#### Khái quát lỗi
Tham số ID trên URL của router tài khoản và danh mục khoản thu không ép kiểu số nguyên (`:int`), dễ khớp sai route hoặc trả lỗi không đồng nhất khi truyền chuỗi không phải số.

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN` hoặc `ACCOUNTANT`.
2. Gửi request tới `GET /api/v1/users/abc`, `PATCH /api/v1/users/abc`, `PUT /api/v1/users/abc/role`, `POST /api/v1/users/abc/lock` hoặc `GET /api/v1/fee-types/abc`, `PATCH /api/v1/fee-types/abc`, `POST /api/v1/fee-types/abc/deactivate`.
3. Quan sát kiểm tra tham số đường dẫn khi FastAPI định tuyến các URI động `{userId}` và `{id}` trước khi gắn `:int`.
