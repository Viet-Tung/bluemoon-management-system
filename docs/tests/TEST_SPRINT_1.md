# Báo cáo kiểm thử Sprint 1

## Tester
QA Agent, Backend Developer

## Phạm vi kiểm thử
Kiểm thử toàn diện 12 User Story thuộc phạm vi Sprint 1 (`US-44`, `US-45`, `US-46`, `US-28`, `US-29`, `US-30`, `US-31`, `US-01`, `US-02`, `US-03`, `US-12`, `US-13`), kiểm thử đối chiếu hợp đồng OpenAPI (`docs/openapi.yaml`) và kiểm tra kiểu tĩnh mã nguồn Frontend TypeScript:

- Cụm Xác thực Bảo mật (`AUTH_SECURITY`: `test_us44_security.py`, `test_us45_system_backups.py`)
- Cụm Tài khoản Phân quyền (`USER_RBAC`: `test_us28_auth.py`, `test_us29_change_password.py`, `test_us30_users.py`, `test_us31_role_management.py`)
- Cụm Căn hộ Hộ gia đình (`APARTMENTS_HOUSEHOLDS`: `test_us01_apartments_households.py`, `test_us02_household_management.py`, `test_us03_apartment_transfer.py`)
- Cụm Danh mục Khoản thu (`FEE_CATALOG`: `test_us12_fee_catalog.py`, `test_us13_deactivate_fee.py`)
- Bộ kiểm thử nâng cao đồng thời ACID bảo mật (`test_advanced_testing_sprint1.py`), kiểm tra lệch hợp đồng API (`test_contract_drift.py`), kiểm tra biên dịch tĩnh TypeScript (`npx tsc --noEmit`) và lint Frontend (`oxlint`).

## Môi trường chạy
- **Hệ điều hành**: Windows
- **Backend Runtime**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6, Pydantic 2.14.2, Pytest 9.2.0
- **CSDL kiểm thử**: Toàn bộ `1.189` ca kiểm thử tự động `pytest` (`1.187` Sprint 1 + `2` contract drift) thực thi 100% trên SQLite `:memory:` (`StaticPool` theo `backend/tests/conftest.py`). Các cơ chế đặc thù PostgreSQL (`execute_pg_backup_job` + `pg_dump`, cột `INET`, ràng buộc `EXCLUDE USING gist '[)'`, `GENERATED ALWAYS AS IDENTITY`) không chạy tự động trong suite SQLite mà được kiểm chứng bằng kiểm thử tích hợp thủ công trên PostgreSQL 16 (`compose.yaml`, các commit `5fd8b3c`, `f88ab52`, `908061d`).
- **Frontend Toolchain**: TypeScript ~7.0.2, React 19.3.1, Vite `8.3.8` (`package.json` khai báo `^8.3.6`), `npx tsc --noEmit` và `oxlint` (`npm run lint`).

## Kết quả tổng quan
- **Kiểm thử tự động Backend Sprint 1 (`12` suite)**: `1.187` ca kiểm thử đạt `passed` (`1187 passed, 2 warnings`, 0 thất bại, 0 bỏ qua; chạy trên SQLite `:memory:`).
- **Kiểm tra lệch hợp đồng OpenAPI (`test_contract_drift.py`)**: `2` ca kiểm thử đạt `passed` (`2 passed, 1 warning`, đối chiếu cặp route và method).
- **Kiểm tra kiểu tĩnh & Lint Frontend**: `npx tsc --noEmit` thoát với mã `0` (0 lỗi TypeScript); `npm run lint` (`oxlint`) hoàn tất với `0 errors, 43 warnings` trên 36 tệp (`frontend/src/`).
- **Quản lý lỗi phát hiện**: Toàn bộ các lỗi phát sinh trong quá trình phát triển và tích hợp PostgreSQL/Frontend đã được ghi nhận tách riêng thành 6 đợt (`BUG_SPRINT_1_ROUND_1..6.md`) và xử lý dứt điểm trước lần chạy nghiệm thu cuối cùng.

## Danh sách kiểm thử

### TC-S1-01

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us44_security.py` kiểm tra băm mật khẩu `bcrypt`, token JWT `HS256`, chống IDOR trả `404`, kiểm soát `require_roles`, chính sách độ mạnh mật khẩu và ghi `audit_logs` `ACCESS_DENIED`.

#### Kết quả thực tế
Thu thập và thực thi `238` ca kiểm thử; tất cả `238` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-02

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us45_system_backups.py` kiểm tra phân quyền `ADMIN` trên `POST/GET /api/v1/system/backups`, trạng thái `202 Accepted`, vòng đời `BackupJob` (`QUEUED` $\rightarrow$ `RUNNING` $\rightarrow$ `SUCCEEDED`/`FAILED`) và phân trang lịch sử.

