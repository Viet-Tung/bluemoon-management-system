# Báo cáo kiểm thử Sprint 1

> **LƯU TRỮ LỊCH SỬ (ARCHIVE):** Báo cáo đóng băng theo mốc kết thúc từng Sprint (giữ nguyên số liệu thời điểm chạy). Xem kết quả hiện hành tại `docs/tests/ACCEPTANCE_TEST.md`, `docs/tests/RTM.md` và `docs/tests/details/`.

## Tester
QA Agent, Backend Developer, Team

## Phạm vi kiểm thử
Kiểm thử `12` User Story thuộc phạm vi Sprint 1 (`US-44`, `US-45`, `US-46`, `US-28`, `US-29`, `US-30`, `US-31`, `US-01`, `US-02`, `US-03`, `US-12`, `US-13`) theo kiến trúc kiểm thử 4 tầng chuẩn hóa (`CR-BE-07`):

- **Tier 1 (Unit Test / White-box BVA)**: `test_unit_validators_tariffs.py` (logic mật khẩu/D-08) và `test_advanced_testing_sprint1.py` (race condition, JWT `alg:none`, SQLi/XSS, giới hạn biên, bất biến `audit_logs`).
- **Tier 2 (Ma trận phân quyền 5 vai trò)**: `test_rbac_security_matrix.py` (tách ma trận RBAC tập trung cho `ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` & `401` khỏi các suite nghiệp vụ).
- **Tier 3A (API Functional / Feature Suites trên FastAPI — hỗ trợ chạy kép trên SQLite `:memory:` và Docker PostgreSQL 16 `--pg`)**:
  - Cụm Xác thực & Sao lưu (`test_us44_security.py`, `test_us45_system_backups.py`)
  - Cụm Tài khoản & Phân quyền (`test_us28_auth.py`, `test_us29_change_password.py`, `test_us30_users.py`, `test_us31_role_management.py`)
  - Cụm Căn hộ & Hộ gia đình (`test_us01_apartments_households.py`, `test_us02_household_management.py`, `test_us03_apartment_transfer.py`)
  - Cụm Danh mục Khoản thu (`test_us12_fee_catalog.py`, `test_us13_deactivate_fee.py`)
- **Tier 3B & Tier 4 (Tích hợp E2E liên module & Hệ thống thực trên PostgreSQL 16 + Uvicorn)**: Chuyển nhượng 1 bước & khóa tài khoản (`E2E-04`), khóa đăng nhập 5 lần (`SYS-03`), quy trình Backup/Restore PA B (`SYS-04`), kiểm tra lệch hợp đồng OpenAPI 2 chiều (`test_contract_drift.py`).

## Môi trường chạy
- **Hệ điều hành**: Windows (`cmd`/`PowerShell`) + Docker Engine `29.9.2` (`postgres:16`)
- **Backend Runtime**: Python `3.14.2`, FastAPI, SQLAlchemy, Pydantic, Pytest `9.2.0`
- **CSDL kiểm thử**:
  - **Tier 1–3 (`pytest -m "not system"` trên SQLite `:memory:` `StaticPool` & `pytest --pg -m "not system"` trên Docker `bluemoon-postgres` `postgres:16`)**: `conftest.py` nạp thuần DDL từ `database/01_schema.sql` (không dùng `create_all`) vào DB mẫu `bluemoon_test_tpl` và nhân bản `bluemoon_test_run` giữa từng test, bảo đảm trigger bất biến và ràng buộc PostgreSQL được kích hoạt thật.
  - **Tier 4 (`pytest -m system`)**: thực thi trực tiếp trên container `bluemoon-postgres` (`compose.yaml`, CSDL cô lập `bluemoon_sys_*`) nạp từ `database/01_schema.sql` kết hợp máy chủ `uvicorn` thật qua TCP socket và `httpx.Client`.

## Kết quả tổng quan
- **Các suite chức năng Sprint 1 (`12` tệp)**: `735 passed, 0 failed, 0 skipped` (`222 + 65 + 114 + 81 + 136 + 77 + 9 + 4 + 3 + 3 + 2 + 19`) — đã xác nhận `PASSED` **100% trên cả SQLite `:memory:` lẫn Docker PostgreSQL 16 (`--pg`)**.
- **Lỗi thực tế phát hiện & xử lý khi chạy thật trên PostgreSQL 16**:
  - `app/routers/auth.py` (`login`): tải trọng chứa byte NUL (`admin\x00test`) từng vượt qua SQLite nhưng gây `psycopg.DataError` (`HTTP 500`) trên PostgreSQL 16; đã chặn sớm trước truy vấn CSDL để trả `401 INVALID_CREDENTIALS`.
