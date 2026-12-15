# Báo cáo kiểm thử Sprint 2

## Tester
QA Agent, Backend Developer

## Phạm vi kiểm thử
Kiểm thử toàn diện `13` User Story thuộc phạm vi Sprint 2 (`US-14`, `US-15`, `US-16`, `US-32`, `US-05`, `US-06`, `US-04`, `US-36`, `US-37`, `US-38`, `US-17`, `US-47`, `US-23`), kiểm thử đối chiếu hợp đồng OpenAPI (`docs/openapi.yaml`) và rà soát 5 cụm giao diện Frontend Sprint 2:

- Cụm Nhật ký Thao tác (`AUDIT_LOG`: `test_us32_audit_log.py`)
- Cụm Đơn giá và Miễn giảm (`FEE_RATES_EXEMPTIONS`: `test_us14_fee_rates.py`, `test_us15_fee_exemptions.py`)
- Cụm Nhân khẩu và Tìm kiếm (`RESIDENTS_SEARCH`: `test_us04_import_excel.py`, `test_us05_residents.py`, `test_us23_omnibox_search.py`)
- Cụm Phương tiện và Tiện ích (`VEHICLES_UTILITIES`: `test_us36_vehicles.py`, `test_us37_parking_fee.py`, `test_us38_utility_readings.py`)
- Cụm Động cơ Tính phí và Giấy báo (`BILLING_ENGINE`: `test_us17_billing_engine.py`, `test_us47_invoices.py`)

## Môi trường chạy
- **Hệ điều hành**: Windows
- **Backend Runtime**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6, Pydantic 2.14.2, Pytest 9.2.0
- **CSDL kiểm thử**: Toàn bộ `414` ca kiểm thử tự động `pytest` trong 11 suite Sprint 2 (`+ 2` ca `test_contract_drift.py`) chạy 100% trên SQLite `:memory:` (`StaticPool` theo `backend/tests/conftest.py`). Các ràng buộc đặc thù PostgreSQL (`INET`, `EXCLUDE USING gist` trên `fee_rates`, `ux_residents_one_head`, `ux_vehicles_plate_active` trong `01_schema.sql` / `uq_vehicles_active_plate` trên ORM, `Computed` trên `utility_readings.consumption`) được kiểm chứng bổ sung thông qua rà soát schema/tích hợp PostgreSQL 16 (những bất cập được tách vào `BUG_SPRINT_2_ROUND_1..3.md`).
- **Frontend Toolchain**: React 19.3.1, TypeScript ~7.0.2, Vite `^8.3.6`, kiểm tra tĩnh `npx tsc --noEmit` và `oxlint` (`npm run lint`) trên toàn dự án ở bước nghiệm thu cuối.

## Kết quả tổng quan
- **Kiểm thử tự động Backend Sprint 2 (`11` suite)**: Chạy riêng lẻ từng suite trong 11 tệp kiểm thử Sprint 2 đạt tổng `414` ca `passed` (`82 + 29 + 43 + 27 + 34 + 28 + 52 + 31 + 30 + 30 + 28`, `0` thất bại, `0` bỏ qua). Khi chạy gộp cả 11 tệp trong một tiến trình `pytest` dùng chung DB SQLite `:memory:` (`StaticPool` ở `conftest.py`), kết quả là `413 passed, 1 failed` (`test_us23_omnibox_search.py::test_search_by_resident_name` bị trùng tên `"Nguyễn Văn An"` từ `test_us05_residents.py` chưa cô lập session).
- **Kiểm tra lệch hợp đồng OpenAPI (`test_contract_drift.py`)**: `2` ca đạt `passed` (`2 passed, 1 warning`) đối chiếu tồn tại route + method; lưu ý mức chi tiết response/status code tại router có một số mã `404`/`409` chưa liệt kê hết trong `docs/openapi.yaml` (`fee-exemptions`, `vehicles`, `utility-readings`).
- **Kiểm tra kiểu tĩnh & Lint Frontend**: `npx tsc --noEmit` thoát với mã `0` (`0` lỗi TypeScript); `npm run lint` (`oxlint`) đạt `0 errors, 43 warnings` trên `36` tệp (`frontend/src/`).
- **Quản lý lỗi phát hiện**: Toàn bộ các lỗi phát sinh trong quá trình chạy tích hợp PostgreSQL, tính phí, nhân khẩu và giao diện Omnibox/Audit đã được ghi nhận tách thành 4 đợt (`BUG_SPRINT_2_ROUND_1..4.md`) và xử lý hoàn chỉnh trước lần chạy nghiệm thu trên mã nguồn `HEAD`.

