# BÁO CÁO KIỂM THỬ HỆ THỐNG (PRODUCT IPC, CHỊU TẢI & E2E TRÌNH DUYỆT)

> **Ghi chú đối chiếu:** Số liệu gốc ghi nhận ở mốc `PG18` (`a2a4afb`). Kết quả tái xác minh mới nhất trên Docker `postgres:16` (`4997a15`): `pytest --pg` `1.225/1.225` (sau tinh gọn test, `C0 = 94.69%`, `backup_service 95%`), IPC `01/01b/02/04 PASS`, Locust `1.709 reqs / 0 lỗi / p95 = 290ms`, Playwright E2E `5/5 PASS` (`71.87s`). Phán quyết UAT chính thức xem tại `docs/tests/ACCEPTANCE_TEST.md`.

## Phiên bản hiện tại
`v1.1`

---

## Nội dung

### 1. Thông tin chung & Kiến trúc Môi trường Kiểm thử Hệ thống

- **Người thực hiện (QA độc lập):** QA Agent
- **Ngày lập:** `2026-12-18`
- **Mục tiêu:** Đánh giá toàn diện hệ thống **BlueMoon Management System** ở mức triển khai thực tế (**System Testing**), bao gồm:
  1. **Kiểm thử Hệ thống đa tiến trình (Product IPC & Concurrency):** chạy qua TCP thật tới `4` tiến trình máy chủ `uvicorn` độc lập (`DEBUG=False`, `APP_ENV=production`) kết nối chung **PostgreSQL 18** (`bluemoon_ipc_test` nạp từ [01_schema.sql](../../../database/01_schema.sql) và [seed_demo_data.sql](../../../backend/sql/seed_demo_data.sql)).
  2. **Kiểm thử Tải & Hiệu năng nhiều người dùng song song (`Locust 2.48.0`):** mô phỏng `30` người dùng ảo thuộc đủ `5` vai trò RBAC gửi tải hỗn hợp liên tục trong `45` giây vào PostgreSQL 18 (`bluemoon_db`), đối chiếu trực tiếp các ngưỡng `NFR-005` và `NFR-010`.
  3. **Kiểm thử E2E Trình duyệt Full-stack (`Playwright 1.66.0` + Chromium):** chạy trực tiếp trên giao diện React/Vite (`http://localhost:3000`) qua proxy `/api` tới FastAPI (`http://127.0.0.1:8000`) và PostgreSQL 18 cho toàn bộ `5` vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).

```mermaid
flowchart LR
    PW["Playwright Chromium<br/>(5 vai trò E2E)"] --> FE["React + Vite<br/>localhost:3000"]
    LOC["Locust 30 Users<br/>& Multi-thread IPC"] --> BE["FastAPI + Uvicorn<br/>(DEBUG=False, 4 OS Workers)"]
    FE -->|Proxy /api| BE
    BE --> PG["PostgreSQL 18<br/>(33 bảng, 17 triggers, 5 views)"]
    BE -->|pg_dump / pg_restore PA B| BK["Bản sao lưu .dump + .sha256<br/>& DB phục hồi độc lập"]
```

---

### 2. Kết quả Kiểm thử Hệ thống Đa tiến trình (Product IPC & Concurrency)

- **Bộ kiểm thử tự động:** [test_ipc_multiworker.py](../../../backend/tests_system/test_ipc_multiworker.py)
- **Tổng kết thực thi (`4` tiến trình Uvicorn trên `4` cổng `18081..18084` + PostgreSQL 18):** **`5/5 PASSED`** (`19.92s`–`23.57s`, xác minh ổn định `2/2` lượt chạy liên tiếp sau khi vá `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`).