- **Bộ kiểm thử dùng chung toàn hệ thống (áp dụng chung cho Sprint 1–4)**:
  - Ma trận RBAC `test_rbac_security_matrix.py`: `267 passed` (cả SQLite & `--pg`)
  - Unit Test độc lập (`test_unit_*.py`): `67 passed` (cả SQLite & `--pg`)
  - Contract Drift 2 chiều `test_contract_drift.py`: `5 passed` (`132` operations khớp `docs/openapi.yaml`)
  - Tier 3 E2E (`test_integration_e2e_workflows.py`): `6 passed` (cả SQLite & `--pg`; gồm `E2E-01` đổi mật khẩu lần đầu và `E2E-04` chuyển nhượng/ngừng quản lý hộ)
  - Tier 4 PostgreSQL 16 + Uvicorn (`test_system_postgres_e2e.py -m system`): `4 passed` trên `bluemoon-postgres` (gồm `SYS-03` khóa tài khoản `423` & mở khóa; `SYS-04` sao lưu `pg_dump` `.partial`/`.dump`/`.sha256` & phục hồi `pg_restore` + đồng bộ `document_counters` PA B)
- **Kiểm tra Frontend**: Theo phạm vi phân tách quyền hạn trong `AGENTS.md`, `frontend/**` thuộc cụm Frontend; đợt nghiệm thu Backend hiện tại không can thiệp hay chạy toolchain Frontend.

## Danh sách kiểm thử

### TC-S1-01

#### Kịch bản kiểm thử
Chạy `test_us44_security.py` (`Tier 3A`) kiểm tra băm mật khẩu `bcrypt`, token JWT `HS256`, chống IDOR, kiểm soát quyền, độ mạnh mật khẩu và ghi `audit_logs` `ACCESS_DENIED`.

#### Kết quả thực tế
Thực thi trong bộ hồi quy `pytest -m "not system"`: `222` ca đạt `PASSED` (phần ma trận RBAC đa vai trò tách về `test_rbac_security_matrix.py` với `267` ca `PASSED`).

#### Trạng thái
Đạt

### TC-S1-02

#### Kịch bản kiểm thử
Chạy `test_us45_system_backups.py` (`Tier 3A`) và `SYS-04` (`Tier 4` trên PostgreSQL 16 + Uvicorn) kiểm tra `POST/GET /api/v1/system/backups`, `202 Accepted`, vòng đời `BackupJob` (`QUEUED` $\rightarrow$ `RUNNING` $\rightarrow$ `SUCCEEDED`), kiểm định `.sha256` + `pg_restore --list`, phục hồi DB độc lập `bluemoon_restored_*` và bảo toàn high-water mark `document_counters` (`AC-46.2`).

#### Kết quả thực tế
`test_us45_system_backups.py` đạt `65/65 PASSED`; `SYS-04` đạt `PASSED` trên container `postgres:16` và `uvicorn` thật.

#### Trạng thái
Đạt

### TC-S1-03

#### Kịch bản kiểm thử
Chạy `test_us28_auth.py` (`Tier 3A`) và `SYS-03` (`Tier 4`) kiểm tra đăng nhập, khóa tạm `423 ACCOUNT_LOCKED` sau 5 lần sai mật khẩu, chặn `403 ACCOUNT_DISABLED`, thu hồi JWT khi `/logout` và truy xuất `/auth/me`.

#### Kết quả thực tế
`test_us28_auth.py` đạt `114/114 PASSED`; `SYS-03` xác nhận `423 ACCOUNT_LOCKED` và mở khóa qua `/users/{id}/unlock` trên PostgreSQL 16 + Uvicorn thật đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-04

#### Kịch bản kiểm thử
Chạy `test_us29_change_password.py` (`Tier 3A`) và luồng onboarding cư dân tại `E2E-01` (`Tier 3B`) kiểm tra `POST /api/v1/auth/change-password`, mã lỗi `400 WRONG_OLD_PASSWORD`, chính sách mật khẩu mạnh và gỡ cờ `must_change_password`.

#### Kết quả thực tế
`test_us29_change_password.py` đạt `81/81 PASSED`; `E2E-01` đăng nhập lần đầu, chặn `403 PASSWORD_CHANGE_REQUIRED`, đổi mật khẩu và đăng nhập lại thành công (`PASSED`).

