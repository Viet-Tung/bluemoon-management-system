# BÁO CÁO KIỂM THỬ NGHIỆM THU (USER ACCEPTANCE TESTING — UAT)

## Phiên bản hiện tại
`v1.4`

---

## Nội dung

### 1. Thông tin chung & Mục tiêu Nghiệm thu

- **Dự án:** Hệ thống Quản lý Chung cư BlueMoon (`BlueMoon Management System` — Nhóm 18, IT3180)
- **Người lập (QA Verification / Tester độc lập):** QA Agent
- **Ngày đánh giá nghiệm thu:** `2026-12-18`
- **Phạm vi nghiệm thu:** Toàn bộ **`47` User Story (`150` Story Points, `150` Acceptance Criteria)**, **`133` API operations** ([openapi.yaml](../openapi.yaml)), **`33` bảng & `5` views** ([01_schema.sql](../../database/01_schema.sql)), **`25` màn hình Frontend** (`frontend/src/pages/`) và các yêu cầu phi chức năng (`NFR-001` đến `NFR-011`) theo [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`).
- **Tài liệu bằng chứng kiểm thử liên kết:**
  1. Ma trận Truy vết Yêu cầu: [RTM.md](RTM.md) (`v1.2`)
  2. Kiểm thử Hộp trắng, CFG & Độ phủ: [details/WHITEBOX_CFG_COVERAGE.md](details/WHITEBOX_CFG_COVERAGE.md) (`v1.0`)
  3. Kiểm thử Hộp đen (EP, BVA, DT, ST): [BLACKBOX_DESIGN.md](details/BLACKBOX_DESIGN.md) (`v1.1`)
  4. Kiểm thử Hệ thống (IPC, Load & E2E): [SYSTEM_TEST.md](details/SYSTEM_TEST.md) (`v1.1`)
  5. Nhật ký Lỗi & Kiểm thử lại: [BUG_SPRINT_4_ROUND_1.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md), [BUG_SPRINT_4_ROUND_2.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_2.md)

---

### 2. Bảng Tổng hợp Bằng chứng Kiểm thử qua `5` Tầng Chất lượng

| Tầng kiểm thử | Bộ công cụ / Tệp kiểm thử | Số liệu thực thi đã xác minh | Mức độ đạt |
| :--- | :--- | :--- | :-: |
| **1. Truy vết SSOT & Hợp đồng API** | `Schemathesis 4.36.2` (`38.582` ca live HTTP 5 vai trò) + [test_schema_conformance.py](../../backend/tests/test_schema_conformance.py) | `100%` truy vết (`47/47 US`, `150/150 AC`, `133/133 API`, `33/33 bảng`, `25/25 trang FE`); `0` HTTP `500`, `0` lỗi JSON Schema `ST108` sau kiểm thử lại | **Đạt** *(còn 1 lỗi tài liệu `BUG_API_ALL_MISSING_400_RESPONSE_06`)* |
| **2. Hộp trắng, CFG & Bất biến** | `radon cc`, `pytest-cov`, `Hypothesis 6.176.1`, [test_unit_whitebox_branches.py](../../backend/tests/test_unit_whitebox_branches.py), [test_property_financial_invariants.py](../../backend/tests/test_property_financial_invariants.py) | **$C_0 = 94.73\%$** (`+4.50 pp`), **$C_1 = 83.41\%$** (`+8.73 pp`), tổng hợp `92.22%`; `4/4` hàm CFG đạt `100%` nhánh khả thi; **`17/17` bất biến `Hypothesis`** (`3.140` mẫu/CSDL, `0` phản ví dụ) | **Đạt** |
| **3. Hộp đen (EP, BVA, DT, ST)** | [test_blackbox_thin_areas.py](../../backend/tests/test_blackbox_thin_areas.py) (`18` kịch bản thuần HTTP) | **`18/18 PASSED`** trên cả SQLite và PostgreSQL 18 (sau khi vá & kiểm thử lại `BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`); xác minh đủ `9` endpoint Portal + IDOR `403` và parse khớp `.xlsx`/`.pdf` | **Đạt** |
| **4. Hệ thống (Product IPC & Chịu tải)** | [test_ipc_multiworker.py](../../backend/tests_system/test_ipc_multiworker.py) (`4` OS workers + PG18) & [locustfile.py](../../backend/tests_system/locustfile.py) (`30` users) | `Locust`: **`1.870` reqs, `0.00%` lỗi, `42.08` RPS, p95=`110ms`** vượt mọi ngưỡng `NFR-005`; Product IPC: **`5/5 PASSED`** (`2/2` lượt liên tiếp, `0` deadlock sau khi vá & đóng **`BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`**) | **Đạt** |
| **5. E2E Trình duyệt Full-stack** | [test_e2e_5_roles_playwright.py](../../backend/tests_e2e/test_e2e_5_roles_playwright.py) (`Playwright` Chromium) | **`5/5 PASSED`** cho đủ `5` vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `0` lỗi JS `pageerror`, `0` HTTP `5xx`, tải `.xlsx` thật qua trình duyệt không lỗi CORS | **Đạt** |

---

### 3. Đánh giá Nghiệm thu theo `4` Sprint Chức năng (`47` US — `150` AC)

| Sprint | Phạm vi nghiệp vụ | Số US / AC | Trạng thái UAT | Ghi chú bằng chứng |
| :---: | :--- | :-: | :-: | :--- |
| **Sprint 1** | Nền tảng bảo mật (`US-44..46`), Đăng nhập/Phân quyền 5 vai trò (`US-28..31`), Căn hộ/Hộ (`US-01..03`), Danh mục phí (`US-12..13`) | `12` US / `42` AC | **Đạt** | Đã bổ sung Hộp trắng (`backup_service` `97.5%` $C_0$, `86.8%` $C_1$), Hộp đen (`EP-01/02`, `DT US-03`), Backup/Restore PA B thực tế (`IPC-03`) và E2E trình duyệt. |
| **Sprint 2** | Nhật ký bất biến (`US-32`), Nhân khẩu & Import Excel (`US-04..06`), Xe & Tiện ích (`US-36..38`), Biểu giá/Miễn giảm (`US-14..16`), Tính phí & Giấy báo (`US-17, 47`), Omnibox (`US-23`) | `13` US / `46` AC | **Đạt** | `BUG_BE_US_32_AUDIT_TZ_OFFSET_01` (lệch múi giờ Audit Log) đã đóng (`Closed`); xác minh `Hypothesis` bậc thang & tuổi 14 `D-08`, BVA quá hạn, State Transition `US-16`, Omnibox p95=`130ms`. |
| **Sprint 3** | Cư trú & Báo cáo công an (`US-07..11`), Portal hồ sơ (`US-33..34`), Quầy thu/Biên lai/Công nợ/Hủy (`US-18..22`), Thu hộ NCC (`US-39`), Quỹ tự nguyện (`US-40..41`) | `15` US / `49` AC | **Đạt** | `BUG_BE_US_40_DONATION_EXPIRED_END_DATE_07`, `BUG_BE_US_40_CAMPAIGN_TREASURER_FILTER_08`, **`BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`** đều đã đóng (`Closed`); đã kiểm BVA `14/15/16` ngày (`US-09`), DT hủy biên lai (`US-22`), ST (`US-34`, `US-40`), thu hộ (`utilities.py` `90.3%` $C_1$) và xác minh `6` giao dịch FIFO đồng thời cùng `1` hộ không deadlock (`IPC-01b` **`PASSED`**). |
| **Sprint 4** | Báo cáo Doanh thu 3 luồng & Tiến độ kỳ (`US-24..25`), Xuất Excel/PDF (`US-26`), Nhân khẩu học 4 nhóm tuổi (`US-27`), Quyết toán quỹ (`US-42`), Dashboard (`US-43`), Portal Tài chính (`US-35`) | `7` US / `13` AC | **Đạt** | Toàn bộ 7 US mỏng đã được phủ dày: `revenue_report.py` đạt `98.9%` $C_0$ / `92.5%` $C_1$, `donation_settlement.py` `100%`, BVA `5/6-17/18-59/60` (`US-27`), `NFR-011` (`US-43`), đủ `9` endpoint Portal + IDOR `403` (`US-35`), parse `.xlsx`/`.pdf` thật khớp JSON và E2E trình duyệt. |

---

### 4. Đánh giá Yêu cầu Phi chức năng (`NFR`)

| Mã NFR | Yêu cầu phi chức năng | Kết quả kiểm chứng thực tế | Đánh giá |
| :---: | :--- | :--- | :-: |
| **NFR-001 / US-44** | Mã hóa mật khẩu `bcrypt`, JWT, khóa tài khoản 5 lần sai, nhật ký bất biến | Đã xác minh qua `test_us44_security.py`, `test_rbac_security_matrix.py`, `IPC-04` (`DEBUG=False`, CORS, `401` không lộ traceback) và `E2E-UI-01`. | **Đạt** |
| **NFR-005** | Hiệu năng đáp ứng (Omnibox $\le 1$s, Dashboard $\le 2$s, Báo cáo/Export $\le 3$s, Lập hóa đơn hàng loạt $\le 10$s) | `Locust` `30` user: Omnibox p95=`130ms`, Quầy thu p95=`81ms`, Dashboard p95=`100–120ms`, Xuất Excel p95=`140ms`; Lập hóa đơn `94` hộ $< 10$s. | **Đạt** |
| **NFR-010** | Khả năng chịu tải đồng thời nhiều người dùng & an toàn giao dịch ACID (`US-46`) | `Locust` `30` user: `1.870` reqs, `0%` lỗi, `42.08` RPS; toàn bộ `IPC-01`, `IPC-01b` (`6` FIFO cùng `1` hộ) và `IPC-02` (`8` `Idempotency-Key` song song) đạt **`100%`** (`5/5 PASSED`, `0` deadlock) sau khi đóng `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`. | **Đạt** |
| **NFR-011** | Tách biệt quyền riêng tư PII giữa `BQT`, `ACCOUNTANT`, `TREASURER`, `ADMIN`, `RESIDENT` | Xác minh chặt ở cả tầng API (`EP-03`, `EP-04` IDOR `403`, `DT US-43` 5 trường `null`) lẫn giao diện trình duyệt (`E2E-UI-01..05`). | **Đạt** |

---

### 5. Tổng hợp Trạng thái Lỗi & Ranh giới Miễn trừ `v1.0`

#### 5.1. Tổng kết lỗi Sprint 4 (`4` đợt kiểm định)

| Đợt báo cáo | Tài liệu | Đã đóng (`Closed`) | Đóng một phần (`Partially Closed`) | Đang mở (`Open`) |
| :---: | :--- | :-: | :-: | :-: |
| **Round 1** | [BUG_SPRINT_4_ROUND_1.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md) | **`9`** *(gồm `BUG_API_ALL_MISSING_400_RESPONSE_06` đã đóng ở `fb53200`)* | `0` | `0` |
| **Round 2** | [BUG_SPRINT_4_ROUND_2.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_2.md) | **`13`** *(đóng hoàn toàn `donations.idempotency_key UNIQUE` & `uq_service_providers_name_lower` ở PR #85 + đồng bộ BE)* | `0` | `0` |
| **Round 3 (FE)** | [BUG_SPRINT_4_ROUND_3.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_3.md) | **`6`** *(`BUG_FE_*_01..06`, PR #81: `b6767b0`, `27b4cbc`)* | `0` | `0` *(`1` hoãn sang `v1.1`: `TD-08`)* |
| **Round 4 (UX/Role)** | [BUG_SPRINT_4_ROUND_4.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_4.md) | **`6`** *(`2` BE tại PR #83 + `4` FE tại PR #86 `051503d`)* | `0` | `0` |

#### 5.2. Ranh giới loại trừ `v1.0`
- `8` hạng mục nợ kỹ thuật dài hạn **`TD-01..TD-08`** đã ghi nhận sang `v1.1` tại [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (nằm ngoài phạm vi chặn nghiệm thu `v1.0`).

---

### 6. Kết luận Nghiệm thu (UAT Verdict)

- **Phán quyết UAT:** **ĐẠT TOÀN DIỆN (`Full Go-Live Pass — Release v1.0 Ready`)**.
- **Cơ sở kết luận (tái xác minh trên Docker `postgres:16`, Database PR #85 `4f536dc`, Frontend PR #86 `5bfff62` & đồng bộ Backend):**
  - `docs/openapi.yaml` (`104` paths / `133` ops) khớp `app.openapi()` (`0` lệch `operationId`, `0` lệch `{id}`, `0` lệch response fields); `33` bảng DB ↔ `33` model (đã đồng bộ `donations.idempotency_key UNIQUE` và `uq_service_providers_name_lower`).
  - `pytest --pg -m "not system"`: `1.225/1.225` đạt (`C0 = 94.69%`, `backup_service = 95%`, `0` xfail, `0` skipped).
  - Frontend (`PR #81 + PR #86`, `5bfff62`): `tsc -b --noEmit` (`0` lỗi), `oxlint` (`0` cảnh báo / `0` lỗi trên `65` tệp), `vitest` **`15/15` tệp / `69/69` ca PASS** (coverage P0 vượt ngưỡng `>= 80%` Stmts / `>= 75%` Branch).
  - Product IPC (`4` OS Uvicorn workers, `DEBUG=False`): `IPC-01/01b/02/04` đạt (`0` deadlock); `IPC-03` đạt `pg_dump` + `.sha256` (bước `pg_restore` yêu cầu client `pg_restore` cùng major version với server PG).
  - Locust (`30` user, `45s`, Docker PG16, `1` worker): `1.709` reqs, `0` lỗi (`0.0%`), `38.51` RPS, `p95 = 290ms` *(đạt `NFR-005 <= 2.000ms`)*.
  - Playwright E2E `5` vai trò (`FastAPI :8000 + Vite :3000 + PG16`): `5/5 PASS`.
- **Tồn đọng mở (`Open` / `Partially Closed`):** **`0`** (`34/34` lỗi qua `4` đợt đã đóng `Closed`; `8` hạng mục dài hạn `TD-01..TD-08` theo dõi sang `v1.1`).

---

## Danh sách chỉnh sửa

### v1.0..v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phán quyết UAT | Chưa có báo cáo (`v1.0`) → `Full Go-Live Pass` (`v1.1`) | Ghi nhận kết quả 5 tầng và đóng `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09` | Mốc kiểm thử `PG18` (`a2a4afb`) |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phán quyết UAT | `Full Go-Live Pass` (`BUG_API_ALL_MISSING_400_RESPONSE_06` Open) | `Conditional Pass` (tổng hợp đủ Round 1–3, `TD-01..TD-08`, số đo Docker PG16 mới) | Kiểm định SSOT BE + FE & `4997a15` |
| Liên kết chi tiết | Trỏ phẳng `docs/tests/*.md` | Trỏ `docs/tests/details/*.md`, `docs/bugs/sprint_4/BUG_SPRINT_4_ROUND_1..3.md` | Tái cấu trúc `docs/tests/` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Trạng thái Round 3 (FE) & UAT Verdict | `7 Open` (`Pending FE Unit Tests & 2 DB UNIQUE Constraints`) | `6 Closed`, `1 Deferred (TD-08)`; chỉ còn chờ `2` ràng buộc `UNIQUE` phía DB | Nghiệm thu xanh PR #81 (`b6767b0`, `27b4cbc`, `9c8c30c`) |

### v1.4

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phán quyết UAT & tổng kết Round 2, 4 | `Conditional Pass` (`2 Partially Closed` DB) | **`Full Go-Live Pass (Release v1.0 Ready)`** (`0` lỗi mở, `34/34 Closed`) | PR #85 (DB), PR #86 (FE), đồng bộ `Donation.idempotency_key` & `ServiceProvider` race handling |
