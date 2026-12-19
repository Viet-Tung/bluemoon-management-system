# Báo cáo kiểm thử Sprint 4

> **LƯU TRỮ LỊCH SỬ (ARCHIVE):** Báo cáo đóng băng theo mốc kết thúc từng Sprint (giữ nguyên số liệu thời điểm chạy). Xem kết quả hiện hành tại `docs/tests/ACCEPTANCE_TEST.md`, `docs/tests/RTM.md` và `docs/tests/details/`.

## Tester
QA Agent, Backend Developer, Team

## Phạm vi kiểm thử
Hoàn thiện kiểm thử cho Sprint 4 (`US-11`, `US-24`, `US-25`, `US-26`, `US-27`, `US-33`, `US-34`, `US-35`, `US-42`, `US-43`) và tổng hợp kiểm chứng toàn hệ thống theo kiến trúc 4 tầng (`CR-BE-07`):

- **Tier 1 — Unit / White-box Tests (`4` tệp, `67` ca)**: Kiểm tra cô lập thuật toán & hàm thuần túy (`test_unit_billing_calculations.py`, `test_unit_credit_allocation.py`, `test_unit_receipt_pdf.py`, `test_unit_validators_tariffs.py`).
- **Tier 2 — RBAC Security Matrix & Contract Drift (`2` tệp, `272` ca)**:
  - `test_rbac_security_matrix.py` (`267` ca): kiểm tra chéo 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) + `401`.
  - `test_contract_drift.py` (`5` ca): đối chiếu 2 chiều toàn bộ `132` operations giữa FastAPI và `docs/openapi.yaml`.
- **Tier 3A — Sprint 4 Feature Business Suite (`test_us11_24_27_35_42_43_reports_portal.py`, `6` ca)**: Kiểm thử chuyên sâu Dashboard `BQT` vs `ACCOUNTANT` (`NFR-011`), báo cáo tổng thu 3 luồng tách biệt (`JSON`/`XLSX`/`PDF`), cơ cấu nhân khẩu học 4 nhóm tuổi, báo cáo Công an `DOC-03`, quyết toán quỹ tự nguyện Phường/MTTQ, báo cáo công nợ `OVERDUE`, Cổng cư dân mở rộng (upload minh chứng, hóa đơn, thu hộ, đóng góp) và chống IDOR `403 FORBIDDEN`.
- **Tier 3B — Cross-Module End-to-End Integration (`test_integration_e2e_workflows.py`, `6` luồng SIT)**: `E2E-01`..`E2E-06` chạy thuần qua API từ `/auth/login`, kiểm chứng kết hợp nhiều vai trò, đối chiếu số liệu Excel parse bằng `openpyxl`, PDF, `AuditLog` và `HouseholdCreditLedger`.
- **Tier 4 — True Black-Box System Tests trên Docker PostgreSQL 16 + Live Uvicorn (`test_system_postgres_e2e.py`, `@pytest.mark.system`, `4` luồng hệ thống) + Kiểm thử CSDL `database/tests/test_postgres.sh`**: Chạy không qua `TestClient`, không override `get_db`, dùng `database/01_schema.sql` gốc, `uvicorn` qua TCP, `httpx.Client`, `ThreadPoolExecutor` và `pg_dump`/`pg_restore` PA B.

## Môi trường chạy
- **Hệ điều hành**: Windows + Docker Engine `29.9.2` (`postgres:16`) + Git Bash
- **Backend Runtime**: Python `3.14.2`, FastAPI, SQLAlchemy, Pydantic, Pytest `9.2.0`, `httpx`, `psycopg`, `openpyxl`
- **CSDL kiểm thử**:
  - `pytest -c backend\pytest.ini backend\tests -m "not system"`: chạy toàn bộ `37` tệp Tier 1–3 trên SQLite `:memory:` cô lập transaction (`conftest.py`).
  - `pytest -c backend\pytest.ini backend\tests --pg -m "not system"`: chạy toàn bộ `37` tệp Tier 1–3 trực tiếp trên container Docker `bluemoon-postgres` (`postgres:16`, nạp thuần DDL từ `database/01_schema.sql` qua DB mẫu `bluemoon_test_tpl` và nhân bản `bluemoon_test_run` giữa từng test).
  - `pytest -c backend\pytest.ini backend\tests -m system`: thực thi trực tiếp trên container `bluemoon-postgres` (`compose.yaml`, CSDL cô lập `bluemoon_sys_*` nạp `database/01_schema.sql`) cùng tiến trình `uvicorn app.main:app` độc lập.
  - `database/tests/test_postgres.sh`: thực thi kiểm thử migration, dữ liệu tải 5.000 nhân khẩu / 1.000 hóa đơn, `pgbench` `1.000` giao dịch và `backup_restore.sh` PA B (chuẩn hóa LF khi truyền vào container trên Windows; ghi nhận tệp `.sh` checkout dạng CRLF cần `.gitattributes` phía nhánh DB).

