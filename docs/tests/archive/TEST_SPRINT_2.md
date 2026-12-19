# Báo cáo kiểm thử Sprint 2

> **LƯU TRỮ LỊCH SỬ (ARCHIVE):** Báo cáo đóng băng theo mốc kết thúc từng Sprint (giữ nguyên số liệu thời điểm chạy). Xem kết quả hiện hành tại `docs/tests/ACCEPTANCE_TEST.md`, `docs/tests/RTM.md` và `docs/tests/details/`.

## Tester
QA Agent, Backend Developer, Team

## Phạm vi kiểm thử
Kiểm thử `13` User Story thuộc phạm vi Sprint 2 (`US-14`, `US-15`, `US-16`, `US-32`, `US-05`, `US-06`, `US-04`, `US-36`, `US-37`, `US-38`, `US-17`, `US-47`, `US-23`) theo mô hình 4 tầng (`CR-BE-06`, `CR-BE-07`):

- **Tier 1 (Unit Test / White-box CFG / BVA)**:
  - `test_unit_billing_calculations.py` (`53` ca): kiểm chứng độc lập phép làm tròn VNĐ, phí theo m2, phí gửi xe, tiện ích bậc thang, cấn trừ credit và trạng thái quá hạn.
  - `test_unit_validators_tariffs.py` (`7` ca): kiểm chứng quy tắc CCCD `D-08` (dưới 14 tuổi), chuẩn hóa chuỗi tiếng Việt tìm kiếm và biểu giá lũy tiến (`tier_order`, `from_qty`, `to_qty`).
- **Tier 2 (Ma trận RBAC 5 vai trò)**: `test_rbac_security_matrix.py` (`267` ca) kiểm tra phân quyền toàn bộ endpoint Sprint 2 (tách rõ quyền `BQT` quản lý cư dân/xe & duyệt miễn giảm vs `ACCOUNTANT` cấu hình biểu giá/kỳ thu/tạo đề xuất miễn giảm).
- **Tier 3A (API Suites Sprint 2 chạy kép trên SQLite `:memory:` và Docker PostgreSQL 16 `--pg`)**:
  - Cụm Nhật ký (`test_us32_audit_log.py`)
  - Cụm Đơn giá & Miễn giảm (`test_us14_fee_rates.py`, `test_us15_fee_exemptions.py`)
  - Cụm Import, Nhân khẩu & Tìm kiếm (`test_us04_import_excel.py`, `test_us05_residents.py`, `test_us23_omnibox_search.py`)
  - Cụm Phương tiện, Tiện ích & Kỳ thu (`test_us36_vehicles.py`, `test_us37_parking_fee.py`, `test_us38_utility_readings.py`, `test_us17_billing_engine.py`, `test_us47_invoices.py`)
- **Tier 3B & Tier 4 (Tích hợp E2E & Hệ thống PostgreSQL 16 + Uvicorn)**: `E2E-01`, `E2E-02`, `E2E-03` và `SYS-01` kiểm tra partial unique index `ux_residents_cccd` & `ux_vehicles_plate_active`, cột `GENERATED ALWAYS AS (consumption)`, `JSONB` `tier_breakdown`, trigger kênh thu hộ `check_fee_channel()`, trigger `snapshot_utility_bill()` và tính bất biến `trg_audit_logs_immutable`.

## Môi trường chạy
- **Hệ điều hành**: Windows + Docker Engine `29.9.2` (`postgres:16`)
- **Backend Runtime**: Python `3.14.2`, FastAPI, SQLAlchemy, Pydantic, Pytest `9.2.0`
- **CSDL kiểm thử**:
  - Suite hợp nhất hỗ trợ chạy kép `pytest -m "not system"` (SQLite `:memory:` với `_reset_database_state`) và `pytest --pg -m "not system"` trên Docker `bluemoon-postgres` (`postgres:16` nạp trực tiếp từ `database/01_schema.sql`), **khắc phục triệt để xung đột session cũ từng khiến `test_us23_omnibox_search.py` thất bại khi chạy gộp sau `test_us05_residents.py`**, đồng thời kích hoạt kiểm chứng thực tế partial index, `GENERATED ALWAYS AS` và benchmark 1.000 hộ / 5.000 nhân khẩu trên PostgreSQL 16.
  - `pytest -m system` chạy thực tế trên container `bluemoon-postgres` (`database/01_schema.sql`) + `uvicorn` HTTP server.

