# Báo cáo kiểm thử Sprint 3

> **LƯU TRỮ LỊCH SỬ (ARCHIVE):** Báo cáo đóng băng theo mốc kết thúc từng Sprint (giữ nguyên số liệu thời điểm chạy). Xem kết quả hiện hành tại `docs/tests/ACCEPTANCE_TEST.md`, `docs/tests/RTM.md` và `docs/tests/details/`.

## Tester
QA Agent, Backend Developer, Team

## Phạm vi kiểm thử
Kiểm thử `15` User Story thuộc phạm vi Sprint 3 (`US-07`, `US-08`, `US-09`, `US-10`, `US-11`, `US-33`, `US-34`, `US-18`, `US-19`, `US-39`, `US-20`, `US-21`, `US-22`, `US-40`, `US-41`) theo mô hình 4 tầng (`CR-BE-06`, `CR-BE-07`):

- **Tier 1 (Unit Test độc lập)**: `test_unit_credit_allocation.py` (`3` ca — logic FIFO & bù trừ `HouseholdCreditLedger`), `test_unit_receipt_pdf.py` (`4` ca — định dạng PDF `DOC-02` tiếng Việt & đóng dấu chìm `BẢN SAO`).
- **Tier 2 (Ma trận RBAC 5 vai trò)**: `test_rbac_security_matrix.py` (`267` ca) kiểm tra ranh giới quyền `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` trên toàn bộ endpoint cư trú, thu ngân, đối soát NCC, đóng góp tự nguyện và Cổng cư dân.
- **Tier 3A (API Suites Sprint 3)**:
  - Biến động cư trú, Tạm trú/Tạm vắng (`test_us07_11_residency_stays.py`)
  - Cổng cư dân & Xét duyệt hồ sơ (`test_us33_34_resident_portal.py`)
  - Nhà cung cấp & Đối soát thu hộ (`test_us39_service_providers.py`)
  - Quầy thu ngân, Nộp thừa, Hủy biên lai, PDF & Công nợ (`test_us18_19_22_cashier_payments.py`, `test_us20_21_receipt_debt.py`)
  - Quỹ đóng góp tự nguyện (`test_us40_41_donations.py`)
- **Tier 3B & Tier 4 (Tích hợp E2E & Hệ thống PostgreSQL 16 + Uvicorn + Concurrency)**:
  - `E2E-01`, `E2E-02`, `E2E-03`, `E2E-05` kiểm tra khép kín chứng từ `BL`/`TH`/`QT`, parse file `XLSX` bằng `openpyxl`, hoàn trừ sổ cái `REVERSAL` và `CREDIT_ALREADY_APPLIED`.
  - `SYS-01` & `SYS-02` (`ThreadPoolExecutor` trên `postgres:16` + `uvicorn` TCP) kiểm tra 5 request trùng `Idempotency-Key`, 4 thủ quỹ đua thu 1 hóa đơn tiện ích với key khác nhau, và trigger PostgreSQL `apply_utility_allocation` / `cancel_utility_payment` / `trg_utility_cancel`.

## Môi trường chạy
- **Hệ điều hành**: Windows + Docker Engine `29.9.2` (`postgres:16`)
- **Backend Runtime**: Python `3.14.2`, FastAPI, SQLAlchemy, Pydantic, Pytest `9.2.0`
- **CSDL kiểm thử**: Toàn bộ `78` ca của `6` suite Sprint 3 (`test_us07_11`, `us33_34`, `us39`, `us18_19_22`, `us20_21`, `us40_41`) và `6/6` luồng `E2E` đã xác nhận `PASSED` **trên cả SQLite `:memory:` (`-m "not system"`) lẫn Docker `bluemoon-postgres` (`postgres:16`, `--pg -m "not system"` nạp từ `database/01_schema.sql`)**; đồng thời các luồng đua khóa dòng và trigger `check_fee_channel()`, `apply_utility_allocation()`, `trg_utility_cancel` được xác thực trực tiếp qua `uvicorn` TCP trong `pytest -m system`.

## Kết quả tổng quan
- **Các suite chức năng Sprint 3 (`6` tệp)**: `78 passed, 0 failed, 0 skipped` (`23 + 18 + 4 + 15 + 14 + 4`) trên cả SQLite và Docker PostgreSQL 16.
- **Lỗi thực tế phát hiện & xử lý từ bộ E2E & PostgreSQL**:
  - `app/routers/donations.py`: loại bỏ tham chiếu enum cũ `DonationCampaignStatus.DRAFT.value` gây HTTP `500` tại `/portal/donation-campaigns` và bộ lọc `/donation-campaigns`.
  - `app/routers/service_providers.py`: sửa `_sync_pending_settlements` và `reconcile_provider_settlement` để đưa `total_collected` của bản ghi `PENDING` về `0.00` khi toàn bộ biên lai `UtilityPayment` hợp lệ bị hủy (tránh chốt đối soát trên số tiền ảo).
  - `app/routers/utilities.py` & `app/routers/portal.py`: chuyển sang `.with_for_update(of=UtilityPayment|UtilityBill|...)` khắc phục lỗi PostgreSQL `FOR UPDATE cannot be applied to the nullable side of an outer join`.