## Kết quả tổng quan
- **Bộ Tier 1–3 trên SQLite `:memory:` (`pytest -m "not system"`)**: **`1.511 passed, 0 failed, 0 skipped`** (`122,04s`, `4` test `@pytest.mark.system` tách riêng bằng marker).
- **Bộ Tier 1–3 trên Docker `bluemoon-postgres` (`pytest --pg -m "not system"`)**: **`1.511 passed, 0 failed, 0 skipped`** (`263,71s` — kiểm chứng thực tế `100%` toàn bộ trigger/constraint PostgreSQL 16 trên `37` tệp suite).
- **Bộ Tier 4 Hệ thống Docker `bluemoon-postgres` + Uvicorn (`pytest -m system`)**: **`4 passed, 0 failed, 0 skipped`** (`13,58s`).
- **Tổng hợp toàn Backend (`38` tệp kiểm thử)**: **`1.515 passed, 0 failed`** trên PostgreSQL `16` thực tế (`735` Sprint 1 + `347` Sprint 2 + `78` Sprint 3 + `6` Sprint 4 + `67` Unit + `267` RBAC Matrix + `5` Contract Drift + `6` E2E SIT + `4` System PG16+Uvicorn).
- **Kiểm thử CSDL (`database/tests/test_postgres.sh` chuẩn hóa LF trong container)**: `PostgreSQL tests passed` (`pgbench` `1.000/1.000` giao dịch, `TPS = 12.843,40`, `Peak latency = 17,357 ms`, `0` lỗi; `backup_restore.sh` PA B giữ nguyên `{"RECEIPT": 102, "DONATION": 108, "UTILITY_RECEIPT": 103}`).

## Danh sách kiểm thử

### TC-S4-01

#### Kịch bản kiểm thử
Chạy `test_us11_24_27_35_42_43_reports_portal.py` kiểm tra toàn bộ cụm `Sprint 4`: `GET /dashboard` (`US-43` phân tách chế độ `BQT` vs `ACCOUNTANT`), `GET /reports/revenue` (`US-24/25/26` 3 luồng tách biệt + `JSON`/`XLSX`/`PDF`), `GET /reports/demographics` (`US-27`), `GET /reports/residency` (`US-11` mẫu `DOC-03`), `GET /reports/donation-settlements` (`US-42`), `GET /reports/debt` (`overdue_only`), Cổng cư dân mở rộng (`US-33/34/35`) và IDOR `403 FORBIDDEN`.

#### Kết quả thực tế
Thực thi `6` ca kiểm thử tích hợp Sprint 4; `6/6` ca đạt `PASSED` (đã parse nội dung file `XLSX` bằng `openpyxl` và xác nhận header `%PDF-`).

#### Trạng thái
Đạt

### TC-S4-02

#### Kịch bản kiểm thử
Chạy bộ Unit Test tách lớp (`test_unit_billing_calculations.py`, `test_unit_credit_allocation.py`, `test_unit_receipt_pdf.py`, `test_unit_validators_tariffs.py`) và Ma trận bảo mật `test_rbac_security_matrix.py` + `test_contract_drift.py`.

#### Kết quả thực tế
Đạt `67/67 PASSED` (Unit), `267/267 PASSED` (RBAC Matrix 5 vai trò) và `5/5 PASSED` (`test_contract_drift.py`).

#### Trạng thái
Đạt

### TC-S4-03