## Danh sách kiểm thử

### TC-S2-01

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us32_audit_log.py` kiểm tra phân quyền `ADMIN` trên `GET /api/v1/audit-logs`, bộ lọc `user_id`/`action`/`entity_type`/`from`/`to` chuẩn `UTC`, lỗi `400 VALIDATION_ERROR` khi `from > to`, phân trang `AuditLogPage` và tính bất biến không hỗ trợ chỉnh sửa/xóa.

#### Kết quả thực tế
Thu thập và thực thi `82` ca kiểm thử; tất cả `82` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-02

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us14_fee_rates.py` kiểm tra lịch sử đơn giá, tự động khép `effective_to` của đơn giá cũ trước khi chèn giá mới, chặn chồng lấn `409 RATE_OVERLAP`, kiểm tra giá âm/`bool` và ghi `AuditLog (CREATE_FEE_RATE)`.

#### Kết quả thực tế
Thu thập và thực thi `29` ca kiểm thử; tất cả `29` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-03

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us15_fee_exemptions.py` kiểm tra `US-15` và `US-16`: tạo miễn giảm `PERCENT`/`AMOUNT`, chặn khoản thu `INACTIVE`, chặn vượt đơn giá `PER_HOUSEHOLD`, chống chồng lấn `409 EXEMPTION_OVERLAP`, gán `approved_by` từ JWT, lọc phân trang và thu hồi `409 ALREADY_REVOKED`.

#### Kết quả thực tế
Thu thập và thực thi `43` ca kiểm thử; tất cả `43` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-04

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us04_import_excel.py` kiểm tra upload tệp `.xlsx` (`DOC-01`), chặn sai định dạng/quá `10MB`/thiếu cột bắt buộc, phát hiện sai dữ liệu từng dòng và xung đột DB, đảm bảo rollback nguyên tử ACID `422 IMPORT_FAILED` hoặc tạo đồng bộ căn hộ/hộ/tài khoản cư dân/nhân khẩu/`AuditLog (IMPORT_EXCEL)`.

#### Kết quả thực tế
Thu thập và thực thi `27` ca kiểm thử; tất cả `27` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-05

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us05_residents.py` kiểm tra `US-05` và `US-06`: thêm/sửa nhân khẩu, miễn CCCD dưới 14 tuổi, nới khóa khi sửa non-CCCD cho cư dân qua tuổi 14, duy nhất chủ hộ `THUONG_TRU`/`TAM_VANG`, chống trùng CCCD, lọc `include_deleted` chỉ cho `ADMIN` và chặn xóa mềm chủ hộ `409 CANNOT_DELETE_HEAD` (tham số `reason` tùy chọn được xác thực ở router, bộ `TestDeleteResident` hiện gửi `DELETE` không truyền `reason`).

#### Kết quả thực tế
Thu thập và thực thi `34` ca kiểm thử; tất cả `34` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-06

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us23_omnibox_search.py` kiểm tra `GET /api/v1/search` trên `HOUSEHOLD`, `APARTMENT`, `RESIDENT`, `VEHICLE`, thoát ký tự wildcard, tìm biển số xe (`29A-888.88`, `30F-111.11` gồm xe `INACTIVE`), xếp hạng độ liên quan và phân quyền `ADMIN`/`ACCOUNTANT`/`TREASURER` (lưu ý `search.py` có chuẩn hóa `' '`/`'-'`/`. '` nhưng suite chưa có test case bỏ dấu phân cách; khi chạy gộp sau `test_us05_residents.py` trên cùng SQLite session bị 1 fail ở `test_search_by_resident_name` do dữ liệu `"Nguyễn Văn An"` chưa cô lập).