| Mã kịch bản | Nhóm kiểm định | Thiết kế tải & đồng thời | Kết quả thực tế | Đánh giá |
| :-: | :--- | :--- | :--- | :-: |
| **IPC-01** | Lập hóa đơn hàng loạt & Thu tiền đồng thời nhiều hộ (`US-17`, `US-19`, `US-46`) | Lập kỳ thu `01/2027` cho `94` hộ; sau đó bắn đồng thời `10` giao dịch `POST /payments` vào `10` hộ khác nhau qua `4` worker (đồng bộ `threading.Barrier(10)`) | Lập hóa đơn `94` hộ đạt SLA $\le 10$s; `10/10` giao dịch trả `201 Created`; sinh `10/10` số biên lai `BL...` **duy nhất 100%** (không trùng số chứng từ) | **Đạt** |
| **IPC-01b** | Thu tiền tự động FIFO đồng thời vào **cùng 1 hộ** (`US-19`, `US-46`) | Bắn đồng thời `6` giao dịch `POST /payments` (`50.000 đ` mỗi lượt, `Idempotency-Key` khác nhau) vào cùng `1` hộ qua `4` worker (`Barrier(6)`) | Ban đầu phát hiện `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09` (`DeadlockDetected` `HTTP 500`). Sau khi vá thứ tự khóa toàn cục `Household -> Payment -> InvoiceItem (ASC) -> Invoice (ASC)` tại [cashier.py](../../../backend/app/routers/cashier.py): **`6/6` trả `201 Created`**, `6/6` số biên lai duy nhất, công nợ sau thu khớp tuyệt đối `debt_before - total_allocated`, **`0` deadlock** | **Đạt** *(đã đóng `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`)* |
| **IPC-02** | Tranh chấp `Idempotency-Key` đồng thời (`US-19`, `AC-19.7`) | Bắn đồng thời `8` request `POST /payments` dùng **chung `1` `Idempotency-Key`** và cùng payload qua `4` worker (`Barrier(8)`) | Đúng **`1` HTTP `201 Created`** và **`7` HTTP `200 OK` replay**; cả `8` phản hồi trả cùng duy nhất `1` `payment.id` và `1` `receipt_no` | **Đạt** |
| **IPC-03** | Sao lưu `pg_dump` & Phục hồi PA B song song tải đọc (`US-45`, `AC-45.3`) | Kích hoạt `POST /system/backups` song song `6` luồng đọc `/dashboard` & `/reports/revenue`; sau đó chạy `POST /system/backups/{id}/restore` sang CSDL mới độc lập (`bluemoon_restored_*`) | Cả `6/6` luồng đọc trả `200 OK`; `.dump` + `.sha256` tạo thành công; phục hồi sang DB mới `SUCCEEDED` (`5` vai trò, `100` căn hộ), `document_counters >= prior`, có bản ghi `AuditLog (RESTORE_BACKUP)`, không ghi đè DB sống | **Đạt** |
| **IPC-04** | Bảo mật triển khai (`DEBUG=False`), CORS & SLA thực qua TCP (`US-44`, `NFR-005`) | Kiểm tra preflight CORS (`http://localhost:5173` vs origin lạ), gửi JWT giả mạo, đo thời gian thực Omnibox, Dashboard, xuất Excel | Origin hợp lệ được cấp CORS; origin lạ bị từ chối; JWT giả trả `401` không lộ traceback; Omnibox $\le 1$s, Dashboard $\le 2$s, Xuất Excel $\le 3$s | **Đạt** |

---

### 3. Kết quả Kiểm thử Tải & Hiệu năng nhiều người dùng (`Locust`)

- **Kịch bản tải:** [locustfile.py](../../../backend/tests_system/locustfile.py)
- **Cấu hình đo tải thực tế:** **`30` người dùng ảo đồng thời**, tốc độ tăng tải `5` user/giây, thời lượng `45` giây, phân bổ trọng số theo `5` vai trò (`RESIDENT: 4`, `BQT: 3`, `ACCOUNTANT: 2`, `TREASURER: 2`, `ADMIN: 1`), chạy trực tiếp vào server `uvicorn` (`DEBUG=False`) + PostgreSQL 18 (`bluemoon_db`).

#### 3.1. Chỉ số tổng hợp
- **Tổng số yêu cầu HTTP:** **`1.870`**
- **Tổng số lỗi:** **`0`** (**tỷ lệ lỗi `0.00%`**)
- **Thông lượng trung bình (Throughput):** **`42.08 RPS`**
- **Phân vị độ trễ tổng hợp:** **p50 = `23 ms`** | **p95 = `110 ms`** | **p99 = `380 ms`**

#### 3.2. Chi tiết hiệu năng theo nhóm chức năng & đối chiếu SLA (`NFR-005`, `NFR-010`)

