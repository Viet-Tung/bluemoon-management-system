# Báo cáo lỗi Sprint 2 Đợt 1

## Tester

## Người nhận
Backend Developer

## Danh sách lỗi

### BUG_BE_US_32_AUDIT_TZ_01

#### Khái quát lỗi
Bộ lọc khoảng thời gian `from` và `to` tại `GET /api/v1/audit-logs` khởi tạo `datetime.combine(...)` dạng naive không gắn múi giờ UTC, dễ sai lệch biên ngày hoặc xung đột kiểu `timestamptz` khi truy vấn PostgreSQL.

#### Cách tái hiện
1. Gọi `GET /api/v1/audit-logs?from=2026-11-20&to=2026-11-24` bằng JWT tài khoản `ADMIN` đối với các bản ghi `audit_logs` lưu thời điểm `created_at` có múi giờ `UTC`.
2. Quan sát truy vấn SQLAlchemy trong `backend/app/routers/audit_logs.py`: `datetime.combine(from_date, time.min)` và `datetime.combine(to_date, time.max)` thiếu `tzinfo=timezone.utc`.
3. Kiểm tra các bản ghi tạo vào đầu/cuối ngày theo UTC trong cơ sở dữ liệu có múi giờ.

### BUG_BE_US_04_IMPORT_IP_INET_02

#### Khái quát lỗi
Các router nghiệp vụ Sprint 2 lưu trực tiếp chuỗi thô `request.client.host` (như `'testclient'` hoặc chuỗi ngoài chuẩn IPv4/IPv6) vào cột `audit_logs.ip_address` kiểu PostgreSQL `INET`, gây lỗi ghi nhận `AuditLog`.

#### Cách tái hiện
1. Thực thi kịch bản gọi API qua test client hoặc proxy không truyền IP chuẩn tại `POST /api/v1/import/excel`, `POST /api/v1/households/{id}/residents`, `POST /api/v1/fee-types`, `POST /api/v1/fee-exemptions`, `POST /api/v1/vehicles` và `POST /api/v1/billing-periods`.
2. Quan sát giá trị truyền vào `AuditLog(ip_address=...)` chưa đi qua bộ lọc `sanitize_ip_address(...)`.
3. Khi kết nối PostgreSQL thật với cột `audit_logs.ip_address` kiểu `INET`, thao tác `INSERT` phát sinh lỗi ép kiểu dữ liệu.
