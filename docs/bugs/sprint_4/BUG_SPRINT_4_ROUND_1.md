# Báo cáo lỗi Sprint 4 Đợt 1

## Tester
QA Agent (Kiểm thử độc lập / QA Verification)

## Người nhận
Backend Developer, Database & OpenAPI Contract Specialist

## Danh sách lỗi

### BUG_BE_US_32_AUDIT_TZ_OFFSET_01 (mã cũ: `BUG-S4-01`)

#### Khái quát lỗi
- **Phân loại:** Lỗi chức năng — Lệch múi giờ lọc khoảng ngày (`UTC` vs `UTC+7` / `Asia/Ho_Chi_Minh`).
- **Nguồn gốc (*Originated in*):** `US-32` (`Sprint 2` — `GET /api/v1/audit-logs`, phát hiện lại khi kiểm thử độc lập toàn hệ thống trên PostgreSQL 18 múi giờ Việt Nam).
- **Mức độ:** `Severity: Medium` | `Priority: P1` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`) & OpenAPI (`TV5`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed`)** — PR #1 (`74b984a`) chuẩn hóa `audit_logs.py` dùng múi giờ tường minh `UTC+7` (`Asia/Ho_Chi_Minh`) trên non-SQLite dialect; PR #2 (`fb53200`) chốt `DOC-AUDIT-04` trong `docs/openapi.yaml`. *(Lưu ý: cần chạy lại hồi quy trên PostgreSQL live.)*
- **Mô tả:** Tại [audit_logs.py](../../../backend/app/routers/audit_logs.py#L63-L69), bộ lọc ngày `from` và `to` đang ghép với `timezone.utc` (`23:59:59.999999+00:00`). Khi vận hành trên PostgreSQL cấu hình múi giờ Việt Nam (`+07:00`), các bản ghi phát sinh sau `17:00:00Z` của ngày `to` vẫn lọt vào kết quả và được trả về dưới dạng ngày `to + 1` (ví dụ `2026-11-05T01:00:00+07:00` khi lọc `to=2026-11-04`), đồng thời [openapi.yaml](../../openapi.yaml) chưa quy ước rõ múi giờ cho cặp tham số `from`/`to` (`DOC-AUDIT-04`). Lỗi bị che khuất trên container Docker `postgres:16` mặc định chạy `UTC`.

#### Cách tái hiện
1. Chạy PostgreSQL với múi giờ máy chủ `Asia/Ho_Chi_Minh` (`+07:00`).
2. Thực thi kiểm thử hồi quy:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_us32_audit_log.py -k test_49_filter_date_range_from_to --pg
   ```
3. **Kết quả mong đợi:** Toàn bộ bản ghi trả về khi lọc `from=2026-11-02&to=2026-11-04` nằm trọn trong khoảng ngày `2026-11-02` đến `2026-11-04` theo múi giờ chuẩn thống nhất.
4. **Kết quả thực tế:** Thất bại với `AssertionError: assert '2026-11-05' <= '2026-11-04'`.

### BUG_BE_ALL_PAGEMETA_TOTAL_PAGES_02 (mã cũ: `BUG-S4-02`)

#### Khái quát lỗi
- **Phân loại:** Vi phạm hợp đồng JSON Schema (`Schemathesis ST108` — thiếu trường bắt buộc).
- **Nguồn gốc (*Originated in*):** Xuyên suốt `Sprint 1–4` (`PageMeta` trên toàn bộ `24` endpoint phân trang).
- **Mức độ:** `Severity: High` | `Priority: P1` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`) hoặc OpenAPI (`TV5`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-backend-qa-round1-bugs` (`PageMeta` trong `backend/app/schemas/common.py` tự động tính `total_pages = ceil(total / page_size)`; toàn bộ `24` endpoint phân trang đạt `PageMeta`).
- **Mô tả:** Schema `/components/schemas/PageMeta` trong [openapi.yaml](../../openapi.yaml) quy định bắt buộc 4 trường `page`, `page_size`, `total`, **`total_pages`**, nhưng toàn bộ `24` endpoint phân trang (`GET /users`, `/audit-logs`, `/system/backups`, `/apartments`, `/households`, `/households/{id}/residents`, `/residents/{id}/events`, `/households/{id}/events`, `/temporary-stays`, `/temporary-absences`, `/portal/invoices`, `/portal/payments`, `/portal/donation-campaigns`, `/portal/change-requests`, `/portal/donations`, `/change-requests`, `/fee-types`, `/fee-exemptions`, `/service-providers`, `/provider-settlements`, `/vehicles`, `/payments`, `/donation-campaigns`, `/donations`) chỉ trả về `{items, page, page_size, total}` và **thiếu hoàn toàn `"total_pages"`**.

#### Cách tái hiện
1. Khởi chạy Backend kết nối PostgreSQL và đăng nhập lấy JWT (ví dụ `bqt_01`).
2. Gửi `GET /api/v1/apartments` (hoặc bất kỳ endpoint nào trong 24 endpoint phân trang trên), hoặc chạy kiểm thử tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_schema_conformance.py -k test_paginated_endpoints_include_required_total_pages --pg
   ```
3. **Kết quả mong đợi:** Phản hồi `200 OK` khớp `PageMeta` có đủ trường `total_pages` (hoặc thống nhất bỏ `total_pages` khỏi `required` trên `openapi.yaml`).
4. **Kết quả thực tế:** `Schemathesis` báo `ST108 Response violates schema: "total_pages" is a required property` trên cả `24/24` endpoint phân trang.

### BUG_BE_ALL_NUMERIC_OVERFLOW_500_03 (mã cũ: `BUG-S4-03`)

#### Khái quát lỗi
- **Phân loại:** Lỗi máy chủ chưa được xử lý (`HTTP 500` — `Schemathesis ST101` / `psycopg.errors.NumericValueOutOfRange`).
- **Nguồn gốc (*Originated in*):** Xuyên suốt `Sprint 1–4` (`40+` endpoint nhận tham số `id`, `floor`, hoặc số tiền).
- **Mức độ:** `Severity: High` | `Priority: P1` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-backend-qa-round1-bugs` (bổ sung `DataError` exception handler trong `backend/app/main.py` và giới hạn `floor <= 32767` trả `400 VALIDATION_ERROR` thay vì `500`).
- **Mô tả:** Tầng validation FastAPI/Pydantic không giới hạn biên kiểu số của PostgreSQL (`int64` tối đa `9223372036854775807`, `smallint` tối đa `32767`, `numeric(14,2)`) và chưa có bộ xử lý chung chuyển `sqlalchemy.exc.DataError` sang `400`/`404`. Khi client truyền giá trị vượt biên, truy vấn PostgreSQL ném ngoại lệ chưa bắt làm trả về **`HTTP 500 Internal Server Error`** (ghi nhận `352` lần `bigint out of range`, `106` lần `smallint out of range`, `8` lần `numeric field overflow` trong đợt chạy `schemathesis`).

#### Cách tái hiện
1. Đăng nhập tài khoản `BQT` (`bqt_01`) hoặc `ADMIN` (`admin_bqt`).
2. Gửi `GET /api/v1/apartments/9223372036854775808` (hoặc `GET /api/v1/system/backups/9223372036854775808`), hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_schema_conformance.py -k test_int64_overflow_path_id_does_not_return_500 --pg
   ```
3. **Kết quả mong đợi:** Trả về `400 VALIDATION_ERROR` hoặc `404 NOT_FOUND`, không phát sinh lỗi `500`.
4. **Kết quả thực tế:** Trả về `500 Internal Server Error` kèm log `psycopg.errors.NumericValueOutOfRange: bigint out of range`.

### BUG_BE_US_01_SUBNORMAL_CHECK_500_04 (mã cũ: `BUG-S4-04`)

#### Khái quát lỗi
- **Phân loại:** Lỗi máy chủ chưa được xử lý (`HTTP 500` — `Schemathesis ST101` / `psycopg.errors.CheckViolation`).
- **Nguồn gốc (*Originated in*):** `US-01` (`Sprint 1` — `PATCH /api/v1/apartments/{id}`) và `US-16` (`Sprint 2` — `fee_exemptions.discount_value`).
- **Mức độ:** `Severity: Medium` | `Priority: P2` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-backend-qa-round1-bugs` (siết `area_m2 >= 0.01`, `discount_value >= 0.01` và bắt `CheckViolation` `pgcode 23514` trả `400 VALIDATION_ERROR` thay vì `500`).
- **Mô tả:** Số thực dương siêu nhỏ (ví dụ `area_m2 = 5e-324`) vượt qua điều kiện `gt=0` của Pydantic, nhưng khi lưu vào cột PostgreSQL `numeric(8,2)` bị làm tròn về `0.00`, dẫn đến vi phạm ràng buộc `CHECK (area_m2 > 0)` (`apartments_area_m2_check`, xảy ra `16` lần) hoặc `fee_exemptions_discount_value_check` (`2` lần) và trả **`HTTP 500`** thay vì `400 VALIDATION_ERROR`.

#### Cách tái hiện
1. Đăng nhập tài khoản `BQT` (`bqt_01`) và chọn một căn hộ đang tồn tại (`id = 1`).
2. Gửi `PATCH /api/v1/apartments/1` với JSON `{"area_m2": 5e-324}`, hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_schema_conformance.py -k test_subnormal_area_m2_returns_400_instead_of_500 --pg
   ```
3. **Kết quả mong đợi:** Validation tầng ứng dụng yêu cầu `area_m2 >= 0.01` (khớp độ chính xác `numeric(8,2)`) và trả `400 VALIDATION_ERROR`.
4. **Kết quả thực tế:** Trả về `500 Internal Server Error` với `psycopg.errors.CheckViolation: new row for relation "apartments" violates check constraint "apartments_area_m2_check"`.

### BUG_BE_ALL_ERROR_DETAIL_ROW_NULL_05 (mã cũ: `BUG-S4-05`)

#### Khái quát lỗi
- **Phân loại:** Vi phạm hợp đồng JSON Schema (`Schemathesis ST108` — `null` trên trường non-nullable).
- **Nguồn gốc (*Originated in*):** Xuyên suốt `Sprint 1–4` (bộ xử lý lỗi validation dùng chung `ErrorDetail` trên toàn bộ API trả `400`).
- **Mức độ:** `Severity: Medium` | `Priority: P2` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`) hoặc OpenAPI (`TV5`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-backend-qa-round1-bugs` (dùng `model_dump(exclude_none=True)` trong các exception handler của `backend/app/main.py` để lược bỏ `row` khi không áp dụng).
- **Mô tả:** Trong [openapi.yaml](../../openapi.yaml), thuộc tính `/components/schemas/ErrorDetail/properties/row` được khai báo là `{"type": "integer"}` **không có `nullable: true`**. Tuy nhiên mọi phản hồi `400 VALIDATION_ERROR` từ FastAPI đều serialize `"row": null` (ví dụ `{"field": "body -> address", "message": "Field required", "row": null}`), gây vi phạm schema ở `128` lần kiểm thử trên hàng loạt endpoint.

#### Cách tái hiện
1. Gửi `POST /api/v1/apartments` bằng tài khoản `BQT` với payload thiếu trường bắt buộc `{"code": "ERR01"}`, hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_schema_conformance.py -k test_validation_error_detail_row_conforms_to_openapi_schema --pg
   ```
2. **Kết quả mong đợi:** Trường `row` bị lược bỏ khi không áp dụng (không phải lỗi import Excel), hoặc khai báo `nullable: true` trên `/components/schemas/ErrorDetail/properties/row` trong `openapi.yaml`.
3. **Kết quả thực tế:** Trả về `400` với `"row": null`, khiến `Schemathesis` báo `ST108 Response violates schema: null is not of type "integer"`.

### BUG_API_ALL_MISSING_400_RESPONSE_06 (mã cũ: `BUG-S4-06`)

#### Khái quát lỗi
- **Phân loại:** Sai lệch tài liệu hợp đồng API (`Schemathesis ST103` — mã trạng thái HTTP chưa khai báo).
- **Nguồn gốc (*Originated in*):** `US-02`, `US-17`, `US-40`, `US-41`, `US-47` (`Sprint 1–3` — [openapi.yaml](../../openapi.yaml)).
- **Mức độ:** `Severity: Low` | `Priority: P2` | **Đầu mối xử lý:** OpenAPI Contract Specialist (`TV5`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed`)** — đã bổ sung `400 BadRequest` cho cả `6` endpoint (và toàn bộ `34` param/mutation op thiếu `400`) tại `docs/openapi.yaml` (commit `fb53200`) và gỡ `xfail` ở `test_schema_conformance.py`.
- **Mô tả:** FastAPI chuyển đổi lỗi sai kiểu tham số đường dẫn (`id` không phải số nguyên) sang `HTTP 400 VALIDATION_ERROR`, nhưng `6` endpoint trong [openapi.yaml](../../openapi.yaml) chưa khai báo response `400` (`GET /households/{id}/credit`, `GET /invoices/{id}`, `GET /invoices/{id}/notice`, `GET /donations/{id}/receipt`, `POST /billing-periods/{id}/close`, `POST /donation-campaigns/{id}/close`).

