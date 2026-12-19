# THIẾT KẾ VÀ KẾT QUẢ KIỂM THỬ HỘP ĐEN (BLACK-BOX TEST DESIGN)

> **Ghi chú đối chiếu:** Số liệu gốc ghi nhận ở mốc `PG18` (`a2a4afb`). Kết quả tái xác minh mới nhất trên Docker `postgres:16` (`4997a15`): `pytest --pg` `1.225/1.225` (sau tinh gọn test, `C0 = 94.69%`, `backup_service 95%`), IPC `01/01b/02/04 PASS`, Locust `1.709 reqs / 0 lỗi / p95 = 290ms`, Playwright E2E `5/5 PASS` (`71.87s`). Phán quyết UAT chính thức xem tại `docs/tests/ACCEPTANCE_TEST.md`.

## Phiên bản hiện tại
`v1.1`

---

## Nội dung

### 1. Thông tin chung & Phạm vi Kiểm thử Hộp đen

- **Người thực hiện (QA độc lập):** QA Agent
- **Ngày lập:** `2026-12-18`
- **Phương pháp tiếp cận:** **Kiểm thử Hộp đen thuần HTTP** — toàn bộ ca kiểm thử được thiết kế độc lập từ đặc tả nghiệp vụ ([docs/specs/](../../specs/)), hợp đồng API ([openapi.yaml](../../openapi.yaml)) và Ma trận truy vết ([RTM.md](../RTM.md)), thực thi duy nhất qua giao diện HTTP (`TestClient`) mà không gọi trực tiếp hàm dịch vụ nội bộ.
- **Phạm vi User Story trọng tâm (`18` US vùng kiểm thử mỏng):** `US-01`, `US-02`, `US-03`, `US-09`, `US-11`, `US-12`, `US-13`, `US-15`, `US-16`, `US-21`, `US-22`, `US-23`, `US-25`, `US-26`, `US-27`, `US-34`, `US-35`, `US-40`, `US-41`, `US-42`, `US-43`.
- **Bộ mã nguồn kiểm thử tự động:** [test_blackbox_thin_areas.py](../../../backend/tests/test_blackbox_thin_areas.py) (`18` kịch bản tự động theo `4` kỹ thuật kiểm thử hộp đen chuẩn).
- **Kết quả thực thi trên 2 hệ quản trị CSDL (sau khi vá & kiểm thử lại `BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`):**
  - **SQLite (`pytest`):** **`18 passed, 0 failed`** (`100%` đạt trên toàn bộ `18` kịch bản hộp đen).
  - **PostgreSQL 18 (`pytest --pg`):** **`18 passed, 0 failed`** — xác minh trực tiếp trên toàn bộ trigger, view (`v_expiring_stays`, `v_household_debt`, `v_household_credit`) và ràng buộc toàn vẹn từ [01_schema.sql](../../../database/01_schema.sql).
- **Lỗi thực tế phát hiện & đã xử lý qua Kiểm thử Hộp đen:** **`2` lỗi nghiệp vụ thật** (`BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`) thuộc phân hệ Quỹ đóng góp tự nguyện (`US-40`), đã được lập báo cáo tại [BUG_SPRINT_4_ROUND_1.md](../../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md), vá trên nhánh `fix/sprint4-blackbox-donation-bugs` và kiểm thử lại đạt (`Closed`).

---

### 2. Kỹ thuật 1 — Phân vùng Tương đương (Equivalence Partitioning — EP)

#### 2.1. Bảng thiết kế các lớp tương đương hợp lệ & không hợp lệ

