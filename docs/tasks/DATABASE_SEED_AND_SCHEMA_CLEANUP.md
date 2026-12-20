# Phiếu đề nghị đồng bộ Schema & Dữ liệu mẫu Database (`database/`, `backend/sql/`)

> **Lưu tạm thời (phiếu đề nghị gửi Database & API Contract Specialist — TV5):** lưu trữ vào `archived/` sau khi PR phía Database hoàn tất.

- **Phạm vi:** `database/01_schema.sql`, `database/migrations/**`, `backend/sql/seed_demo_data.sql`, `backend/sql/seed_sprint1_test.sql`.
- **Mục tiêu:** Đóng dứt điểm `2` ràng buộc `UNIQUE` tồn đọng của Release `v1.0` và xử lý các điểm dữ liệu "giả / chỉ có vỏ / lệch chuẩn" trong `seed_demo_data.sql` để dữ liệu demo khớp thực tế vận hành của Backend & Frontend.

---

## Phần 1. Ràng buộc Schema tồn đọng (điều kiện đóng Release `v1.0`)

Tham chiếu [BUG_SPRINT_4_ROUND_2.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_2.md) và [ACCEPTANCE_TEST.md](../tests/ACCEPTANCE_TEST.md):

| STT | Mã lỗi | Bảng / Cột | Yêu cầu chỉnh sửa trong `database/01_schema.sql` & migration |
| :-: | :--- | :--- | :--- |
| **1** | `BUG_BE_US_41_DONATION_IDEMPOTENCY_OPTIONAL_02` | `donations.idempotency_key` | Bổ sung cột `idempotency_key TEXT UNIQUE` trên bảng `donations` (tương tự `payments` và `utility_payments`) để Backend chuyển từ quét `AuditLog.new_value` sang ràng buộc nguyên tử ở tầng DB. |
| **2** | `BUG_BE_US_39_DUPLICATE_PROVIDER_MISSING_06` | `service_providers.name` | Bổ sung unique index không phân biệt hoa thường `CREATE UNIQUE INDEX uq_service_providers_name_lower ON service_providers (lower(btrim(name)))` chống race đa worker. |

---

## Phần 2. Đề nghị cải thiện dữ liệu thử nghiệm trong `seed_demo_data.sql` *(không xếp vào lỗi phần mềm)*

Kết quả kiểm toán trực tiếp trên `bluemoon_db` sau khi nạp `01_schema.sql` + `seed_demo_data.sql`:

| STT | Mức | Bảng / Hạng mục | Hiện trạng phát hiện | Đề xuất chỉnh sửa |
| :-: | :-: | :--- | :--- | :--- |
| **1** | **Nghiêm trọng** | `backup_jobs` (`4` dòng) | Cả `4/4` bản ghi seed trỏ tới `/backups/bluemoon_2026*.sql.gz` **không tồn tại trên đĩa** (`exists_on_disk = False`), không có file `.sha256`. Khi `ADMIN` bấm **Phục hồi** trên UI sẽ lỗi ngay. | **Gỡ `4` dòng `backup_jobs` giả** khỏi `seed_demo_data.sql` (để bảng trống cho `ADMIN` bấm sao lưu tạo file thật trên đĩa, hoặc chỉ seed trạng thái không gây nhầm với bản sao lưu phục hồi được). |
| **2** | **Nghiêm trọng** | `users` ↔ `households` | Có **`94` hộ `ACTIVE`** nhưng chỉ **`6/94` hộ (`6.4%`)** có tài khoản `RESIDENT` trong `users`. **`88/94` hộ còn lại** (gồm cả hộ kịch bản `H-A0502-01` đang có hóa đơn nợ) không thể đăng nhập Portal, trái với quy tắc `AC-01.2` / `D-12` (mỗi hộ có 1 tài khoản `RESIDENT`). | Sinh đủ tài khoản `RESIDENT` tương ứng cho các hộ `ACTIVE` (hoặc thu gọn quy mô demo về đúng tập hộ có đầy đủ dữ liệu nghiệp vụ thay vì thêm `76` hộ vỏ ở Mục 18). |
| **3** | **Cao** | `audit_logs` (`10` dòng) | Seed dùng `entity_type` kiểu PascalCase (`User`, `TempAbsence`, `TempResidence`, `FeeExemption`, `BillingPeriod`, `Payment`), `action` viết tắt (`CREATE_TEMP_ABS`, `CREATE_TEMP_RES`, `CREATE_BILLING`) và `entity_id = NULL`. Không khớp `UPPER_SNAKE_CASE` của Backend & bộ lọc `AuditLogsPage.tsx` → lọc trên UI không ra kết quả. | Chuẩn hóa `entity_type` (`USER`, `TEMPORARY_ABSENCE`, `TEMPORARY_RESIDENCE`, `FEE_EXEMPTION`, `BILLING_PERIOD`, `PAYMENT`), `action` (`LOGIN`, `CREATE_TEMPORARY_ABSENCE`, `CREATE_TEMPORARY_STAY`, `CREATE_EXEMPTION`, `CREATE_BILLING_PERIOD`, `CREATE_PAYMENT`) và điền `entity_id` thật. |
| **4** | **Cao** | `billing_periods` ↔ `invoices` | Kỳ 09/2026 (`CLOSED`) chỉ có `1/94` hộ có hóa đơn; kỳ 10/2026 (`OPEN`) chỉ có `5/94` hộ có hóa đơn (`89/94` hộ không có hóa đơn nào), làm lệch tổng phải thu/công nợ trên Dashboard & Báo cáo. | Phát hành hóa đơn đồng bộ hơn cho tập hộ `ACTIVE` trong kỳ `OPEN` (tối thiểu đủ cho toàn bộ tập hộ kịch bản chính). |
| **5** | **Trung bình** | `6` bảng trống (`0` dòng) | `provider_settlements` (`0` dòng dù đã có `3` `utility_payments` = `1.335.000 đ`), `profile_change_requests` (`0`), `residency_events` (`0`), `utility_subscriptions` (`0`), `household_credit_ledger` (`0`), `backup_policies` (`0`). | Bổ sung `1–2` bản ghi mẫu thật cho `provider_settlements`, `profile_change_requests`, `residency_events`, `utility_subscriptions`, `household_credit_ledger` để các màn hình tương ứng có dữ liệu kiểm thử ngay khi mở. |
| **6** | **Thấp** | Username `admin_bqt` | Tài khoản `ADMIN` mẫu trong `seed_demo_data.sql` và `seed_sprint1_test.sql` vẫn mang tên **`admin_bqt`** (tàn dư vai trò gộp `ADMIN/BQT` cũ). | Đổi thành **`admin_01`** để đồng nhất với `bqt_01`, `ketoan_01`, `thuquy_01` *(lưu ý báo Backend đồng bộ `test_e2e_5_roles_playwright.py`, `test_ipc_multiworker.py`, `locustfile.py` ngay khi merge)*. |

---

## Điều kiện nghiệm thu (DoD)
- Chạy xanh toàn bộ script kiểm định PostgreSQL (`database/tests/test_postgres.sh`, `test_demo_seed.sql`, `test_database_constraints.sql`).
- Chạy lặp lại `seed_demo_data.sql` 2 lần liên tiếp đảm bảo idempotent (không đổi nội dung bảng).
- Mở PR riêng (base `develop`) và gắn tag Backend để đồng bộ test khi đổi `admin_bqt` / thêm cột `donations.idempotency_key`.