## Kết quả tổng quan
- **Các suite chức năng Sprint 2 (`11` tệp)**: `347 passed, 0 failed, 0 skipped` (`82 + 29 + 32 + 29 + 34 + 9 + 38 + 31 + 4 + 30 + 29`) — **xác nhận `PASSED` toàn bộ khi chạy gộp trọn bộ `1.511` ca trên cả SQLite (`-m "not system"`) lẫn Docker PostgreSQL 16 (`--pg -m "not system"`)**.
- **Lỗi thực tế phát hiện & xử lý trong quá trình kiểm thử**:
  - `app/models/fee.py`, `app/models/billing.py`, `app/models/utility.py`: bổ sung `none_as_null=True` cho cột `JSON`/`JSONB` (`tier_rates`, `tier_breakdown`) để ngăn SQLAlchemy bind chuỗi `'null'` vi phạm `chk_fee_rates_price_or_tiers`.
  - `app/routers/utilities.py` & `app/routers/fee_exemptions.py`: bổ sung `with_for_update(of=<Model>)` để loại bỏ lỗi PostgreSQL `FeatureNotSupported: FOR UPDATE cannot be applied to the nullable side of an outer join` trên các ORM model có `lazy="joined"`.
- **Kiểm tra tĩnh Frontend**: Không thuộc phạm vi chỉnh sửa/chạy lệnh trong đợt nghiệm thu Backend theo ranh giới `AGENTS.md`.

## Danh sách kiểm thử

### TC-S2-01

#### Kịch bản kiểm thử
Chạy `test_us32_audit_log.py` (`Tier 3A`) và `SYS-01` (`Tier 4`) kiểm tra `GET /api/v1/audit-logs`, bộ lọc thời gian `UTC`, phân trang `AuditLogPage`, và chứng minh trigger PostgreSQL `trg_audit_logs_immutable` chặn `UPDATE`/`DELETE` trực tiếp ở tầng CSDL.

#### Kết quả thực tế
`test_us32_audit_log.py` đạt `82/82 PASSED`; `SYS-01` xác minh `psycopg.errors.RaiseException` khi sửa/xóa `audit_logs` trên PostgreSQL 16 đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-02

#### Kịch bản kiểm thử
Chạy `test_us14_fee_rates.py` (`Tier 3A`) kiểm tra đơn giá đồng giá & bậc thang `tier_rates` (`from_qty`, `to_qty`, `tier_order`), tự động khép `effective_to`, chống chồng lấn `409 RATE_OVERLAP`, giá âm/`bool` và `AuditLog`.

#### Kết quả thực tế
Thực thi `29` ca kiểm thử; `29/29` ca đạt `PASSED` (đã xác nhận sửa lỗi `none_as_null=True` trên `FeeRate.tier_rates`).

#### Trạng thái
Đạt

### TC-S2-03

#### Kịch bản kiểm thử
Chạy `test_us15_fee_exemptions.py` (`Tier 3A`) kiểm tra tách nhiệm vụ SoD (`ACCOUNTANT` tạo miễn giảm `PENDING` bắt buộc `decision_no`, `BQT` gọi `/approve` và `/revoke`), chống chồng lấn `EXEMPTION_OVERLAP` và kiểm tra trường `total_exempted_amount` theo `billing_period_id` (`AC-16.1`).

#### Kết quả thực tế
Thực thi `32` ca kiểm thử; `32/32` ca đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-04

#### Kịch bản kiểm thử
Chạy `test_us04_import_excel.py` (`Tier 3A`) và `E2E-01` (`Tier 3B`) kiểm tra `POST /import/excel/preview` & `/import/excel` mẫu `.xlsx` (`DOC-01`), rollback nguyên tử `422 IMPORT_FAILED` và luồng sử dụng tài khoản cư dân sinh tự động để đăng nhập & đổi mật khẩu.

#### Kết quả thực tế
`test_us04_import_excel.py` đạt `29/29 PASSED`; luồng import thật trong `E2E-01` đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-05

#### Kịch bản kiểm thử
Chạy `test_us05_residents.py` (`Tier 3A`) và `SYS-01` (`Tier 4`) kiểm tra `US-05`/`US-06`, quy tắc CCCD `D-08`, duy nhất chủ hộ, chống xóa mềm chủ hộ `409 CANNOT_DELETE_HEAD` và partial unique index `ux_residents_cccd` trên PostgreSQL 16.

#### Kết quả thực tế
`test_us05_residents.py` đạt `34/34 PASSED`; `SYS-01` trùng CCCD trả `409 DUPLICATE_CCCD` đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-06

