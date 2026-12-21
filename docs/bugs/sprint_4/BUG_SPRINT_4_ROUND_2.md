# Báo cáo lỗi Sprint 4 Đợt 2

## Tester
QA Agent (Kiểm định đồng bộ SSOT 5 tầng & đối chiếu `05_Kiem_thu`)

## Người nhận
Backend Developer, Database & OpenAPI Contract Specialist

## Danh sách lỗi

### BUG_BE_US_29_SAME_AS_OLD_PASSWORD_01

#### Khái quát lỗi
- **Phân loại:** Lỗi chức năng & kiểm thử ngược đặc tả (`P0`).
- **Nguồn gốc:** `US-29` (`AC-29.3`, `POST /api/v1/auth/change-password`).
- **Trạng thái:** **`Closed`** (commit `74b984a`, đã kiểm chứng SQLite).
- **Mô tả:** [auth.py](../../../backend/app/routers/auth.py) không kiểm tra `new_password == old_password` và không trả `400 SAME_AS_OLD_PASSWORD` như [openapi.yaml](../../openapi.yaml) / `USER_RBAC.md` quy định. Đồng thời [test_us29_change_password.py](../../../backend/tests/test_us29_change_password.py) (`test_change_password_to_identical_password`) assert ngược `HTTP 204`.

#### Cách tái hiện
1. Gửi `POST /api/v1/auth/change-password` với `new_password == old_password`.
2. **Mong đợi:** `400 SAME_AS_OLD_PASSWORD`, không đổi `password_hash`.
3. **Thực tế trước bản vá:** `204 No Content`.

---

### BUG_BE_US_41_DONATION_IDEMPOTENCY_OPTIONAL_02