| Endpoint / Nhóm chức năng | Số req | Lỗi | p50 | **p95** | p99 | RPS | Ngưỡng SLA | Kết luận |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| `GET /api/v1/search` (Omnibox — `US-23`) | `129` | `0` | `45 ms` | **`130 ms`** | `240 ms` | `2.90` | $\le 1.000$ ms | **Đạt** (`7.7×` nhanh hơn) |
| `GET /api/v1/cashier/search` (Quầy thu — `US-18`) | `146` | `0` | `20 ms` | **`81 ms`** | `299 ms` | `3.29` | $\le 1.000$ ms | **Đạt** (`12.3×` nhanh hơn) |
| `GET /api/v1/dashboard` (`BQT` — `US-43`) | `98` | `0` | `43 ms` | **`120 ms`** | `130 ms` | `2.21` | $\le 2.000$ ms | **Đạt** (`16.7×` nhanh hơn) |
| `GET /api/v1/dashboard` (`ACCOUNTANT` — `US-43`) | `82` | `0` | `30 ms` | **`100 ms`** | `298 ms` | `1.85` | $\le 2.000$ ms | **Đạt** (`20.0×` nhanh hơn) |
| `GET /api/v1/reports/revenue?format=xlsx` (`US-26`) | `34` | `0` | `36 ms` | **`140 ms`** | `280 ms` | `0.77` | $\le 3.000$ ms | **Đạt** (`21.4×` nhanh hơn) |
| `GET /api/v1/reports/revenue` (`US-24`, `US-25`) | `82` | `0` | `16 ms` | **`56 ms`** | `100 ms` | `1.85` | $\le 3.000$ ms | **Đạt** |
| `GET /api/v1/reports/debt` (`US-21`) | `42` | `0` | `18 ms` | **`55 ms`** | `128 ms` | `0.95` | $\le 3.000$ ms | **Đạt** |
| `GET /api/v1/reports/demographics` (`US-27`) | `29` | `0` | `13 ms` | **`54 ms`** | `68 ms` | `0.65` | $\le 3.000$ ms | **Đạt** |
| `GET /api/v1/portal/*` (`5` endpoint cư dân — `US-33`, `US-35`) | `618` | `0` | `16–24 ms` | **`60–88 ms`** | `96–230 ms` | `13.93` | $\le 2.000$ ms | **Đạt** |
| `GET /api/v1/households` & `/apartments` | `109` | `0` | `11–88 ms` | **`49–320 ms`** | `83–428 ms` | `2.45` | $\le 2.000$ ms | **Đạt** |
| `GET /api/v1/payments`, `/invoices`, `/utility-bills` | `179` | `0` | `19–22 ms` | **`44–68 ms`** | `81–185 ms` | `4.03` | $\le 2.000$ ms | **Đạt** |
| `GET /api/v1/users`, `/audit-logs`, `/system/backups` | `129` | `0` | `16–18 ms` | **`55–70 ms`** | `68–167 ms` | `2.90` | $\le 2.000$ ms | **Đạt** |
| `POST /api/v1/auth/login` (`bcrypt` cost 12) | `30` | `0` | `420 ms` | **`540 ms`** | `590 ms` | `0.68` | $\le 2.000$ ms | **Đạt** |
| `GET /api/v1/health` | `57` | `0` | `3 ms` | **`8 ms`** | `96 ms` | `1.28` | $\le 500$ ms | **Đạt** |
| **Tổng hợp (`Aggregated`)** | **`1.870`** | **`0`** | **`23 ms`** | **`110 ms`** | **`380 ms`** | **`42.08`** | **Tỷ lệ lỗi `0%`** | **Đạt xuất sắc** |

---

### 4. Kết quả Kiểm thử E2E Trình duyệt Full-stack (`Playwright` — 5 vai trò)

- **Bộ kiểm thử tự động:** [test_e2e_5_roles_playwright.py](../../../backend/tests_e2e/test_e2e_5_roles_playwright.py)
- **Môi trường:** Chromium (`Playwright 1.66.0`) $\rightarrow$ React 19 + Vite 8 (`http://localhost:3000`, build `tsc -b && vite build` đạt `0` lỗi) $\rightarrow$ FastAPI (`http://127.0.0.1:8000`, `DEBUG=False`) $\rightarrow$ PostgreSQL 18 (`bluemoon_db`).
- **Tổng kết thực thi:** **`5/5 PASSED`** trong `71.23s` — **`0` lỗi JavaScript (`pageerror`)**, **`0` lỗi HTTP `5xx`**.

