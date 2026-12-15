# Báo cáo kiểm thử Sprint 3

## Tester
QA Agent, Backend Developer

## Phạm vi kiểm thử
Kiểm thử toàn diện `15` User Story thuộc phạm vi Sprint 3 (`US-07`, `US-08`, `US-09`, `US-10`, `US-11`, `US-33`, `US-34`, `US-18`, `US-19`, `US-39`, `US-20`, `US-21`, `US-22`, `US-40`, `US-41`) qua 6 bộ kiểm thử Backend cùng rà soát 4 đợt sửa lỗi tích hợp BE/FE/OpenAPI:

- Cụm Biến động Cư trú và Báo cáo Công an (`RESIDENCY_STAYS`, `POLICE_REPORT`: `test_us07_11_residency_stays.py`)
- Cụm Cổng Cư dân và Xét duyệt Hồ sơ (`RESIDENT_PORTAL_PROFILE`: `test_us33_34_resident_portal.py`)
- Cụm Nhà cung cấp Thu hộ (`SERVICE_PROVIDERS`: `test_us39_service_providers.py`)
- Cụm Quầy thu ngân, Hủy biên lai, Biên lai PDF và Báo cáo Công nợ (`CASHIER_RECEIPTS_DEBTS`: `test_us18_19_22_cashier_payments.py`, `test_us20_21_receipt_debt.py`)
- Cụm Quỹ Đóng góp Tự nguyện (`DONATIONS`: `test_us40_41_donations.py`)

## Môi trường chạy
- **Hệ điều hành**: Windows
- **Backend Runtime**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6, Pydantic 2.14.2, Pytest 9.2.0
- **CSDL kiểm thử**: Toàn bộ `90` ca kiểm thử tự động `pytest` trong 6 suite Sprint 3 chạy 100% trên SQLite `:memory:` (`StaticPool` theo `backend/tests/conftest.py`). Các cơ chế đặc thù PostgreSQL (`SELECT ... FOR UPDATE` qua `with_for_update(of=...)`, không đặt `FOR UPDATE` trên outer join, `DocumentCounter`, `expose_headers` CORS) được rà soát mã nguồn và khắc phục qua 4 đợt kiểm thử (`BUG_SPRINT_3_ROUND_1..4.md`).
- **Frontend Toolchain**: React 19.3.1, TypeScript ~7.0.2, Vite `^8.3.6`, kiểm tra tĩnh `npx tsc --noEmit` và `oxlint` (`npm run lint`) trên toàn mã nguồn Frontend ở bước nghiệm thu cuối.

## Kết quả tổng quan
- **Kiểm thử tự động Backend Sprint 3 (`6` suite)**: Chạy từ thư mục `backend/` lệnh `.\venv\Scripts\pytest.exe -c pytest.ini tests/test_us07_11_residency_stays.py tests/test_us33_34_resident_portal.py tests/test_us18_19_22_cashier_payments.py tests/test_us39_service_providers.py tests/test_us20_21_receipt_debt.py tests/test_us40_41_donations.py` thu được `90 passed, 1 warning in 20.90s` (`0` thất bại, `0` bỏ qua).
- **Kiểm tra lệch hợp đồng OpenAPI (`test_contract_drift.py`)**: `2` ca đạt `passed` (`2 passed, 1 warning`, đối chiếu tồn tại cặp route/method FastAPI với `docs/openapi.yaml`).
- **Kiểm tra kiểu tĩnh & Lint Frontend**: `npx tsc --noEmit` thoát mã `0` (`0` lỗi TypeScript); `npm run lint` (`oxlint`) đạt `0 errors, 43 warnings` trên `36` tệp (`frontend/src/`).
- **Quản lý lỗi phát hiện**: Toàn bộ các lỗi phát hiện về khấu trừ `credit_applied`, idempotency, khóa dòng PostgreSQL, đóng dấu `BẢN SAO`, chuyển trạng thái cư trú, bảo vệ `'CHỦ HỘ'` trên Portal, gỡ `provider_id: null` và giao diện `CashierPage`/`PortalPage`/`FeeCatalogPage` đã được tách thành 4 đợt (`BUG_SPRINT_3_ROUND_1..4.md`) và xử lý hoàn toàn trước lần chạy nghiệm thu cuối.

## Danh sách kiểm thử

