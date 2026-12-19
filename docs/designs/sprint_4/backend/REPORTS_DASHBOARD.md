# Thiết kế Backend cụm Báo cáo Điều hành

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [REPORTS_DASHBOARD.md](../../../specs/sprint_4/REPORTS_DASHBOARD.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Báo cáo Điều hành mở rộng `routers/reports.py` (gồm cả `GET /dashboard` và `/reports/*`) cùng các service tổng hợp tách biệt tại `services/revenue_report.py`, `services/demographics_report.py`, `services/residency_report.py`, `services/dashboard_service.py`, sử dụng chung `services/credit_allocation.py` và `services/report_export.py`:

```text
backend/app/
├── main.py                           # Mount reports.router tại /api/v1
├── schemas/
│   └── report.py                     # Dashboard, RevenueCategory, RevenueRow, RevenueReport, CountBucket, DemographicsReport, ResidencyReport
├── services/
│   ├── credit_allocation.py          # Nguồn dùng chung tính effective_outstanding & collection_rate_pct (AC-17.1)
│   ├── report_export.py              # Kết xuất tabular XLSX / PDF tiếng Việt có dấu (build_tabular_xlsx, build_tabular_pdf)
│   ├── revenue_report.py             # Tổng hợp 3 luồng thu + thống kê kỳ
│   ├── demographics_report.py        # Thống kê nhân khẩu thường trú theo tuổi/giới tính
│   └── dashboard_service.py          # Tổng hợp Dashboard <= 2 giây & lọc PII theo vai trò
└── routers/
    └── reports.py                    # GET /api/v1/dashboard, /reports/revenue, /reports/debt, /reports/demographics, /reports/residency
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ReportsRouter {
        +get_dashboard(billing_period_id, db, current_user) Dashboard
        +get_revenue_report(format, from_date, to_date, group_by, billing_period_id, db) Report_or_File
        +get_demographics_report(format, db) DemographicsReport_or_File
    }
    class RevenueReportService {
        +build_revenue_report(db, from_date, to_date, group_by, billing_period_id) RevenueReport
    }
    class DemographicsReportService {
        +build_demographics_report(db) DemographicsReport
    }
    class DashboardService {
        +build_dashboard(db, billing_period_id, include_residency_alerts) Dashboard
    }
    ReportsRouter --> RevenueReportService : "US-24, US-25, US-26"
    ReportsRouter --> DemographicsReportService : "US-27 (BQT only)"
    ReportsRouter --> DashboardService : "US-43 (PII guarded)"
    DashboardService --> RevenueReportService : "shares collection metrics"
```

#### RevenueReportService (`US-24`, `US-25`, `US-26`)

##### Thuộc tính
- Bảo vệ ở router qua `require_roles("BQT", "ACCOUNTANT")` (`ADMIN`, `TREASURER`, `RESIDENT` $\rightarrow$ `403 FORBIDDEN`).
- Phân loại rõ 3 giá trị `RevenueCategory`: `MANDATORY_FEE`, `UTILITY_PASS_THROUGH`, `VOLUNTARY_DONATION`.

##### Phương thức
- `build_revenue_report`: truy vấn riêng biệt:
  1. `payments` (`status == 'VALID'`) + phân bổ `payment_allocations`/`invoice_items` $\rightarrow$ `management_collected`.
  2. `utility_payments` (`status == 'VALID'`) $\rightarrow$ `utility_collected`.
  3. `donations` (`status == 'VALID'`) $\rightarrow$ `donation_collected`.
  Khi truyền `billing_period_id`, tính bổ sung `paid_households_count`, `partial_households_count`, `unpaid_households_count`, `total_debt` và `collection_rate_pct` đúng quy ước `AC-17.1`.
- `export_revenue_xlsx` / `export_revenue_pdf`: xuất bảng Excel (`openpyxl`) và PDF (`reportlab`) tiếng Việt có dấu kèm tiêu đề, kỳ báo cáo và ngày xuất (`AC-26.1`).

#### DemographicsReportService (`US-27`)

##### Thuộc tính
- Bảo vệ ở router qua `require_roles("BQT")` (`ACCOUNTANT`, `ADMIN`, `TREASURER`, `RESIDENT` $\rightarrow$ `403 FORBIDDEN`).

##### Phương thức
- `build_demographics_report`: chỉ quét `Resident` có `is_deleted == False` và `residence_status IN ('THUONG_TRU', 'TAM_VANG')` (hoặc đang thường trú hiện tại theo `AC-27.1`, loại trừ `temporary_residences`, `DA_CHUYEN_DI`, `DA_QUA_DOI`), nhóm kết quả vào `CountBucket(key, count)` cho `by_gender`, `by_age_group` (`0-5`, `6-17`, `18-59`, `60+`) và `by_residence_status`.
- `export_demographics_xlsx` / `export_demographics_pdf`: kết xuất Excel/PDF tiếng Việt có dấu.

#### DashboardService (`US-43`, `US-09`)

##### Thuộc tính
- Bảo vệ ở `ReportsRouter` (`get_dashboard`) qua `require_roles("BQT", "ACCOUNTANT")` (`ADMIN`, `TREASURER`, `RESIDENT` $\rightarrow$ `403 FORBIDDEN`).

##### Phương thức
- `build_dashboard(db, billing_period_id, include_residency_alerts)`: xác định kỳ mục tiêu (theo `billing_period_id` hoặc kỳ gần nhất, trả `404` nếu ID không tồn tại), tính KPI tài chính (`receivable_current_period`, `collected_current_period`, `total_debt`, `collection_rate_pct`) và chuỗi `monthly_revenue` theo truy vấn tổng hợp SQL tối ưu (`<= 2` giây trên 1.000 hộ).
- Khi `include_residency_alerts = True` (vai trò `BQT`): nạp thêm `total_households`, `total_residents`, `pending_change_requests`, `expiring_stays_count`, `expiring_stays` (`days_left <= 15` và quá hạn `is_overdue = true`, `days_overdue`). Khi vai trò là `ACCOUNTANT`, gán tất cả các trường dân cư/cảnh báo này thành `None` (`null` JSON, `AC-43.3`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant U as BQT / ACCOUNTANT
    participant R as ReportsRouter
    participant S as DashboardService
    participant DB as PostgreSQL

    U->>R: GET /api/v1/dashboard?billing_period_id=...
    R->>R: Xac dinh role == BQT?
    R->>S: build_dashboard(db, period_id, include_residency_alerts)
    S->>DB: Query aggregated period invoices, total_debt, monthly_revenue
    alt Role == BQT
        S->>DB: Query active households, residents, PENDING requests, expiring stays
        S-->>R: Dashboard (Full KPI + Residency Alerts)
    else Role == ACCOUNTANT
        S-->>R: Dashboard (KPI only, residency/alert fields = null)
    end
    R-->>U: 200 OK (JSON <= 2s)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    billing_periods ||--o{ invoices : "tong hop ky"
    invoices ||--o{ invoice_items : "chi tiet khoan"
    households ||--o{ payments : "MANDATORY_FEE"
    households ||--o{ utility_payments : "UTILITY_PASS_THROUGH"
    households ||--o{ donations : "VOLUNTARY_DONATION"
    residents ||--o{ temporary_absences : "canh bao het han"
    households ||--o{ temporary_residences : "canh bao het han"
```

#### Danh sách bảng
- Khai thác truy vấn tổng hợp (`SUM`, `COUNT`, `CASE`, `GROUP BY`) với các chỉ mục thời gian và trạng thái hiện có trên `invoices`, `payments`, `utility_payments`, `donations`, `residents`, `temporary_residences`, `temporary_absences`, `profile_change_requests` để bảo đảm ngưỡng thời gian tải `<= 2 giây` theo `NFR-005`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sơ đồ / Kiến trúc | Tài liệu Thiết kế Backend cụm Báo cáo Điều hành ở dạng khung trống chưa điền nội dung cho Sprint 4. | Thiết lập thiết kế gói, sơ đồ lớp, sơ đồ trình tự và thiết kế truy vấn cho `US-24`, `US-25`, `US-26`, `US-27` và `US-43` đồng bộ với [openapi.yaml](../../../openapi.yaml) và [01_schema.sql](../../../../database/01_schema.sql). | `US-24`, `US-25`, `US-26`, `US-27`, `US-43` |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Bản `v2.0` dự kiến tách `routers/dashboard.py` (`DashboardRouter`) và `schemas/dashboard.py` cùng hàm xuất riêng trên từng service. | Đồng bộ ngược theo cài đặt thực tế (`3bdb557`): đặt `get_dashboard` trực tiếp trên `routers/reports.py`, gộp `Dashboard` vào `schemas/report.py` và dùng chung bộ kết xuất `services/report_export.py`. | `3bdb557` |