#### Kịch bản kiểm thử
Chạy `test_integration_e2e_workflows.py` (`Tier 3B`) gồm 6 luồng E2E liên module thuần HTTP API không seed ORM dữ liệu nghiệp vụ:
- `E2E-01`: Import Excel `DOC-01` $\rightarrow$ onboarding & đổi mật khẩu cư dân $\rightarrow$ đăng ký xe (`AC-36.3`) & tạm trú/tạm vắng $\rightarrow$ tải minh chứng & duyệt Change Request $\rightarrow$ báo cáo Công an `DOC-03` & Omnibox Search `NFR-011`.
- `E2E-02`: Miễn giảm SoD (`PENDING` $\rightarrow$ `BQT` approve) $\rightarrow$ Kỳ 1 thu dư (`OVERPAYMENT_CONFIRMATION_REQUIRED`) $\rightarrow$ Kỳ 2 tự cấn trừ `credit_applied` $\rightarrow$ đóng kỳ & thu `BANK_TRANSFER` (`D-01`) $\rightarrow$ `REVERSAL` / `CREDIT_ALREADY_APPLIED` & `AuditLog`.
- `E2E-03`: Tách kênh thu hộ (`CR-BE-06`), biểu giá bậc thang, thu hộ `TH`, đối soát `ProviderSettlement` (`XLSX`/`PDF`), khóa hủy `ALREADY_RECONCILED` và reset `PENDING` về `0` khi hủy hết phiếu thu.
- `E2E-04`: Chuyển nhượng 1 bước (chặn nợ/dư có `409`, đóng `utility_subscriptions` & tài khoản cũ) và ngừng quản lý hộ có nợ `confirm_with_debt`.
- `E2E-05`: Đợt vận động `ACTIVE`/`CLOSED`, phiếu `QT` (`CASH`/`BANK_TRANSFER`), `DOC-02`, hủy phiếu `409 DONATION_CANCELLED`, quyết toán Phường/MTTQ.
- `E2E-06`: Đối chiếu chéo số liệu 4 báo cáo (`Dashboard` $\leftrightarrow$ `Revenue` $\leftrightarrow$ `Debt` $\leftrightarrow$ `Demographics`) và chặn IDOR Cổng cư dân kèm `AuditLog (ACCESS_DENIED)`.

#### Kết quả thực tế
Thực thi `6/6` luồng E2E liên module; `6/6` luồng đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S4-04

#### Kịch bản kiểm thử
Chạy `test_system_postgres_e2e.py -m system` (`Tier 4`) trên container Docker PostgreSQL `16` nạp `database/01_schema.sql` và máy chủ `uvicorn` thật qua TCP bằng `httpx.Client`:
- `SYS-01`: Partial unique index (`ux_residents_cccd`, `ux_vehicles_plate_active`), `GENERATED ALWAYS AS (consumption)`, `JSONB` `tier_breakdown`, trigger PG `snapshot_utility_bill`, `apply_utility_allocation`, `cancel_utility_payment` và tính bất biến `trg_audit_logs_immutable`.
- `SYS-02`: Đua luồng song song qua `ThreadPoolExecutor` (5 request cùng `Idempotency-Key`, 4 thủ quỹ thu cùng `UtilityBill` với key khác nhau, 3 request chuyển nhượng đồng thời một căn hộ).
- `SYS-03`: Khóa tài khoản khi sai mật khẩu 5 lần (`423 ACCOUNT_LOCKED`) và mở khóa từ `ADMIN`.
- `SYS-04`: Backup & Restore PA B thực tế (`pg_dump -Fc` $\rightarrow$ `pg_restore --list` $\rightarrow$ `.sha256` $\rightarrow$ tạo phát sinh sau backup $\rightarrow$ `createdb` & `pg_restore` $\rightarrow$ đồng bộ `document_counters` theo high-water mark).

#### Kết quả thực tế
Thực thi `4/4` kịch bản hệ thống trực tiếp trên container `bluemoon-postgres` (`database/01_schema.sql`) + `uvicorn`; `4/4` đạt `PASSED` trong `13,58s` (không lỗi 500, không âm công nợ/số dư có, đồng bộ counter chuẩn xác và tự dọn DB tạm không chạm `bluemoon_db`).

#### Trạng thái
Đạt

### TC-S4-05

#### Kịch bản kiểm thử
Chạy bộ kiểm thử CSDL `database/tests/test_postgres.sh` trên container `postgres:16` (chuẩn hóa LF tạm thời trong container do `.sh` đang checkout CRLF trên Windows) để xác thực migration `002_align_ssot.sql`, `test_database_constraints.sql`, dữ liệu tải lớn `test_load_data.sql`, `pgbench_search.sql` (`1.000` giao dịch) và `backup_restore.sh` PA B.

#### Kết quả thực tế
Hoàn tất `PostgreSQL tests passed`: `pgbench` `1.000/1.000` giao dịch (`0%` lỗi, `TPS = 12.843,40`, `Peak latency = 17,357 ms`), kiểm tra cả online/offline restore khớp mốc `{"RECEIPT": 102, "DONATION": 108, "UTILITY_RECEIPT": 103}`.

#### Trạng thái
Đạt