#### Kết quả thực tế
Chạy riêng `test_us23_omnibox_search.py` đạt `28 passed` (`1 failed` ở `test_search_by_resident_name` khi chạy gộp sau `test_us05_residents.py` trên cùng SQLite `:memory:` session).

#### Trạng thái
Đạt (chạy tách suite)

### TC-S2-07

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us36_vehicles.py` kiểm tra đăng ký/cập nhật/hủy đăng ký phương tiện, chuẩn hóa biển số tránh trùng `409 DUPLICATE_PLATE`, chặn hủy lặp `409 ALREADY_INACTIVE` và ngày hủy nhỏ hơn ngày đăng ký.

#### Kết quả thực tế
Thu thập và thực thi `52` ca kiểm thử; tất cả `52` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-08

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us37_parking_fee.py` kiểm tra tổng hợp xe `ACTIVE` theo loại `MOTORBIKE`/`CAR`/`BICYCLE`, nhân đúng đơn giá `PER_VEHICLE`, bỏ qua xe đã hủy `INACTIVE` và áp dụng miễn giảm gửi xe khi lập hóa đơn.

#### Kết quả thực tế
Thu thập và thực thi `31` ca kiểm thử; tất cả `31` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-09

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us38_utility_readings.py` kiểm tra tạo/lọc/cập nhật chỉ số điện/nước (`PER_INDEX`), tự tra `FeeRate` kỳ, DB tự tính `consumption`, chặn `409 DUPLICATE_READING` và `409 PERIOD_CLOSED` (nhánh `METERED` và `409 PERIOD_HAS_PAYMENTS` được bảo vệ tại `billing.py` nhưng chưa có ca test riêng trong suite này).

#### Kết quả thực tế
Thu thập và thực thi `30` ca kiểm thử; tất cả `30` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-10

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us17_billing_engine.py` kiểm tra tạo kỳ thu, chạy lại idempotent, tính `PER_M2`, `PER_HOUSEHOLD`, `PER_VEHICLE` + miễn giảm, cộng `previous_debt`, khẳng định `credit_applied == 0`, chốt kỳ `CLOSED` và ghi `AuditLog` (nhánh chu kỳ `QUARTERLY`/`YEARLY`, `PER_PERSON` và đối trừ `HouseholdCreditLedger` được cài đặt ở `billing.py` nhưng chưa có ca test riêng trong suite này).

#### Kết quả thực tế
Thu thập và thực thi `30` ca kiểm thử; tất cả `30` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-11

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us47_invoices.py` kiểm tra truy vấn danh sách giấy báo nộp phí (`billing_period_id`, `household_id`, `status`) và chi tiết `InvoiceDetail` kèm từng dòng `InvoiceItem` với đơn giá, miễn giảm, nợ cũ và số dư có.

#### Kết quả thực tế
Thu thập và thực thi `28` ca kiểm thử; tất cả `28` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S2-12

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_contract_drift.py`, `npx tsc --noEmit` và `npm run lint` (`oxlint`) kiểm tra khớp route/method FastAPI với `docs/openapi.yaml` và biên dịch tĩnh mã nguồn Frontend.

#### Kết quả thực tế
`test_contract_drift.py` đạt `2 passed, 1 warning`; `npx tsc --noEmit` thoát mã `0`; `oxlint` đạt `0 errors, 43 warnings` trên `36` tệp (`frontend/src/`).

#### Trạng thái
Đạt