### TC-S3-01

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us07_11_residency_stays.py` kiểm tra `US-07..US-11`: lịch sử biến động `/residents/{id}/events`, chặn hộ `INACTIVE`/`DA_QUA_DOI`/`CANNOT_DELETE_HEAD`, tạo/kết thúc tạm trú (chặn occupancy hộ khác, `max(today, start_date)`), cảnh báo sắp hết hạn `<= 15` ngày, tạo/báo về tạm vắng khôi phục `THUONG_TRU` (chặn `DA_CHUYEN_DI`/`DA_QUA_DOI`) và phân quyền `ADMIN`/`ACCOUNTANT`.

#### Kết quả thực tế
Thu thập và thực thi `26` ca kiểm thử; tất cả `26` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-02

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us33_34_resident_portal.py` kiểm tra `US-33` và `US-34`: chống IDOR `/portal/household` theo token, tạo đề nghị `UPDATE_RESIDENT`/`ADD_RESIDENT`/`UPDATE_HOUSEHOLD`, chặn sửa quan hệ `'CHỦ HỘ'`, chặn nhân khẩu đã rời/qua đời, phê duyệt ACID ghi `AuditLog`, từ chối có `reject_reason` và chặn duyệt lặp `409 REQUEST_ALREADY_PROCESSED`.

#### Kết quả thực tế
Thu thập và thực thi `18` ca kiểm thử; tất cả `18` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-03

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us39_service_providers.py` kiểm tra `US-39`: tạo nhà cung cấp thu hộ, gắn khoản thu `is_pass_through` (chặn nhà cung cấp ngừng hoạt động, hỗ trợ gỡ `provider_id: null`), tự đồng bộ `provider_settlements` tính cả tiền mặt và `credit_applied`, và chốt đối soát `RECONCILED` không cho chốt lặp.

#### Kết quả thực tế
Thu thập và thực thi `13` ca kiểm thử; tất cả `13` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-04

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us18_19_22_cashier_payments.py` kiểm tra `US-18`, `US-19`, `US-22`: tìm kiếm công nợ FIFO trừ sẵn `credit_applied`, bắt buộc `Idempotency-Key` (`200` replay, `409 IDEMPOTENCY_KEY_REUSED`), gạch nợ `AUTO`/`MANUAL`, nộp thừa `OVERPAYMENT`, sinh mã `BL00000001`, và hủy biên lai `ADMIN`/`ACCOUNTANT` kiểm tra `CREDIT_ALREADY_APPLIED`, `PERIOD_CLOSED`, hoàn sổ dư `REVERSAL`.

#### Kết quả thực tế
Thu thập và thực thi `15` ca kiểm thử; tất cả `15` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-05

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us20_21_receipt_debt.py` kiểm tra `US-20` và `US-21`: tải PDF `DOC-02` qua `/payments/{id}/receipt` và `/portal/payments/{id}/receipt` (chống IDOR `404` + `ACCESS_DENIED`), tăng `print_count` và đóng dấu `BẢN SAO` từ lần 2, xuất báo cáo công nợ `GET /reports/debt` đủ 3 định dạng `json`/`xlsx`/`pdf` tính chuẩn sau `credit_applied`.

#### Kết quả thực tế
Thu thập và thực thi `14` ca kiểm thử; tất cả `14` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-06

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_us40_41_donations.py` kiểm tra `US-40` và `US-41`: tạo/đóng đợt vận động, ghi nhận đóng góp `QT00000001` (bọc `IntegrityError`), hủy phiếu không xóa cứng, tách biệt quỹ tự nguyện khỏi công nợ bắt buộc, và bảo mật riêng tư cư dân trên `/portal/donation-campaigns` (`403` cho `/donations`).

#### Kết quả thực tế
Thu thập và thực thi `4` ca kiểm thử; tất cả `4` ca đạt `passed`.

#### Trạng thái
Đạt

### TC-S3-07

#### Kịch bản kiểm thử
Chạy `pytest -c pytest.ini tests/test_contract_drift.py`, `npx tsc --noEmit` và `npm run lint` (`oxlint`) đối chiếu cặp route/method FastAPI với `docs/openapi.yaml` và kiểm tra tĩnh toàn bộ mã nguồn React TypeScript.

#### Kết quả thực tế
`test_contract_drift.py` đạt `2 passed, 1 warning`; `npx tsc --noEmit` thoát mã `0`; `oxlint` đạt `0 errors, 43 warnings` trên `36` tệp (`frontend/src/`).

#### Trạng thái
Đạt