#### Khái quát lỗi
- **Phân loại:** Vi phạm hợp đồng Idempotency & toàn vẹn DB (`P0`).
- **Nguồn gốc:** `US-41` (`POST /api/v1/donations`).
- **Trạng thái:** **`Closed`** — đã bắt buộc header `Idempotency-Key` ở tầng app (commit `74b984a`), bổ sung cột `donations.idempotency_key text UNIQUE` & migration `003_unique_donation_provider.sql` (PR #85, commit `e8429ac`), và đồng bộ `Donation.idempotency_key` + tra cứu trực tiếp cột `UNIQUE` kèm bắt `IntegrityError` tại [donation.py](../../../backend/app/models/donation.py) & [donations.py](../../../backend/app/routers/donations.py).
- **Mô tả:** [donations.py](../../../backend/app/routers/donations.py) khai báo `Idempotency-Key` là `Optional` (`default=None`), trái với [openapi.yaml](../../openapi.yaml) (`required: true`), và kiểm tra trùng bằng quét bảng `audit_logs` thay vì ràng buộc `UNIQUE` DB.

#### Cách tái hiện
1. Gửi `POST /api/v1/donations` hợp lệ nhưng bỏ header `Idempotency-Key`.
2. **Mong đợi:** `400 VALIDATION_ERROR`.
3. **Thực tế trước bản vá:** `201 Created`.

---

### BUG_QA_ALL_MISSING_QA_DEP_COLLECTION_FAIL_03

#### Khái quát lỗi
- **Phân loại:** Lỗi đóng gói / thu thập kiểm thử (`P0`).
- **Nguồn gốc:** [test_schema_conformance.py](../../../backend/tests/test_schema_conformance.py), [test_property_financial_invariants.py](../../../backend/tests/test_property_financial_invariants.py).
- **Trạng thái:** **`Closed`** (commit `74b984a`).
- **Mô tả:** Hai tệp trên import `schemathesis` và `hypothesis` (chỉ có trong `backend/requirements-qa.txt`, không có trong `backend/requirements.txt`) ở top-level không có guard, gây `ModuleNotFoundError` làm fail collection khi chạy `pytest -m "not system"` trên môi trường chỉ cài `requirements.txt`. Đã khắc phục bằng `pytest.importorskip(...)`.

#### Cách tái hiện
1. Chặn import `schemathesis` hoặc `hypothesis` và chạy collection trên `backend/tests/`.
2. **Mong đợi:** Module tự bỏ qua sạch (`Skipped`).
3. **Thực tế trước bản vá:** Crash collection với `ModuleNotFoundError`.

---

### BUG_BE_US_28_ADMIN_LOCKED_ERROR_CODE_04

#### Khái quát lỗi
- **Phân loại:** Lệch mã lỗi hợp đồng (`P1`).
- **Nguồn gốc:** `US-28` (`AC-28.4`, `POST /api/v1/auth/login`).
- **Trạng thái:** **`Closed`** (commit `74b984a`).
- **Mô tả:** [auth.py](../../../backend/app/routers/auth.py) trả `403 ACCOUNT_DISABLED` thay vì `403 ADMIN_LOCKED` như [openapi.yaml](../../openapi.yaml), spec và design quy định; `3` tệp test (`test_rbac_security_matrix.py`, `test_us28_auth.py`, `test_us30_users.py`) assert theo mã cũ.

#### Cách tái hiện
1. Khóa tài khoản qua `POST /api/v1/users/{id}/lock` rồi gọi `POST /api/v1/auth/login`.
2. **Mong đợi:** `403 ADMIN_LOCKED`.
3. **Thực tế trước bản vá:** `403 ACCOUNT_DISABLED`.

---

### BUG_BE_ALL_INTERNAL_SERVER_ERROR_CODE_05

#### Khái quát lỗi
- **Phân loại:** Lệch mã lỗi hợp đồng (`P1`).
- **Nguồn gốc:** [main.py](../../../backend/app/main.py), [import_service.py](../../../backend/app/services/import_service.py).
- **Trạng thái:** **`Closed`** (commit `74b984a`, `c5c08de`).
- **Mô tả:** Exception handlers toàn cục và `import_service.py` trả `INTERNAL_SERVER_ERROR` thay vì `INTERNAL_ERROR` quy định tại [openapi.yaml](../../openapi.yaml). Đã đồng bộ code và cập nhật assertion trong [test_advanced_testing_sprint1.py](../../../backend/tests/test_advanced_testing_sprint1.py).

#### Cách tái hiện
1. Gây ngoại lệ không xử lý trên endpoint (vd fault injection tại `POST /api/v1/households`).
2. **Mong đợi:** `500 INTERNAL_ERROR`.
3. **Thực tế trước bản vá:** `500 INTERNAL_SERVER_ERROR`.

---

### BUG_BE_US_39_DUPLICATE_PROVIDER_MISSING_06

#### Khái quát lỗi
- **Phân loại:** Thiếu kiểm tra ràng buộc trùng lặp (`P1`).
- **Nguồn gốc:** `US-39` (`POST /api/v1/service-providers`).
- **Trạng thái:** **`Closed`** — đã thêm check trùng không phân biệt hoa thường trả `409 DUPLICATE_PROVIDER` tại [service_providers.py](../../../backend/app/routers/service_providers.py) (commit `74b984a`), bổ sung unique index `uq_service_providers_name_lower` trên `lower(btrim(name))` & migration `003_unique_donation_provider.sql` (PR #85, commit `e8429ac`), và bắt `IntegrityError` chống race đa worker tại `create_service_provider`.

#### Cách tái hiện
1. Gọi `POST /api/v1/service-providers` hai lần với cùng `name` (khác hoa/thường hoặc khoảng trắng).
2. **Mong đợi:** `409 DUPLICATE_PROVIDER`.
3. **Thực tế trước bản vá:** `201 Created` (tạo bản ghi trùng).

---

### BUG_API_ALL_UNDOCUMENTED_ERROR_CODES_07

#### Khái quát lỗi
- **Phân loại:** Lệch bảng mã lỗi hợp đồng (`P1`).
- **Nguồn gốc:** [openapi.yaml](../../openapi.yaml) header error table.
- **Trạng thái:** **`Closed`** (commit `fb53200`).
- **Mô tả:** `6` mã lỗi đang được backend trả về nhưng không có trong bảng mã lỗi của `openapi.yaml`: `USER_NOT_FOUND`, `BILLING_PERIOD_NOT_FOUND`, `CAMPAIGN_NOT_FOUND`, `CONFLICT`, `INVALID_STATE_TRANSITION`, `HTTP_ERROR`. Đã bổ sung đầy đủ vào bảng lỗi hợp đồng.

#### Cách tái hiện
1. Đối chiếu tập mã lỗi `AppAPIException` trong `backend/app/` với bảng lỗi đầu tệp `docs/openapi.yaml`.
2. **Thực tế trước bản vá:** Thiếu `6` mã trên (cộng `ACCOUNT_DISABLED` và `INTERNAL_SERVER_ERROR` đã chuẩn hóa ở lỗi #04, #05).

---

### BUG_API_US_32_DOC_AUDIT_04_TZ_UNSPECIFIED_08

#### Khái quát lỗi
- **Phân loại:** Mơ hồ hợp đồng múi giờ (`P1`).
- **Nguồn gốc:** `US-32` (`GET /api/v1/audit-logs`, `DOC-AUDIT-04`).
- **Trạng thái:** **`Closed`** (commit `74b984a`, `fb53200`).
- **Mô tả:** [audit_logs.py](../../../backend/app/routers/audit_logs.py) ghép `datetime` naive phụ thuộc `TimeZone` phiên DB; [openapi.yaml](../../openapi.yaml) chưa ghi rõ quy ước `UTC` hay `UTC+7` cho tham số `from`/`to`. Đã chốt `Asia/Ho_Chi_Minh (UTC+7)` ở cả hai tầng (trên PostgreSQL truyền `tzinfo=UTC+7` tường minh).

#### Cách tái hiện
1. Lọc `GET /api/v1/audit-logs?from=2026-11-02&to=2026-11-04` trên phiên DB có múi giờ khác `UTC+7`.
2. **Thực tế trước bản vá:** Kết quả phụ thuộc `SHOW TimeZone` của phiên kết nối DB.

---

### BUG_API_ALL_EXTRA_RESPONSE_FIELDS_09

#### Khái quát lỗi
- **Phân loại:** Lệch schema phản hồi (`P1`).
- **Nguồn gốc:** `/residents/*`, `/users`, `/users/{userId}/reset-password`.
- **Trạng thái:** **`Closed`** (commit `fb53200`).
- **Mô tả:** API trả thêm `is_deleted` (đang được Frontend dùng) trên `Resident` và `temp_password` (alias tương thích ngược) trên `UserWithTempPassword` / `TempPassword`, nhưng `docs/openapi.yaml` chưa khai báo. Đã cập nhật schema trong `openapi.yaml` để không phá vỡ Frontend.

#### Cách tái hiện
1. So sánh `app.openapi()` và `docs/openapi.yaml` ở các schema phản hồi 2xx.
2. **Thực tế trước bản vá:** Phát sinh `5` diff top-level response fields.

---

### BUG_API_ALL_PATH_PARAM_AND_HEALTH_10

#### Khái quát lỗi
- **Phân loại:** Lệch hợp đồng đường dẫn & response (`P2`).
- **Nguồn gốc:** `15` ops (`11` paths) tại `residents.py`, `temporary_stays.py`, `portal.py`, `service_providers.py`; `GET /api/v1/health`; `34` op thiếu `400`.
- **Trạng thái:** **`Closed`** (commit `fb53200`).
- **Mô tả:** Tên path param lệch (`{resident_id}`/`{household_id}`/`{stay_id}`/`{absence_id}`/`{request_id}`/`{settlement_id}` vs `{id}`), `GET /api/v1/health` nằm ngoài `openapi.yaml`, và `34` param/mutation op thiếu response `400`. Đã đồng bộ `15/15` route về `{id:int}`, thêm `/health` (`HealthResponse`, `operationId: healthCheck`), thêm `400 BadRequest` cho `34/34` op, và cập nhật `test_contract_drift.py` (`133` ops).

#### Cách tái hiện
1. Chạy script so sánh `app.openapi()` ↔ `docs/openapi.yaml`.
2. **Thực tế trước bản vá:** `15` path param mismatch, `1` route ngoài contract, `34` op thiếu `400`.

---

### BUG_API_US_01_VALIDATION_CONSTRAINTS_11

#### Khái quát lỗi
- **Phân loại:** Lệch biên validation (`P2`).
- **Nguồn gốc:** `ApartmentCreate`, `ApartmentUpdate`, `ExemptionCreate`.
- **Trạng thái:** **`Closed`** (commit `fb53200`).
- **Mô tả:** Pydantic backend siết `floor <= 32767`, `area_m2 ∈ [0.01, 999999.99]`, `discount_value >= 0.01` nhưng [openapi.yaml](../../openapi.yaml) chưa ghi giới hạn tương ứng. Đã bổ sung `minimum`/`maximum` vào `openapi.yaml`.

#### Cách tái hiện
1. So sánh ràng buộc `Field(...)` tại `apartment.py`, `fee.py` với `docs/openapi.yaml`.
2. **Thực tế trước bản vá:** `openapi.yaml` không ghi `maximum` cho `floor`/`area_m2` và ghi `exclusiveMinimum: true` từ `0` thay vì `>= 0.01`.

---

### BUG_QA_ALL_HARDCODED_DB_PASSWORD_12

#### Khái quát lỗi
- **Phân loại:** Vệ sinh bảo mật mã kiểm thử (`P2`).
- **Nguồn gốc:** [test_ipc_multiworker.py](../../../backend/tests_system/test_ipc_multiworker.py), [test_e2e_5_roles_playwright.py](../../../backend/tests_e2e/test_e2e_5_roles_playwright.py).
- **Trạng thái:** **`Closed`** (commit `74b984a`).
- **Mô tả:** Hai tệp kiểm thử chứa mật khẩu DB fallback hardcoded trong `os.getenv("POSTGRES_PASSWORD", ...)`. Đã bỏ giá trị mặc định và dùng `pytest.skip(...)` khi thiếu biến môi trường.

#### Cách tái hiện
1. Kiểm tra hàm `_pg_creds()` trong `test_ipc_multiworker.py` và fixture `fullstack_servers` trong `test_e2e_5_roles_playwright.py`.
2. **Thực tế trước bản vá:** Gán cứng chuỗi mật khẩu mặc định trong mã nguồn.

---

### BUG_QA_US_31_STALE_FOUR_ROLE_TEST_13

#### Khái quát lỗi
- **Phân loại:** Kiểm thử lỗi thời & dư thừa (`P2`).
- **Nguồn gốc:** [test_us31_role_management.py](../../../backend/tests/test_us31_role_management.py), [test_us30_users.py](../../../backend/tests/test_us30_users.py), [test_us32_audit_log.py](../../../backend/tests/test_us32_audit_log.py), [test_us45_system_backups.py](../../../backend/tests/test_us45_system_backups.py).
- **Trạng thái:** **`Closed`** (commit `4319069`).
- **Mô tả:** `test_us31_role_management.py` còn test tên/mô tả theo mô hình 4 vai trò (`test_09_list_roles_exact_four_standard_roles`), và 4 tệp trên phình tới `302` hàm test (`3,974` dòng) do tách 1 assertion thành 1 hàm. Đã tinh gọn về `26` hàm (`765` dòng) theo mô hình 5 vai trò SoD, gắn `AC-xx.y`, giữ nguyên độ phủ (`audit_logs 100%`, `roles 100%`, `users 96%`, `system 96%`).

#### Cách tái hiện
1. Rà soát số hàm và mô tả vai trò trong 4 tệp trên tại baseline `a2a4afb`.
2. **Thực tế trước bản vá:** `302` hàm test, lặp kiểm tra RBAC/token ở từng tệp và giữ nhãn 4 vai trò cũ.