## Danh sách kiểm thử

### TC-S3-01

#### Kịch bản kiểm thử
Chạy `test_us07_11_residency_stays.py` (`Tier 3A`) và `E2E-01` (`Tier 3B`) kiểm tra `US-07..US-10`: biến động `/residents/{id}/events`, `PATCH /temporary-stays/{id}` & `/temporary-absences/{id}`, cảnh báo hết hạn `D-04` (bao gồm `EXPIRED`), báo về sớm `/return` và quyền `BQT`.

#### Kết quả thực tế
`test_us07_11_residency_stays.py` đạt `23/23 PASSED`; luồng tạm trú/tạm vắng & gia hạn trong `E2E-01` đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S3-02

#### Kịch bản kiểm thử
Chạy `test_us33_34_resident_portal.py` (`Tier 3A`) và `E2E-01`/`E2E-06` (`Tier 3B`) kiểm tra chống IDOR trả `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)`, gửi & duyệt/từ chối đề nghị `ADD_RESIDENT`/`UPDATE_RESIDENT`/`UPDATE_HOUSEHOLD`, minh chứng ảnh và tách dữ liệu chủ hộ.

#### Kết quả thực tế
`test_us33_34_resident_portal.py` đạt `18/18 PASSED`; luồng Portal + duyệt Change Request + IDOR ở `E2E-01` & `E2E-06` đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S3-03

#### Kịch bản kiểm thử
Chạy `test_us39_service_providers.py` (`Tier 3A`), `E2E-03` (`Tier 3B`) và `SYS-01` (`Tier 4`) kiểm tra đối soát nhà cung cấp, cập nhật về `0` khi hủy hết phiếu thu, xuất Excel (parse `openpyxl` thực tế) & PDF, chốt `RECONCILED` khóa số liệu và chặn hủy `409 ALREADY_RECONCILED`.

#### Kết quả thực tế
`test_us39_service_providers.py` đạt `4/4 PASSED`; `E2E-03` xác nhận bản vá reset `PENDING` khi hủy hết phiếu thu đạt `PASSED`.

#### Trạng thái
Đạt

### TC-S3-04

#### Kịch bản kiểm thử
Chạy `test_us18_19_22_cashier_payments.py` (`Tier 3A`), `E2E-02`/`E2E-04` (`Tier 3B`) và `SYS-02` (`Tier 4`) kiểm tra tra cứu quầy thu ngân (tách nợ bắt buộc & thu hộ `CR-BE-06`), `confirm_overpayment` (`409 OVERPAYMENT_CONFIRMATION_REQUIRED`), thu kỳ `CLOSED` (`D-01`), hoàn sổ dư `REVERSAL`, chặn hủy sau cấn trừ `CREDIT_ALREADY_APPLIED` và đua luồng song song trên PostgreSQL 16.

#### Kết quả thực tế
`test_us18_19_22_cashier_payments.py` đạt `15/15 PASSED`; `test_unit_credit_allocation.py` đạt `3/3 PASSED`; `SYS-02 Race 1 & Race 2` trên PostgreSQL 16 + Uvicorn đạt `PASSED` (zero HTTP 500, zero âm nợ).

#### Trạng thái
Đạt

### TC-S3-05

#### Kịch bản kiểm thử
Chạy `test_us20_21_receipt_debt.py` (`Tier 3A`), `test_unit_receipt_pdf.py` (`Tier 1`) và `E2E-02`/`E2E-06` (`Tier 3B`) kiểm tra tải PDF biên lai `DOC-02`, đóng dấu chìm `BẢN SAO` (`X-Receipt-Print-Count`), cho phép kế toán in bản lưu đã hủy (`200`) nhưng chặn trên Cổng cư dân (`409 PAYMENT_CANCELLED`), và báo cáo công nợ `JSON`/`XLSX`/`PDF`.

#### Kết quả thực tế
`test_us20_21_receipt_debt.py` đạt `14/14 PASSED`; `test_unit_receipt_pdf.py` đạt `4/4 PASSED`.

#### Trạng thái
Đạt

### TC-S3-06

#### Kịch bản kiểm thử
Chạy `test_us40_41_donations.py` (`Tier 3A`) và `E2E-05` (`Tier 3B`) kiểm tra đợt vận động `ACTIVE`/`CLOSED` (không còn `DRAFT`, `end_date NOT NULL`), thu tiền mặt (`TREASURER`) & chuyển khoản (`ACCOUNTANT`), mã phiếu `QT`, `DOC-02`, hủy phiếu chặn in `409 DONATION_CANCELLED` và đóng đợt chặn thu mới.

#### Kết quả thực tế
`test_us40_41_donations.py` đạt `4/4 PASSED`; `E2E-05` đạt `PASSED`.

#### Trạng thái
Đạt