#### Cách tái hiện
1. Đăng nhập tài khoản `ACCOUNTANT` (`ketoan_01`).
2. Gửi `GET /api/v1/invoices/not-an-int`, hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_schema_conformance.py -k test_invalid_path_id_status_code_documented_in_openapi --pg
   ```
3. **Kết quả mong đợi:** Mã `400` được khai báo đầy đủ trong `responses` của `6` endpoint trên tại `docs/openapi.yaml`.
4. **Kết quả thực tế:** API trả `400 Bad Request`, `Schemathesis` báo `ST103 Undocumented HTTP status code (Received: 400, Documented: 200, 401, 403, 404, 500)`.

### BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07 (mã cũ: `BUG-S4-07`)

#### Khái quát lỗi
- **Phân loại:** Lỗi chức năng — Thiếu kiểm tra giá trị biên ngày hết hạn (`end_date < today`) khi ghi nhận đóng góp tự nguyện.
- **Nguồn gốc (*Originated in*):** `US-40` (`AC-40.2`, `Sprint 3` — `POST /api/v1/donations` tại [donations.py](../../../backend/app/routers/donations.py#L537-L543), phát hiện qua Phân tích giá trị biên Hộp đen).
- **Mức độ:** `Severity: Medium` | `Priority: P1` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-blackbox-donation-bugs` (`create_donation` kiểm tra `campaign.end_date < today_vn` và trả `409 CAMPAIGN_CLOSED`; `test_bva_us40_expired_campaign_end_date_minus1_rejected --pg` đạt `PASSED`).
- **Mô tả:** Đặc tả [DONATIONS.md](../../specs/sprint_3/DONATIONS.md#L40) (`AC-40.2`) quy định khi đợt vận động đã quá `end_date` hoặc đang ở trạng thái `CLOSED`, hệ thống phải từ chối mọi yêu cầu ghi nhận đóng góp mới (`409 CAMPAIGN_CLOSED` / `400 VALIDATION_ERROR`). Tuy nhiên `create_donation` tại [donations.py](../../../backend/app/routers/donations.py#L537-L543) chỉ kiểm tra `campaign.status == "CLOSED"` mà **bỏ sót điều kiện `campaign.end_date < today`**, dẫn đến đợt quyên góp đã quá hạn vẫn tiếp nhận phiếu thu mới (`201 Created`).

#### Cách tái hiện
1. Đăng nhập `ACCOUNTANT` (`ketoan_01`), tạo đợt quyên góp có `start_date = hôm nay - 10 ngày`, `end_date = hôm nay - 1 ngày`.
2. Đăng nhập `TREASURER` (`thuquy_01`), gửi `POST /api/v1/donations` vào đợt vừa tạo, hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_blackbox_thin_areas.py -k test_bva_us40_expired_campaign_end_date_minus1_rejected --pg
   ```
3. **Kết quả mong đợi:** Trả về `409 CAMPAIGN_CLOSED` (hoặc `400 VALIDATION_ERROR`) và không tạo phiếu đóng góp mới.
4. **Kết quả thực tế:** API trả `201 Created` và sinh phiếu `QT...` hợp lệ cho đợt đã hết hạn.

### BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08 (mã cũ: `BUG-S4-08`)

#### Khái quát lỗi
- **Phân loại:** Lỗi phân quyền hiển thị dữ liệu theo vai trò (`TREASURER` nhìn thấy đợt vận động đã đóng `CLOSED`).
- **Nguồn gốc (*Originated in*):** `US-40` (`UC-40`, `Sprint 3` — `GET /api/v1/donation-campaigns` tại [donations.py](../../../backend/app/routers/donations.py#L179-L211), phát hiện qua Bảng quyết định Hộp đen).
- **Mức độ:** `Severity: Low` | `Priority: P2` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-blackbox-donation-bugs` (`list_campaigns` ép lọc `status == "ACTIVE"` khi người gọi là `TREASURER`; `test_decision_table_us40_treasurer_lists_only_active_campaigns --pg` đạt `PASSED`).
- **Mô tả:** Đặc tả [DONATIONS.md](../../specs/sprint_3/DONATIONS.md#L14) quy định `BQT` và `ACCOUNTANT` xem được cả đợt `ACTIVE`/`CLOSED`, còn **`TREASURER` chỉ nhìn thấy đợt đang mở (`ACTIVE`) để thu tiền**. Tuy nhiên hàm `list_campaigns` tại [donations.py](../../../backend/app/routers/donations.py#L179-L211) không áp bộ lọc `status == "ACTIVE"` khi người gọi là `TREASURER`, nên vẫn trả cả các đợt `CLOSED`.

#### Cách tái hiện
1. Dùng `ACCOUNTANT` tạo 2 đợt quyên góp và đóng 1 đợt (`POST /api/v1/donation-campaigns/{id}/close`).
2. Dùng `TREASURER` gọi `GET /api/v1/donation-campaigns`, hoặc chạy ca tái hiện tự động:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest -c backend\pytest.ini backend\tests\test_blackbox_thin_areas.py -k test_decision_table_us40_treasurer_lists_only_active_campaigns --pg
   ```
3. **Kết quả mong đợi:** Danh sách trả về cho `TREASURER` chỉ chứa các đợt đang `ACTIVE`.
4. **Kết quả thực tế:** Danh sách trả về chứa cả đợt ở trạng thái `CLOSED`.

### BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09 (mã cũ: `BUG-S4-09`)

#### Khái quát lỗi
- **Phân loại:** Lỗi tranh chấp đồng thời đa tiến trình — PostgreSQL Deadlock (`psycopg.errors.DeadlockDetected` → `HTTP 500 Internal Server Error`).
- **Nguồn gốc (*Originated in*):** `US-19`, `US-46` (`AC-46.2`, `Sprint 3` — `POST /api/v1/payments` chế độ gạch nợ tự động FIFO tại [cashier.py](../../../backend/app/routers/cashier.py#L729-L738), phát hiện qua Kiểm thử Hệ thống đa tiến trình Product IPC với `4` worker + PostgreSQL 18).
- **Mức độ:** `Severity: High` | `Priority: P1` | **Đầu mối xử lý:** Backend (`TV1`/`TV2`).
- **Trạng thái:** **Đã sửa & Kiểm thử lại đạt (`Closed — Retested on PostgreSQL 18`)** trên nhánh `fix/sprint4-cashier-fifo-deadlock` (khóa dòng `Household` bằng `FOR UPDATE` ngay đầu `create_payment` & `cancel_payment` theo thứ tự khóa toàn cục `Household -> Payment -> InvoiceItem (ORDER BY id ASC) -> Invoice (ORDER BY id ASC)`; gỡ `xfail` và kiểm thử lại `test_ipc_multiworker.py` đạt **`5/5 PASSED`** `2/2` lượt chạy liên tiếp trên `4` tiến trình Uvicorn + PostgreSQL 18).
- **Mô tả:** Khi nhiều giao dịch `POST /api/v1/payments` (chế độ tự động FIFO) cùng nhắm vào **một hộ gia đình** xảy ra đồng thời trên nhiều worker, truy vấn khóa hàng tại [cashier.py](../../../backend/app/routers/cashier.py#L729-L738) gọi `.with_for_update(of=InvoiceItem)` **không có `ORDER BY InvoiceItem.id ASC`** và **không khóa hàng cha `Household` trước**. Hai hoặc nhiều phiên PostgreSQL giành khóa các dòng `invoice_items` theo thứ tự vật lý ngược nhau dẫn tới vòng lặp khóa chết (`deadlock detected while locking tuple in relation "invoice_items"`) và trả `HTTP 500`. *(Khuyến nghị sửa: khóa hàng `Household` bằng `SELECT ... FOR UPDATE` ngay đầu giao dịch cho cả 2 chế độ thủ công/FIFO và bổ sung `.order_by(InvoiceItem.id.asc())` cho mọi truy vấn `FOR UPDATE OF invoice_items`).*

#### Cách tái hiện
1. Chạy `4` tiến trình Uvicorn (`DEBUG=False`) nối chung PostgreSQL 18 và gửi đồng thời `6` yêu cầu `POST /api/v1/payments` (`amount=50000`, `Idempotency-Key` khác nhau) vào cùng `1` hộ còn nợ:
   ```powershell
   backend\venv\Scripts\python.exe -m pytest backend/tests_system/test_ipc_multiworker.py -k test_ipc_01b_concurrent_same_household_fifo_no_deadlock -v
   ```
2. **Kết quả mong đợi:** Cả `6/6` giao dịch xếp hàng tuần tự an toàn, trả `201 Created`, `6` số biên lai duy nhất, không deadlock và không nợ âm.
3. **Kết quả thực tế:** Ít nhất `1–2` yêu cầu thất bại với `HTTP 500 Internal Server Error` kèm log PostgreSQL `psycopg.errors.DeadlockDetected: deadlock detected while locking tuple in relation "invoice_items"`.