#### Kết quả thực tế
Thu thập và thực thi `65` ca kiểm thử; tất cả `65` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-03

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us28_auth.py` kiểm tra luồng đăng nhập, khóa tạm `423 ACCOUNT_LOCKED` sau 5 lần sai, chặn `403 ACCOUNT_DISABLED`, thông điệp thống nhất chống dò quét username, thu hồi JWT sau `/logout` và truy xuất `/auth/me`.

#### Kết quả thực tế
Thu thập và thực thi `114` ca kiểm thử; tất cả `114` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-04

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us29_change_password.py` kiểm tra `POST /api/v1/auth/change-password`, kiểm tra mật khẩu cũ (`WRONG_OLD_PASSWORD`), ràng buộc độ mạnh mật khẩu mới và gỡ cờ `must_change_password`.

#### Kết quả thực tế
Thu thập và thực thi `81` ca kiểm thử; tất cả `81` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-05

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us30_users.py` kiểm tra CRUD tài khoản nhân sự, chặn tạo `RESIDENT` qua `/users`, bộ lọc/phân trang, cấm tự khóa `CANNOT_LOCK_SELF`, khóa/mở khóa, đặt lại mật khẩu tạm và converter `:int`.

#### Kết quả thực tế
Thu thập và thực thi `136` ca kiểm thử; tất cả `136` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-06

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us31_role_management.py` kiểm tra `GET /api/v1/roles`, `PUT /api/v1/users/{userId}/role`, cấm tự đổi quyền chính mình, cấm trộn nhân sự với `RESIDENT`, hiệu lực đổi quyền tức thì (`AC-31.1`) và chặn tài khoản còn `must_change_password = True` (`403 PASSWORD_CHANGE_REQUIRED`).

#### Kết quả thực tế
Thu thập và thực thi `77` ca kiểm thử; tất cả `77` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-07

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us01_apartments_households.py` kiểm tra khai báo và cập nhật căn hộ, phân tách với hộ gia đình, kiểm tra occupancy trống khi gán hộ mới và tự động sinh tài khoản `RESIDENT`.

#### Kết quả thực tế
Thu thập và thực thi `122` ca kiểm thử; tất cả `122` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-08

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us02_household_management.py` kiểm tra cập nhật thông tin hộ, đổi chủ hộ (`PUT /head`), ngừng quản lý hộ không xóa cứng (`POST /deactivate`), khóa tài khoản/xe liên đới và chặn khi hộ còn công nợ (`DEBT_NOT_SETTLED` gồm `PARTIAL`).

#### Kết quả thực tế
Thu thập và thực thi `102` ca kiểm thử; tất cả `102` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-09

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us03_apartment_transfer.py` kiểm tra điều kiện chuyển nhượng (`HOUSEHOLD_HAS_NO_APARTMENT`, `DEBT_NOT_SETTLED`, `APARTMENT_OCCUPIED`), đóng/mở occupancy từ `effective_date` và chuyển nhượng cùng ngày.

#### Kết quả thực tế
Thu thập và thực thi `84` ca kiểm thử; tất cả `84` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-10

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us12_fee_catalog.py` kiểm tra danh mục khoản thu bắt buộc, lọc `status`/`fee_group`, bắt buộc `vehicle_type` khi `PER_VEHICLE`, kiểm tra `provider_id`, gỡ liên kết `provider_id: null` qua `PATCH` và chống trùng mã `DUPLICATE_FEE_CODE`.

#### Kết quả thực tế
Thu thập và thực thi `79` ca kiểm thử; tất cả `79` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-11

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us13_deactivate_fee.py` kiểm tra ngừng áp dụng khoản thu (`POST /fee-types/{id}/deactivate`), No Hard Delete (`status = INACTIVE`), tính idempotent và quyền `ADMIN`/`ACCOUNTANT`.

#### Kết quả thực tế
Thu thập và thực thi `70` ca kiểm thử; tất cả `70` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-12

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_advanced_testing_sprint1.py` kiểm tra đồng thời đa luồng (race condition tạo trùng/sai mật khẩu/chuyển nhượng), rollback ACID, tấn công giả mạo JWT (`alg:none`), SQLi/XSS, giới hạn biên và tính bất biến `audit_logs`.

#### Kết quả thực tế
Thu thập và thực thi `19` ca kiểm thử; tất cả `19` ca vượt qua.

#### Trạng thái
Đạt

### TC-S1-13

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_contract_drift.py`, `npx tsc --noEmit` và `npm run lint` (`oxlint`) đối chiếu cặp route/method FastAPI với `docs/openapi.yaml` và kiểm tra tĩnh toàn bộ giao diện React TypeScript.

#### Kết quả thực tế
`test_contract_drift.py` đạt `2 passed, 1 warning`; `npx tsc --noEmit` thoát với mã `0`; `oxlint` đạt `0 errors, 43 warnings` trên `36` tệp Frontend.

#### Trạng thái
Đạt
