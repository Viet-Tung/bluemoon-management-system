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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-24 / AC-24.1` | `ReportsRouter` (`get_revenue_report`), `RevenueReportService` (`build_revenue_report`), `RevenueCategory`, `RevenueRow`, `RevenueReport` | Tách 3 nguồn `VALID`: `payments` (`MANDATORY_FEE`), `utility_payments` (`UTILITY_PASS_THROUGH`), `donations` (`VOLUNTARY_DONATION`). |
| `US-25 / AC-25.1` | `RevenueReportService` (`build_revenue_report`), `services/credit_allocation.py` | Tính `paid_households_count`, `partial_households_count`, `unpaid_households_count`, `total_debt`, `collection_rate_pct` theo `billing_period_id`. |
| `US-26 / AC-26.1` | `ReportsRouter` (`get_revenue_report`, `get_demographics_report`), `services/report_export.py` (`build_tabular_xlsx`, `build_tabular_pdf`) | Xuất tệp `.xlsx`/`.pdf` tiếng Việt có dấu kèm tiêu đề, kỳ báo cáo và ngày xuất. |
| `US-27 / AC-27.1` | `ReportsRouter` (`get_demographics_report`), `DemographicsReportService` (`build_demographics_report`), `DemographicsReport`, `CountBucket` | `require_roles("BQT")`; lọc `is_deleted == False`, loại trừ `temporary_residences`, `DA_CHUYEN_DI`, `DA_QUA_DOI`; nhóm `by_gender`, `by_age_group`, `by_residence_status`. |
| `US-43 / AC-43.1` | `ReportsRouter` (`get_dashboard`), `DashboardService` (`build_dashboard`), `Dashboard`, `services/credit_allocation.py` | Trả `receivable_current_period`, `collected_current_period`, `total_debt`, `collection_rate_pct`, `monthly_revenue` trong `<= 2` giây. |
| `US-43 / AC-43.2` | `DashboardService` (`build_dashboard`, `include_residency_alerts = True`), `Dashboard` | Với `BQT`: trả `total_households`, `total_residents`, `pending_change_requests`, `expiring_stays_count`, `expiring_stays` (`days_left <= 15`, `is_overdue`, `days_overdue`). |
| `US-43 / AC-43.3` | `ReportsRouter` (`get_dashboard`), `DashboardService` (`build_dashboard`, `include_residency_alerts = False`) | Với `ACCOUNTANT`: gán `None` (`null` JSON) cho các trường dân cư và cảnh báo cư trú. |
| `US-17 / AC-17.1` (tham chiếu) | `services/credit_allocation.py`, `RevenueReportService`, `DashboardService` | Dùng chung công thức `effective_outstanding` và `collection_rate_pct`. |
| `US-09 / AC-09.1` (tham chiếu) | `DashboardService` (`build_dashboard`) | Lọc cảnh báo tạm trú/tạm vắng sắp hết hạn `days_left <= 15` cho `BQT`. |
| `US-09 / AC-09.2` (tham chiếu) | `DashboardService` (`build_dashboard`) | Đánh dấu cảnh báo quá hạn `is_overdue = true` kèm `days_overdue` cho `BQT`. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc gói báo cáo | Chưa có | Bổ sung `revenue_report.py`, `demographics_report.py`, `dashboard_service.py`, `credit_allocation.py`, `routers/reports.py`. | `US-24`, `US-25`, `US-26`, `US-27`, `US-43` |
| `RevenueReportService` | Chưa có | Thiết kế tổng hợp 3 luồng thu (`VALID`) và thống kê hoàn thành thu theo `billing_period_id`. | `US-24`, `US-25`, `AC-17.1` |
| `DemographicsReportService` | Chưa có | Thiết kế thống kê nhân khẩu thường trú theo giới tính/nhóm tuổi, khóa `require_roles("BQT")`. | `US-27`, `AC-27.1` |
| `DashboardService` | Chưa có | Thiết kế KPI kỳ thu, `monthly_revenue` và cờ `include_residency_alerts` ẩn PII với `ACCOUNTANT`. | `US-43`, `AC-43.1`, `AC-43.2`, `AC-43.3` |
| Sơ đồ lớp, trình tự & ER | Chưa có | Bổ sung `classDiagram`, `sequenceDiagram` luồng `/dashboard` và ER các bảng nguồn. | [openapi.yaml](../../../openapi.yaml), [01_schema.sql](../../../../database/01_schema.sql) |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Router Dashboard | Dự kiến tách `routers/dashboard.py` (`DashboardRouter`). | Đặt `get_dashboard` trực tiếp trên `routers/reports.py`, mount tại `/api/v1` qua `main.py`. | `3bdb557` |
| Schema Dashboard | Dự kiến tách `schemas/dashboard.py`. | Gộp `Dashboard` vào `schemas/report.py` cùng các schema báo cáo. | `3bdb557` |
| Bộ kết xuất XLSX/PDF | Dự kiến hàm xuất riêng trên từng service báo cáo. | Hợp nhất vào `services/report_export.py` (`build_tabular_xlsx`, `build_tabular_pdf`). | `3bdb557` |