| Mã ca E2E | Vai trò / Tài khoản | Tuyến màn hình & Thao tác kiểm chứng | Kiểm định chặn tuyến trái quyền (`RoleRoute`) | Kết quả |
| :-: | :---: | :--- | :--- | :-: |
| **E2E-UI-01** | `ADMIN`<br>(`admin_bqt`) | Báo lỗi đăng nhập sai mật khẩu $\rightarrow$ đăng nhập đúng $\rightarrow$ duyệt `/admin/users`, `/admin/audit-logs`, `/admin/backups` | Gõ tay `/dashboard`, `/cashier`, `/portal` $\rightarrow$ tự chuyển về `/admin/users` | **Đạt** |
| **E2E-UI-02** | `BQT`<br>(`bqt_01`) | Đăng nhập $\rightarrow$ Dashboard xác minh có thẻ Hộ/Nhân khẩu $\rightarrow$ duyệt đủ `12` trang (`/apartments`, `/residents`, `/temporary-stays`, `/vehicles`, `/fee-catalog`, `/fee-exemptions`, `/billing`, `/utilities`, `/change-requests`, `/police-report`, `/reports`, `/donations`) | Gõ tay `/admin/users`, `/portal` $\rightarrow$ tự chuyển về `/dashboard` | **Đạt** |
| **E2E-UI-03** | `ACCOUNTANT`<br>(`ketoan_01`) | Đăng nhập $\rightarrow$ duyệt `6` trang tài chính (`/fee-catalog`, `/billing`, `/utilities`, `/service-providers`, `/donations`, `/reports`) $\rightarrow$ bấm nút **Xuất Excel** và xác minh tệp `.xlsx` tải thật về trình duyệt (`PK` ZIP hợp lệ, `0` lỗi CORS) | Gõ tay `/residents`, `/temporary-stays`, `/police-report`, `/admin/users` $\rightarrow$ tự chuyển về `/dashboard` | **Đạt** |
| **E2E-UI-04** | `TREASURER`<br>(`thuquy_01`) | Đăng nhập vào thẳng `/cashier` $\rightarrow$ duyệt `/cashier`, `/service-providers`, `/donations` | Gõ tay `/dashboard`, `/reports`, `/residents`, `/admin/users` $\rightarrow$ tự chuyển về `/cashier` | **Đạt** |
| **E2E-UI-05** | `RESIDENT`<br>(`cudan_b1204`) | Đăng nhập vào thẳng `/portal` $\rightarrow$ chuyển đủ các tab tài chính (`Hóa đơn`, `Thanh toán`, `Tiện ích`) | Gõ tay `/dashboard`, `/cashier`, `/residents`, `/reports`, `/admin/users` $\rightarrow$ tự chuyển về `/portal` | **Đạt** |

---

### 5. Tổng hợp Rủi ro & Khuyến nghị trước Phát hành

1. **Rủi ro deadlock đồng thời (`BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`) — ĐÃ ĐÓNG (`Closed`):** Lỗi Deadlock PostgreSQL (`HTTP 500`) tại [cashier.py](../../../backend/app/routers/cashier.py) đã được khắc phục triệt để bằng thứ tự khóa toàn cục `Household -> Payment -> InvoiceItem (ORDER BY id ASC) -> Invoice (ORDER BY id ASC)` cho cả `create_payment` và `cancel_payment`, kiểm thử lại đạt **`5/5 PASSED`** qua `2/2` lượt chạy liên tiếp trên `4` tiến trình Uvicorn + PostgreSQL 18.
2. **Ghi chú vận hành Windows vs Linux:** Trên Windows, chế độ `uvicorn --workers N` dùng chung một socket giữa các tiến trình có thể gây nghẽn `ProactorEventLoop`; khi triển khai sản phẩm khuyến nghị chạy trên Linux/Docker hoặc chạy các worker độc lập sau Reverse Proxy (Nginx/Caddy).

---

## Danh sách chỉnh sửa

| Phiên bản | Ngày | Người thực hiện | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v1.0` | `2026-12-18` | QA Agent | Ban hành báo cáo Kiểm thử Hệ thống: Product IPC đa tiến trình (`4` workers + PG18, phát hiện `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09`), Kiểm thử tải `Locust` (`30` user, `1.870` reqs, `0%` lỗi, `42.08` RPS, p95=`110ms`) và E2E Trình duyệt `Playwright` (`5` vai trò, `5/5` đạt, `0` lỗi JS/5xx). |
| `v1.1` | `2026-12-18` | QA Agent | Kiểm thử lại sau khi vá `BUG_BE_US_19_CASHIER_FIFO_DEADLOCK_09` trong `cashier.py` (nhánh `fix/sprint4-cashier-fifo-deadlock`): gỡ `xfail` trên `IPC-01b`, xác minh Product IPC đạt **`5/5 PASSED`** (`2/2` lượt liên tiếp trên `4` OS workers + PostgreSQL 18, `0` deadlock). |
