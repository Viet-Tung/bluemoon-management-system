# Báo cáo lỗi Sprint 1 Đợt 2

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_44_ENV_AUTOLOAD_01

#### Khái quát lỗi
Cấu hình backend không tự động nạp tệp `.env` ở thư mục gốc và mặc định dùng hostname `localhost` thay vì `127.0.0.1`, gây lệch kết nối PostgreSQL Docker.

#### Cách tái hiện
1. Khởi tạo container PostgreSQL qua `compose.yaml` và khai báo `DATABASE_URL` trong `.env` tại gốc dự án.
2. Chạy `uvicorn` trực tiếp trong `backend/` mà chưa export biến môi trường thủ công ra shell.
3. Ứng dụng rơi về giá trị mặc định chưa đọc `.env` gốc (`localhost`), làm kết nối CSDL và cấu hình môi trường bị sai lệch.

### BUG_BE_US_44_INET_TYPE_02

#### Khái quát lỗi
Cột `ip_address` trong mô hình ORM `AuditLog` khai báo kiểu `String(50)` thay vì kiểu `INET` của PostgreSQL nên không khớp lược đồ `01_schema.sql`.

#### Cách tái hiện
1. Kết nối ứng dụng FastAPI với PostgreSQL Docker đã chạy `database/01_schema.sql` (`ip_address inet`).
2. Thực hiện thao tác ghi `audit_logs` (VD: tạo khoản thu, khóa user, truy cập bị từ chối) với giá trị IP dạng chuỗi.
3. Kiểu dữ liệu tầng ORM lệch với cột `INET` trong PostgreSQL khi ánh xạ `AuditLog`.

### BUG_BE_US_45_PG_DUMP_03

#### Khái quát lỗi
Endpoint sao lưu thủ công `POST /api/v1/system/backups` chỉ tạo bản ghi `QUEUED` trong DB mà chưa kích hoạt tiến trình `pg_dump` chạy nền tạo tệp `.dump` thực tế trên PostgreSQL.

#### Cách tái hiện
1. Đăng nhập tài khoản `ADMIN` khi backend đang kết nối PostgreSQL thật.
2. Gửi `POST /api/v1/system/backups`.
3. Kiểm tra trạng thái job và thư mục sao lưu `BACKUP_DIR`: job không tự chạy nền bằng `BackgroundTasks` và không sinh tệp `.dump` bằng `pg_dump`.