#### Trạng thái
Đạt

### TC-S1-05

#### Kịch bản kiểm thử
Chạy `test_us30_users.py` (`Tier 3A`) kiểm tra CRUD tài khoản nhân sự, chặn tạo `RESIDENT` qua `/users`, lọc/phân trang, `CANNOT_LOCK_SELF`, khóa/mở khóa và đặt lại mật khẩu tạm.

#### Kết quả thực tế
Thực thi `136` ca kiểm thử; `136/136` ca đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-06

#### Kịch bản kiểm thử
Chạy `test_us31_role_management.py` (`Tier 3A`) kiểm tra `GET /api/v1/roles`, `PUT /api/v1/users/{id}/role`, phân quyền 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), cấm tự đổi quyền chính mình và kiểm tra `403 PASSWORD_CHANGE_REQUIRED`.

#### Kết quả thực tế
Thực thi `77` ca kiểm thử; `77/77` ca đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-07

#### Kịch bản kiểm thử
Chạy `test_us01_apartments_households.py` (`Tier 3A`) và `E2E-02`..`E2E-06` (`Tier 3B`) kiểm tra phân tách căn hộ (`apartments`) và hộ gia đình (`households`, `apartment_occupancies`), quyền `BQT` và tự động sinh tài khoản `RESIDENT`.

#### Kết quả thực tế
`test_us01_apartments_households.py` đạt `9/9 PASSED`; luồng tạo căn hộ/hộ thuần API ở 5 kịch bản E2E đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-08

#### Kịch bản kiểm thử
Chạy `test_us02_household_management.py` (`Tier 3A`) và `E2E-04` (`Tier 3B`) kiểm tra cập nhật hộ, đổi chủ hộ `PUT /head`, ngừng quản lý hộ `POST /deactivate` (bắt buộc `confirm_with_debt` khi còn công nợ theo `AC-03.2`) và giữ lịch sử giao dịch không xóa cứng.

#### Kết quả thực tế
`test_us02_household_management.py` đạt `4/4 PASSED`; phần ngừng quản lý hộ có nợ trong `E2E-04` đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-09

#### Kịch bản kiểm thử
Chạy `test_us03_apartment_transfer.py` (`Tier 3A`), `E2E-04` (`Tier 3B`) và đua luồng chuyển nhượng `SYS-02` (`Tier 4`) kiểm tra chặn `409 DEBT_NOT_SETTLED` (cả nợ lẫn dư có), đóng đồng bộ `utility_subscriptions` + tài khoản cũ và khóa dòng `SELECT ... FOR UPDATE` khi 3 request transfer chạy song song.

#### Kết quả thực tế
`test_us03_apartment_transfer.py` đạt `3/3 PASSED`; `E2E-04` và `SYS-02 Race 3` (1/3 thắng `200`, 2/3 trả `409`) đều đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S1-10

#### Kịch bản kiểm thử
Chạy `test_us12_fee_catalog.py` (`Tier 3A`) kiểm tra tạo/sửa danh mục phí bắt buộc & phí thu hộ (`is_mandatory`, `is_pass_through`, `provider_id`), bắt buộc `vehicle_type` khi `PER_VEHICLE` và chống trùng mã `409 DUPLICATE_FEE_CODE`.

#### Kết quả thực tế
`test_us12_fee_catalog.py` đạt `3/3 PASSED`.

#### Trạng thái
Đạt

### TC-S1-11

#### Kịch bản kiểm thử
Chạy `test_us13_deactivate_fee.py` (`Tier 3A`) kiểm tra `POST /fee-types/{id}/deactivate` (No Hard Delete, cập nhật `status = INACTIVE`) và quyền `ACCOUNTANT`.

#### Kết quả thực tế
`test_us13_deactivate_fee.py` đạt `2/2 PASSED`.

#### Trạng thái
Đạt

### TC-S1-12

#### Kịch bản kiểm thử
Chạy `test_advanced_testing_sprint1.py` (`Tier 1/3`) và `test_contract_drift.py` đối chiếu toàn bộ `132` operations giữa FastAPI và `docs/openapi.yaml`.

#### Kết quả thực tế
`test_advanced_testing_sprint1.py` đạt `19/19 PASSED`; `test_contract_drift.py` đạt `5/5 PASSED`.

#### Trạng thái
Đạt