| Mã ca | US / Endpoint | Đối tượng phân vùng | Phân vùng hợp lệ (Valid EP) | Phân vùng không hợp lệ (Invalid EP) | Mã HTTP / Kết quả xác minh |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **EP-01** | `US-01`, `US-02`<br>`POST/PATCH /apartments`, `POST/PATCH /households`, `PUT /households/{id}/head` | Dữ liệu căn hộ, hộ gia đình & đổi chủ hộ | • `code` duy nhất, `floor >= 0`, `area_m2 >= 0.01`, `address` không rỗng.<br>• Cập nhật diện tích (`82.5 m²`), email hợp lệ, thêm thành viên & đổi chủ hộ mới. | • `floor = -1`, `area_m2 = 0`, `address = "   "` (`400`).<br>• Trùng `code` căn hộ / `household_code` (`409`).<br>• `contact_email = "not-an-email"` (`400`).<br>• Vai trò `ACCOUNTANT` tạo căn hộ (`403`). | **Đạt** (`test_ep_us01_us02_apartments_and_households`) |
| **EP-02** | `US-12`, `US-13`<br>`POST/PATCH /fee-types`, `POST /fee-types/{id}/deactivate` | Danh mục khoản thu & ngừng áp dụng mềm | • Tạo khoản thu `MANAGEMENT` (`PER_M2`), cập nhật tên & đơn vị tính.<br>• Ngừng áp dụng mềm chuyển `INACTIVE` (lũy đẳng, không xóa vật lý theo `AC-13.1`). | • `BQT` tạo khoản thu (`403`).<br>• Trùng mã khoản thu (`409`).<br>• `PER_VEHICLE` thiếu `vehicle_type` (`400`).<br>• `due_day = 0`, `due_day = 32` (`400`).<br>• `provider_id = 999999` không tồn tại (`400`); ngừng ID không tồn tại (`404`). | **Đạt** (`test_ep_us12_us13_fee_types_catalog`) |
| **EP-03** | `US-23`<br>`GET /search` | Tìm kiếm Omnibox tiếng Việt & phân quyền `NFR-011` | • Từ khóa có dấu (`"Đặng Minh Phương"`) và không dấu (`"dang minh phuong"`) đều khớp nhân khẩu với `BQT`.<br>• Chuỗi ký tự wildcard SQL (`"%%__"`) được escape an toàn, trả danh sách rỗng (`200`). | • Chuỗi rỗng / chỉ khoảng trắng (`"   "`) $\rightarrow$ `400`.<br>• Vai trò `TREASURER`, `ADMIN` bị chặn (`403`).<br>• `ACCOUNTANT` tìm tên cư dân không được trả thực thể `RESIDENT` (`NFR-011`). | **Đạt** (`test_ep_us23_omnibox_search_partitions_and_nfr011`) |
| **EP-04** | `US-35`<br>`9` endpoint Portal Tài chính + Quỹ & **IDOR** | Quyền truy cập dữ liệu riêng tư theo hộ cư dân | • Hộ A truy cập đủ `9` endpoint `/portal/invoices`, `/invoices/{id}`, `/invoices/{id}/notice` (PDF), `/payments`, `/payments/{id}/receipt` (PDF), `/utility-readings`, `/utility-bills`, `/utility-payments`, `/utility-payments/{id}/receipt` (PDF) + `/donations/{id}/receipt` (PDF) $\rightarrow$ đều `200`, tệp PDF bắt đầu bằng `%PDF-`. | • **IDOR:** Hộ B truy cập bất kỳ hóa đơn, giấy báo PDF, biên lai phí quản lý, biên lai thu hộ hay phiếu đóng góp của Hộ A $\rightarrow$ đều bị chặn **`403 FORBIDDEN`** trên `5/5` đường dẫn.<br>• `BQT`, `ACCOUNTANT`, `ADMIN` gọi `/portal/invoices` $\rightarrow$ `403`. | **Đạt** (`test_ep_us35_resident_portal_all_9_endpoints_and_idor`) |

---

### 3. Kỹ thuật 2 — Phân tích Giá trị Biên (Boundary Value Analysis — BVA)

#### 3.1. Bảng thiết kế và kết quả kiểm chứng các điểm biên nghiệp vụ