#### Kịch bản kiểm thử
Chạy `test_us23_omnibox_search.py` (`Tier 3A`) và `E2E-01` (`Tier 3B`) kiểm tra `GET /api/v1/search` tiếng Việt không dấu, biển số xe và cơ chế cách ly thực thể theo vai trò `NFR-011` (`ACCOUNTANT` bị ẩn `RESIDENT`/`VEHICLE`).

#### Kết quả thực tế
`test_us23_omnibox_search.py` đạt `9/9 PASSED` ngay khi chạy gộp chung toàn bộ 37 tệp SQLite (đã hết hoàn toàn lỗi trùng session trước đây).

#### Trạng thái
Đạt

### TC-S2-07

#### Kịch bản kiểm thử
Chạy `test_us36_vehicles.py` (`Tier 3A`) và `SYS-01` (`Tier 4`) kiểm tra đăng ký nhiều `BICYCLE` không biển số (`AC-36.3`), chuẩn hóa biển số `MOTORBIKE`/`CAR`, hủy đăng ký `/unregister` và tái đăng ký cùng biển số trên PostgreSQL partial unique index `ux_vehicles_plate_active`.

#### Kết quả thực tế
`test_us36_vehicles.py` đạt `38/38 PASSED`; `SYS-01` tái sử dụng biển số sau `INACTIVE` trên PostgreSQL 16 đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-08

#### Kịch bản kiểm thử
Chạy `test_us37_parking_fee.py` (`Tier 3A`) kiểm tra tổng hợp phương tiện `ACTIVE` theo loại xe, đơn giá `PER_VEHICLE`, bỏ qua xe `INACTIVE` và miễn giảm phí gửi xe khi sinh hóa đơn.

#### Kết quả thực tế
Thực thi `31` ca kiểm thử; `31/31` ca đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-09

#### Kịch bản kiểm thử
Chạy `test_us38_utility_readings.py` (`Tier 3A`), `E2E-03` (`Tier 3B`) và `SYS-01` (`Tier 4`) kiểm tra trọn vẹn luồng thu hộ tách biệt (`CR-BE-06`): biểu giá bậc thang, `GENERATED ALWAYS` `consumption`, gói cước `/utility-subscriptions`, `/utility-bills/generate`, thu hộ `TH` + `Idempotency-Key` + `PDF`, và trigger PG `snapshot_utility_bill()` + `check_fee_channel()`.

#### Kết quả thực tế
`test_us38_utility_readings.py` đạt `4/4 PASSED`; `E2E-03` và `SYS-01` trên PostgreSQL 16 đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-10

#### Kịch bản kiểm thử
Chạy `test_us17_billing_engine.py` (`Tier 3A`), `E2E-02` & `E2E-03` (`Tier 3B`) kiểm tra kỳ thu `due_date NOT NULL`, trạng thái `UNPAID`/`OVERDUE`, tự động cấn trừ `HouseholdCreditLedger`, và **loại trừ 100% khoản thu hộ `is_pass_through=True`** khỏi hóa đơn bắt buộc (`CR-BE-06`).

#### Kết quả thực tế
`test_us17_billing_engine.py` đạt `30/30 PASSED`; `E2E-02` (2 kỳ liên tiếp + cấn trừ credit) & `E2E-03` (tách kênh thu hộ) đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S2-11

#### Kịch bản kiểm thử
Chạy `test_us47_invoices.py` (`Tier 3A`) kiểm tra danh sách & chi tiết giấy báo nộp phí, xuất giấy báo đơn lẻ `DOC-01` PDF (`GET /invoices/{id}/notice`) và xuất hàng loạt `GET /billing-periods/{id}/notices?format=xlsx`.

#### Kết quả thực tế
`test_us47_invoices.py` đạt `29/29 PASSED`.

#### Trạng thái
Đạt

### TC-S2-12

#### Kịch bản kiểm thử
Chạy `test_unit_billing_calculations.py`, `test_unit_validators_tariffs.py` (`Tier 1`) và `test_contract_drift.py` đối chiếu cặp route/method FastAPI với `docs/openapi.yaml`.

#### Kết quả thực tế
`test_unit_billing_calculations.py` đạt `53/53 PASSED`; `test_unit_validators_tariffs.py` đạt `7/7 PASSED`; `test_contract_drift.py` đạt `5/5 PASSED`.

#### Trạng thái
Đạt
