# BÁO CÁO KIỂM THỬ NGHIỆM THU (USER ACCEPTANCE TESTING — UAT)

## Phiên bản hiện tại
`v1.1`

---

## Nội dung

### 1. Thông tin chung & Mục tiêu Nghiệm thu

- **Dự án:** Hệ thống Quản lý Chung cư BlueMoon (`BlueMoon Management System` — Nhóm 18, IT3180)
- **Người lập (QA Verification / Tester độc lập):** Nguyễn Việt Tùng (`TV2`)
- **Ngày đánh giá nghiệm thu:** `2026-12-18`
- **Phạm vi nghiệm thu:** Toàn bộ **`47` User Story (`150` Story Points, `150` Acceptance Criteria)**, **`132` API operations** ([openapi.yaml](../openapi.yaml)), **`33` bảng & `5` views** ([01_schema.sql](../../database/01_schema.sql)), **`25` màn hình Frontend** (`frontend/src/pages/`) và các yêu cầu phi chức năng (`NFR-001` đến `NFR-011`) theo [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`).
- **Tài liệu bằng chứng kiểm thử liên kết:**
  1. Ma trận Truy vết Yêu cầu: [RTM.md](RTM.md) (`v1.2`)
  2. Kiểm thử Hộp trắng, CFG & Độ phủ: [WHITEBOX_CFG_COVERAGE.md](WHITEBOX_CFG_COVERAGE.md) (`v1.0`)
  3. Kiểm thử Hộp đen (EP, BVA, DT, ST): [BLACKBOX_DESIGN.md](BLACKBOX_DESIGN.md) (`v1.1`)
  4. Kiểm thử Hệ thống (IPC, Load & E2E): [SYSTEM_TEST.md](SYSTEM_TEST.md) (`v1.1`)
  5. Nhật ký Lỗi & Kiểm thử lại: [BUG_SPRINT_4_ROUND_1.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md), [BUG_SPRINT_4_ROUND_2.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_2.md)

---

### 2. Bảng Tổng hợp Bằng chứng Kiểm thử qua `5` Tầng Chất lượng

| Tầng kiểm thử | Bộ công cụ / Tệp kiểm thử | Số liệu thực thi đã xác minh | Mức độ đạt |
| :--- | :--- | :--- | :-: |
| **1. Truy vết SSOT & Hợp đồng API** | `Schemathesis 4.36.2` (`38.582` ca live HTTP 5 vai trò) + [test_schema_conformance.py](../../backend/tests/test_schema_conformance.py) | `100%` truy vết (`47/47 US`, `150/150 AC`, `132/132 API`, `33/33 bảng`, `25/25 trang FE`); `0` HTTP `500`, `0` lỗi JSON Schema `ST108` sau kiểm thử lại | **Đạt** *(còn 1 lỗi tài liệu `BUG-S4-06`)* |
| **2. Hộp trắng, CFG & Bất biến** | `radon cc`, `pytest-cov`, `Hypothesis 6.176.1`, [test_unit_whitebox_branches.py](../../backend/tests/test_unit_whitebox_branches.py), [test_property_financial_invariants.py](../../backend/tests/test_property_financial_invariants.py) | **$C_0 = 94.73\%$** (`+4.50 pp`), **$C_1 = 83.41\%$** (`+8.73 pp`), tổng hợp `92.22%`; `4/4` hàm CFG đạt `100%` nhánh khả thi; **`17/17` bất biến `Hypothesis`** (`3.140` mẫu/CSDL, `0` phản ví dụ) | **Đạt** |
| **3. Hộp đen (EP, BVA, DT, ST)** | [test_blackbox_thin_areas.py](../../backend/tests/test_blackbox_thin_areas.py) (`18` kịch bản thuần HTTP) | **`18/18 PASSED`** trên cả SQLite và PostgreSQL 18 (sau khi vá & kiểm thử lại `BUG-S4-07`, `BUG-S4-08`); xác minh đủ `9` endpoint Portal + IDOR `403` và parse khớp `.xlsx`/`.pdf` | **Đạt** |
| **4. Hệ thống (Product IPC & Chịu tải)** | [test_ipc_multiworker.py](../../backend/tests_system/test_ipc_multiworker.py) (`4` OS workers + PG18) & [locustfile.py](../../backend/tests_system/locustfile.py) (`30` users) | `Locust`: **`1.870` reqs, `0.00%` lỗi, `42.08` RPS, p95=`110ms`** vượt mọi ngưỡng `NFR-005`; Product IPC: **`5/5 PASSED`** (`2/2` lượt liên tiếp, `0` deadlock sau khi vá & đóng **`BUG-S4-09`**) | **Đạt** |
| **5. E2E Trình duyệt Full-stack** | [test_e2e_5_roles_playwright.py](../../backend/tests_e2e/test_e2e_5_roles_playwright.py) (`Playwright` Chromium) | **`5/5 PASSED`** cho đủ `5` vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `0` lỗi JS `pageerror`, `0` HTTP `5xx`, tải `.xlsx` thật qua trình duyệt không lỗi CORS | **Đạt** |

---

### 3. Đánh giá Nghiệm thu theo `4` Sprint Chức năng (`47` US — `150` AC)

| Sprint | Phạm vi nghiệp vụ | Số US / AC | Trạng thái UAT | Ghi chú bằng chứng |
| :---: | :--- | :-: | :-: | :--- |
| **Sprint 1** | Nền tảng bảo mật (`US-44..46`), Đăng nhập/Phân quyền 5 vai trò (`US-28..31`), Căn hộ/Hộ (`US-01..03`), Danh mục phí (`US-12..13`) | `12` US / `42` AC | **Đạt** | Đã bổ sung Hộp trắng (`backup_service` `97.5%` $C_0$, `86.8%` $C_1$), Hộp đen (`EP-01/02`, `DT US-03`), Backup/Restore PA B thực tế (`IPC-03`) và E2E trình duyệt. |
| **Sprint 2** | Nhật ký bất biến (`US-32`), Nhân khẩu & Import Excel (`US-04..06`), Xe & Tiện ích (`US-36..38`), Biểu giá/Miễn giảm (`US-14..16`), Tính phí & Giấy báo (`US-17, 47`), Omnibox (`US-23`) | `13` US / `46` AC | **Đạt** | `BUG-S4-01` (lệch múi giờ Audit Log) đã đóng (`Closed`); xác minh `Hypothesis` bậc thang & tuổi 14 `D-08`, BVA quá hạn, State Transition `US-16`, Omnibox p95=`130ms`. |
| **Sprint 3** | Cư trú & Báo cáo công an (`US-07..11`), Portal hồ sơ (`US-33..34`), Quầy thu/Biên lai/Công nợ/Hủy (`US-18..22`), Thu hộ NCC (`US-39`), Quỹ tự nguyện (`US-40..41`) | `15` US / `49` AC | **Đạt** | `BUG-S4-07`, `BUG-S4-08`, **`BUG-S4-09`** đều đã đóng (`Closed`); đã kiểm BVA `14/15/16` ngày (`US-09`), DT hủy biên lai (`US-22`), ST (`US-34`, `US-40`), thu hộ (`utilities.py` `90.3%` $C_1$) và xác minh `6` giao dịch FIFO đồng thời cùng `1` hộ không deadlock (`IPC-01b` **`PASSED`**). |
| **Sprint 4** | Báo cáo Doanh thu 3 luồng & Tiến độ kỳ (`US-24..25`), Xuất Excel/PDF (`US-26`), Nhân khẩu học 4 nhóm tuổi (`US-27`), Quyết toán quỹ (`US-42`), Dashboard (`US-43`), Portal Tài chính (`US-35`) | `7` US / `13` AC | **Đạt** | Toàn bộ 7 US mỏng đã được phủ dày: `revenue_report.py` đạt `98.9%` $C_0$ / `92.5%` $C_1$, `donation_settlement.py` `100%`, BVA `5/6-17/18-59/60` (`US-27`), `NFR-011` (`US-43`), đủ `9` endpoint Portal + IDOR `403` (`US-35`), parse `.xlsx`/`.pdf` thật khớp JSON và E2E trình duyệt. |

---

### 4. Đánh giá Yêu cầu Phi chức năng (`NFR`)

| Mã NFR | Yêu cầu phi chức năng | Kết quả kiểm chứng thực tế | Đánh giá |
| :---: | :--- | :--- | :-: |
| **NFR-001 / US-44** | Mã hóa mật khẩu `bcrypt`, JWT, khóa tài khoản 5 lần sai, nhật ký bất biến | Đã xác minh qua `test_us44_security.py`, `test_rbac_security_matrix.py`, `IPC-04` (`DEBUG=False`, CORS, `401` không lộ traceback) và `E2E-UI-01`. | **Đạt** |
| **NFR-005** | Hiệu năng đáp ứng (Omnibox $\le 1$s, Dashboard $\le 2$s, Báo cáo/Export $\le 3$s, Lập hóa đơn hàng loạt $\le 10$s) | `Locust` `30` user: Omnibox p95=`130ms`, Quầy thu p95=`81ms`, Dashboard p95=`100–120ms`, Xuất Excel p95=`140ms`; Lập hóa đơn `94` hộ $< 10$s. | **Đạt** |
| **NFR-010** | Khả năng chịu tải đồng thời nhiều người dùng & an toàn giao dịch ACID (`US-46`) | `Locust` `30` user: `1.870` reqs, `0%` lỗi, `42.08` RPS; toàn bộ `IPC-01`, `IPC-01b` (`6` FIFO cùng `1` hộ) và `IPC-02` (`8` `Idempotency-Key` song song) đạt **`100%`** (`5/5 PASSED`, `0` deadlock) sau khi đóng `BUG-S4-09`. | **Đạt** |
| **NFR-011** | Tách biệt quyền riêng tư PII giữa `BQT`, `ACCOUNTANT`, `TREASURER`, `ADMIN`, `RESIDENT` | Xác minh chặt ở cả tầng API (`EP-03`, `EP-04` IDOR `403`, `DT US-43` 5 trường `null`) lẫn giao diện trình duyệt (`E2E-UI-01..05`). | **Đạt** |

---

### 5. Tổng hợp Trạng thái Lỗi & Ranh giới Miễn trừ `v1.0`

#### 5.1. Tổng kết `9` lỗi đã phát hiện trong đợt kiểm thử độc lập ([BUG_SPRINT_4_ROUND_1.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_1.md))

| Trạng thái | Số lượng | Danh sách mã lỗi | Ghi chú |
| :---: | :-: | :--- | :--- |
| **Đã sửa & Kiểm thử lại đạt (`Closed`)** | **`8`** | `BUG-S4-01`, `BUG-S4-02`, `BUG-S4-03`, `BUG-S4-04`, `BUG-S4-05`, `BUG-S4-07`, `BUG-S4-08`, **`BUG-S4-09`** | Đã vá trên các nhánh `fix/` và xác minh xanh 100% trên PostgreSQL 18 (bao gồm `5/5` Product IPC `4` workers). |
| **Đang mở — Tài liệu hợp đồng (`Open`, `Low / P2`)** | **`1`** | `BUG-S4-06` | Thiếu khai báo response `400` trên `6` endpoint trong `docs/openapi.yaml` (không lỗi runtime, chuyển `TV5` đồng bộ). |
| **Đang mở — Mức Cao / Chặn phát hành (`High / Blocker`)** | **`0`** | *(Không còn)* | Toàn bộ lỗi chức năng, schema và tranh chấp đồng thời mức Cao/Trung bình đã được xử lý triệt để. |

#### 5.2. Ranh giới loại trừ `v1.0`
- Toàn bộ `7` hạng mục nợ kỹ thuật **`TD-01..TD-07`** đã đóng băng sang `v1.1` tại [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) nằm ngoài phạm vi nghiệm thu lỗi `v1.0`.

---

### 6. Kết luận Nghiệm thu (UAT Verdict)

- **Phán quyết UAT:** **ĐẠT TOÀN DIỆN — SẴN SÀNG PHÁT HÀNH (`Full Go-Live Pass — Ready for Release v1.0`)**.
- **Cơ sở kết luận:** Hệ thống đã đáp ứng trọn vẹn **`47/47` User Story (`150/150` AC)**, đạt độ phủ hộp trắng vượt chuẩn (`C0 = 94.73%`, `C1 = 83.41%`), `18/18` kịch bản hộp đen đạt `100%`, **`5/5` kịch bản Hệ thống đa tiến trình Product IPC đạt `100%`** (`0` deadlock sau khi đóng `BUG-S4-09`), hiệu năng chịu tải `30` người dùng ảo (`0%` lỗi, `42.08` RPS, p95=`110ms`) vượt xa `NFR-005`/`NFR-010` và chạy ổn định `5/5` vai trò trên trình duyệt thật (`0` lỗi JS/5xx). Không còn bất kỳ lỗi mức Cao (`High`/`Blocker`) nào đang mở — hệ thống đủ điều kiện **Go-Live `v1.0`**.

---

## Danh sách chỉnh sửa

| Phiên bản | Ngày | Người thực hiện | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v1.0` | `2026-12-18` | Nguyễn Việt Tùng (`TV2` — QA) | Ban hành báo cáo Kiểm thử Nghiệm thu (UAT) tổng hợp toàn bộ bằng chứng kiểm thử 5 tầng (`47` US, `150` AC, `NFR-001..011`, `9` bug với `7` Closed / `2` Open) và kết luận nghiệm thu có điều kiện cho phiên bản `v1.0`. |
| `v1.1` | `2026-12-18` | Nguyễn Việt Tùng (`TV2` — QA) | Cập nhật sau khi vá & kiểm thử lại `BUG-S4-09` (`5/5` Product IPC `PASSED`, `8/9` bug `Closed`, `0` lỗi mức Cao/Trung bình còn mở); nâng phán quyết nghiệm thu lên **Đạt toàn diện — Sẵn sàng phát hành (`Full Go-Live Pass`)**. |