| Mã ca | US / Endpoint | Biến & Quy tắc biên (SSOT) | Các điểm giá trị biên kiểm thử | Kỳ vọng | Thực tế (PG18 & SQLite) |
| :-: | :--- | :--- | :--- | :--- | :-: |
| **BVA-01** | `US-09`<br>`GET /temporary-stays/expiring` | Ngưỡng `end_date - current_date <= 15` trong `v_expiring_stays` (`AC-09.1`, `AC-09.2`) | • `end_date = today - 1` (`days_left = -1`, quá hạn)<br>• `end_date = today + 14` (trong ngưỡng)<br>• `end_date = today + 15` (**biên trên đúng ngưỡng**)<br>• `end_date = today + 16` (**ngoài ngưỡng +1**) | Có mặt `-1` (`is_overdue=true`, `days_overdue=1`), `+14`, `+15`; **loại trừ** `+16`; `ACCOUNTANT` bị chặn `403`. | **Đạt** (`test_bva_us09_expiring_stays_14_15_16_and_overdue_minus1`) |
| **BVA-02** | `US-15`, `US-21`<br>`GET /reports/debt` | Mốc quá hạn `OVERDUE`: `today > due_date` | • `due_date = today - 1` (quá hạn 1 ngày)<br>• `due_date = today` (**biên đúng hạn**)<br>• `due_date = today + 1` (chưa tới hạn) | `overdue_only=true` chỉ trả hóa đơn `today - 1` (`OVERDUE`, `days_overdue=1`); `today` & `today + 1` giữ trạng thái `UNPAID` (`days_overdue=0`). | **Đạt** (`test_bva_us15_us21_invoice_overdue_boundary_and_debt_report`) |
| **BVA-03** | `US-27`<br>`GET /reports/demographics` | `4` nhóm tuổi thường trú: `0-5`, `6-17`, `18-59`, `60+` (`AC-27.1`) | • `3` cặp biên chính xác: **`5` vs `6`**, **`17` vs `18`**, **`59` vs `60`** tuổi (+ chủ hộ `35` tuổi)<br>• Đối chứng loại trừ: `1` đã xóa mềm (`70` tuổi), `1` `CHUYEN_DI` (`65` tuổi), `1` tạm trú (`25` tuổi) | `total_residents = 7`; `0-5: 1`, `6-17: 2`, `18-59: 3`, `60+: 1`; loại trừ đủ 3 bản ghi ngoài thường trú; `ACCOUNTANT`/`ADMIN`/`TREASURER` nhận `403`. | **Đạt** (`test_bva_us27_demographics_4_age_group_boundaries_5_6_17_18_59_60`) |
| **BVA-04a** | `US-40`<br>`POST /donation-campaigns`, `POST /donations` | Biên hợp lệ thời hạn đợt vận động (`start_date <= end_date`) | • `end_date = start_date - 1` (biên sai)<br>• `end_date = today` (**biên đúng ngày kết thúc**)<br>• `end_date = today + 1` (còn hạn 1 ngày) | `end_date < start_date` $\rightarrow$ `400`; `end_date == today` và `today + 1` đều nhận đóng góp `201`. | **Đạt** (`test_bva_us40_donation_campaign_end_date_boundaries`) |
| **BVA-04b** | `US-40`<br>`POST /donations` | Biên quá hạn đợt vận động (`AC-40.2`: `end_date < today`) | • `start_date = today - 10`, **`end_date = today - 1`** (quá hạn đúng 1 ngày) | Từ chối đóng góp mới (`409 CAMPAIGN_CLOSED` hoặc `400`). | **Đã sửa & Đạt** *(phát hiện `BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, retest `409` PASS trên PG18)* |
| **BVA-05** | `US-11`, `US-25`, `US-26`, `US-42`<br>`GET /reports/*?format=xlsx\|pdf` | Biên tỷ lệ thu `0%` / `100%`, loại trừ phiếu hủy & khớp 100% tệp xuất | • Kỳ chưa thu (`0.0%`) $\rightarrow$ thu đủ (`100.0%`)<br>• Hủy biên lai `250.000 đ` & hủy phiếu quyên góp `75.000 đ`<br>• Parse thực tế `5` tệp `.xlsx` bằng `openpyxl` & kiểm header `4` tệp `.pdf` | Doanh thu `250.000 đ`, quyết toán `100.000 đ` (không chứa `75.000 đ` đã hủy); số liệu đọc trực tiếp từ `.xlsx` khớp 100% JSON; mọi PDF hợp lệ (`%PDF-`). | **Đạt** (`test_bva_us11_25_26_42_reports_zero_100_cancelled_and_xlsx_pdf_parity`) |

---

### 4. Kỹ thuật 3 — Bảng Quyết định (Decision Table — DT)

#### 4.1. `US-03` — Ngừng hoạt động hộ gia đình (`POST /api/v1/households/{id}/deactivate`)

| Điều kiện / Hành động | R1 (Sạch) | R2a | R2b | R2c (Đóng có nợ) | R3a | R3b | R3c (Đóng có dư) | R4 (Đã đóng) | R5 (Sai quyền) |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Vai trò là `BQT` | Y | Y | Y | Y | Y | Y | Y | Y | **N** (`ACCOUNTANT`) |
| Hộ đang `ACTIVE` | Y | Y | Y | Y | Y | Y | Y | **N** (`INACTIVE`) | Y |
| Còn công nợ (`total_debt > 0`) | N | **Y** | **Y** | **Y** | N | N | N | — | — |
| Còn số dư có (`credit_balance > 0`) | N | N | N | N | **Y** | **Y** | **Y** | — | — |
| `confirm_with_debt` | F | F | F | **T** | F | T | F | T | T |
| `confirm_with_balance` | F | F | T | F | F | F | **T** | T | F |
| **Mã HTTP trả về** | **`200`** | **`409`** | **`409`** | **`200`** | **`409`** | **`409`** | **`200`** | **`409`** | **`403`** |
| **Hành động phụ** | Chuyển `INACTIVE` & tự khóa tài khoản cư dân | Chặn | Chặn | Chuyển `INACTIVE` | Chặn | Chặn | Chuyển `INACTIVE` | Chặn | Chặn |

- **Ánh xạ & kết quả:** `TestBlackboxDecisionTable::test_decision_table_us03_deactivate_household_matrix` — **Đạt `100%` trên cả 9 luật (`R1..R5`)**.

#### 4.2. `US-40` & `US-41` — Phân quyền kênh thu, hiển thị đợt & hủy phiếu đóng góp

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 | R9 | R10 |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Thao tác | `POST /donations` | `POST /donations` | `POST /donations` | `POST /donations` | `POST /donations` | `POST /cancel` | `POST /cancel` | `POST /cancel` | `GET /receipt` | `GET /campaigns` |
| Vai trò | `TREASURER` | `ACCOUNTANT` | `ACCOUNTANT` | `ACCOUNTANT` | `BQT`/`ADMIN` | `TREASURER` | `ACCOUNTANT` | `ACCOUNTANT` | `ACCOUNTANT` | `TREASURER` |
| Kênh / Trạng thái | `CASH` (đợt `ACTIVE`) | `CASH` | `BANK_TRANSFER` thiếu `note` | `BANK_TRANSFER` đủ `note` | `CASH` | Phiếu `VALID` | Phiếu `VALID` | Phiếu đã `CANCELLED` | Phiếu đã `CANCELLED` | Có đợt `ACTIVE` & `CLOSED` |
| **Kỳ vọng** | **`201`** (`QT...`) | **`403`** | **`400`** | **`201`** | **`403`** | **`403`** | **`200`** | **`409`** | **`409`** | Chỉ thấy `ACTIVE` |
| **Thực tế** | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | Đạt | **Đã sửa & Đạt (`BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`)** |

- **Ánh xạ:** `test_decision_table_us41_donations_role_channel_status_matrix` (**Đạt `R1..R9`**) & `test_decision_table_us40_treasurer_lists_only_active_campaigns` (**Đã sửa & Đạt `R10` trên PG18**).

#### 4.3. `US-22` — Hủy biên lai thu tiền (`POST /api/v1/payments/{id}/cancel`)

| Điều kiện / Hành động | R1 (Sai quyền) | R2 (Thiếu lý do) | R3 (Hợp lệ) | R4 (Hủy lặp) | R5 (Credit đã tiêu dùng kỳ sau) |
| :--- | :-: | :-: | :-: | :-: | :-: |
| Vai trò là `ACCOUNTANT` | N (`TREASURER`) | Y | Y | Y | Y |
| Trạng thái biên lai | `VALID` | `VALID` | `VALID` | `CANCELLED` | `VALID` (có `credit_amount > 0`) |
| `cancel_reason` không rỗng | Y | **N** (`"   "`) | Y | Y | Y |
| Số dư có đã bị khấu trừ ở kỳ sau | N | N | N | — | **Y** |
| **Mã HTTP kỳ vọng & thực tế** | **`403`** (Đạt) | **`400`** (Đạt) | **`200`** (Đạt) | **`409`** (Đạt) | **`409`** (Đạt) |

- **Ánh xạ:** `TestBlackboxDecisionTable::test_decision_table_us22_cancel_payment_matrix` — **Đạt `5/5` luật**.

#### 4.4. `US-43` — Trang chủ điều hành & Bảo vệ dữ liệu cá nhân (`GET /api/v1/dashboard`, `NFR-011`)

| Vai trò gọi `/dashboard` | Tham số `billing_period_id` | Mã HTTP | KPI tài chính (`total_debt`, `collection_rate_pct`) | `5` trường dân cư (`total_households`, `total_residents`, `pending_change_requests`, `expiring_stays_count`, `expiring_stays`) | Kết quả |
| :---: | :---: | :-: | :-: | :--- | :-: |
| `BQT` | Hợp lệ / mặc định | **`200`** | Trả đầy đủ | Trả đầy đủ giá trị khác `null` | **Đạt** |
| `ACCOUNTANT` | Hợp lệ / mặc định | **`200`** | Khớp tuyệt đối với `BQT` | **Cả `5/5` trường bắt buộc là `null`** (`NFR-011`) | **Đạt** |
| `BQT` | `999999` (không tồn tại) | **`404`** | — | — | **Đạt** |
| `ADMIN`, `TREASURER`, `RESIDENT` | Mặc định | **`403`** | Chặn truy cập | Chặn truy cập | **Đạt** |

- **Ánh xạ:** `TestBlackboxDecisionTable::test_decision_table_us43_dashboard_role_and_nfr011_matrix` — **Đạt `100%`**.

---

### 5. Kỹ thuật 4 — Kiểm thử Chuyển Trạng thái (State Transition Testing — ST)

#### 5.1. `US-16` — Vòng đời Miễn giảm phí (`FeeExemption`)

```mermaid
stateDiagram-v2
    [*] --> PENDING: ACCOUNTANT tạo đề xuất (201)
    PENDING --> ACTIVE: BQT duyệt POST /approve (200)
    ACTIVE --> REVOKED: BQT thu hồi POST /revoke (200)
    PENDING --> PENDING: ACCOUNTANT tự duyệt (403)
    ACTIVE --> ACTIVE: BQT duyệt lặp (409)
    REVOKED --> REVOKED: BQT duyệt lại / thu hồi lặp (409)
```

| Trạng thái nguồn | Sự kiện / Hành động | Trạng thái đích | Mã HTTP | Kết quả |
| :---: | :--- | :---: | :-: | :-: |
| `[*]` | `ACCOUNTANT` gọi `POST /fee-exemptions` | `PENDING` | `201` | Đạt |
| `PENDING` | `ACCOUNTANT` gọi `POST /approve` *(bất hợp lệ — SoD)* | `PENDING` | `403` | Đạt |
| `PENDING` | `BQT` gọi `POST /approve` | `ACTIVE` | `200` | Đạt |
| `ACTIVE` | `BQT` gọi `POST /approve` lặp lại *(bất hợp lệ)* | `ACTIVE` | `409` | Đạt |
| `ACTIVE` | `BQT` gọi `POST /revoke` kèm `reason` | `REVOKED` | `200` | Đạt |
| `REVOKED` | `BQT` gọi `POST /approve` hoặc `POST /revoke` *(bất hợp lệ)* | `REVOKED` | `409` | Đạt |

- **Ánh xạ:** `TestBlackboxStateTransition::test_state_transition_us16_fee_exemption_lifecycle` — **Đạt**.

#### 5.2. `US-34` — Vòng đời Đề nghị chỉnh sửa hồ sơ (`ProfileChangeRequest`)

```mermaid
stateDiagram-v2
    [*] --> PENDING: RESIDENT gửi POST /portal/change-requests (201)
    PENDING --> APPROVED: BQT PUT /approve (200)
    PENDING --> REJECTED: BQT PUT /reject kèm reject_reason (200)
    PENDING --> PENDING: RESIDENT tự duyệt (403) / reject_reason rỗng (400)
    APPROVED --> APPROVED: Duyệt lặp / Từ chối sau duyệt (409)
    REJECTED --> REJECTED: Từ chối lặp / Duyệt sau từ chối (409)
```

| Trạng thái nguồn | Sự kiện / Hành động | Trạng thái đích | Mã HTTP | Kết quả |
| :---: | :--- | :---: | :-: | :-: |
| `[*]` | `RESIDENT` gửi `POST /portal/change-requests` | `PENDING` | `201` | Đạt |
| `PENDING` | `RESIDENT` tự gọi `PUT /approve` *(bất hợp lệ)* | `PENDING` | `403` | Đạt |
| `PENDING` | `BQT` gọi `PUT /approve` | `APPROVED` | `200` | Đạt |
| `APPROVED` | `BQT` gọi `PUT /approve` hoặc `PUT /reject` *(bất hợp lệ)* | `APPROVED` | `409` | Đạt |
| `PENDING` | `BQT` gọi `PUT /reject` với `reject_reason = "   "` *(bất hợp lệ)* | `PENDING` | `400` | Đạt |
| `PENDING` | `BQT` gọi `PUT /reject` có lý do hợp lệ | `REJECTED` | `200` | Đạt |
| `REJECTED` | `BQT` gọi `PUT /reject` hoặc `PUT /approve` *(bất hợp lệ)* | `REJECTED` | `409` | Đạt |

- **Ánh xạ:** `TestBlackboxStateTransition::test_state_transition_us34_profile_change_request_lifecycle` — **Đạt**.

#### 5.3. `US-40` — Vòng đời Đợt vận động quyên góp (`DonationCampaign`)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: ACCOUNTANT tạo POST /donation-campaigns (201)
    ACTIVE --> CLOSED: ACCOUNTANT đóng POST /close (200)
    ACTIVE --> ACTIVE: TREASURER đóng trái quyền (403)
    CLOSED --> CLOSED: Đóng lặp (409) / Đóng góp vào đợt CLOSED (409)
```

- **Ánh xạ:** `TestBlackboxStateTransition::test_state_transition_us40_donation_campaign_lifecycle` — **Đạt** (`ACTIVE → CLOSED` `200`, `TREASURER` đóng `403`, đóng lặp `409`, quyên góp vào đợt `CLOSED` `409`).

---

### 6. Tổng hợp Phát hiện Lỗi & Kết quả Kiểm thử Hồi quy

#### 6.1. Lỗi mới phát hiện từ Kiểm thử Hộp đen (đã ghi nhận tại [BUG_SPRINT_4_ROUND_1.md](../../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md))

| Mã lỗi | US / AC | Kỹ thuật phát hiện | Mức độ | Tóm tắt nguyên nhân gốc | Trạng thái |
| :---: | :---: | :--- | :-: | :--- | :-: |
| **`BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`** | `US-40` (`AC-40.2`) | **BVA** (`end_date = today - 1`) | `Medium / P1` | `create_donation` ([donations.py](../../../backend/app/routers/donations.py#L537-L553)) chỉ kiểm `status == "CLOSED"`, bỏ sót `campaign.end_date < today`. | **`Closed`** *(retest PG18 đạt)* |
| **`BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`** | `US-40` (`UC-40`) | **Decision Table** (`TREASURER`) | `Low / P2` | `list_campaigns` ([donations.py](../../../backend/app/routers/donations.py#L179-L217)) không lọc `status == "ACTIVE"` khi người gọi là `TREASURER`. | **`Closed`** *(retest PG18 đạt)* |

#### 6.2. Xác minh Kiểm thử Hồi quy toàn hệ thống
- Toàn bộ `18/18` ca kiểm thử Hộp đen và các cụm liên quan (`test_us40_41_donations.py`, `test_us11_24_27_35_42_43_reports_portal.py`, `test_integration_e2e_workflows.py`) đạt **`100% PASSED`** (`0 failed`) trên cả SQLite (`34/34`) và PostgreSQL 18 (`28/28`).

---

## Danh sách chỉnh sửa

| Phiên bản | Ngày | Người thực hiện | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v1.0` | `2026-12-18` | QA Agent | Ban hành tài liệu Thiết kế & Kết quả Kiểm thử Hộp đen cho `18` US vùng kiểm mỏng theo đủ `4` kỹ thuật chuẩn (EP, BVA, Decision Table, State Transition), ánh xạ 1-1 tới `18` kịch bản trong `test_blackbox_thin_areas.py` (xác minh trên SQLite & PostgreSQL 18) và tổng hợp `2` lỗi nghiệp vụ mới phát hiện (`BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`). |
| `v1.1` | `2026-12-18` | QA Agent | Cập nhật kết quả kiểm thử lại sau khi vá `BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07` và `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08` trên nhánh `fix/sprint4-blackbox-donation-bugs`: `18/18` kịch bản Hộp đen đạt `PASSED` trên cả SQLite và PostgreSQL 18 (`2/2` lỗi chuyển trạng thái `Closed`). |
