# Thiết kế Backend cụm Quyết toán Quỹ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATION_SETTLEMENT.md](../../../specs/sprint_4/DONATION_SETTLEMENT.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Quyết toán Quỹ bổ sung service tổng hợp & kết xuất biểu mẫu Phường tại `services/donation_settlement.py`, schema báo cáo tại `schemas/report.py`, và gắn endpoint `GET /api/v1/reports/donation-settlements` vào `routers/reports.py` khai thác mô hình từ `models/donation.py`:

```text
backend/app/
├── models/
│   └── donation.py                  # DonationCampaign, Donation
├── schemas/
│   └── report.py                    # ReportFormat, DonationSettlementRow, DonationSettlementReport
├── services/
│   └── donation_settlement.py       # build_donation_settlements, export_settlement_xlsx, export_settlement_pdf
└── routers/
    └── reports.py                   # GET /api/v1/reports/donation-settlements (require_roles("ACCOUNTANT", "BQT"))
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ReportsRouter {
        +get_donation_settlement_report(format, campaign_id, from_date, to_date, db) Report_or_File
    }
    class DonationSettlementService {
        +build_donation_settlements(db, campaign_id, from_date, to_date) DonationSettlementReport
        +export_settlement_xlsx(report) bytes
        +export_settlement_pdf(report) bytes
    }
    class DonationSettlementReport {
        +List~DonationSettlementRow~ rows
        +int grand_total_collected
    }
    class DonationSettlementRow {
        +int campaign_id
        +str campaign_code
        +str campaign_name
        +date start_date
        +date end_date
        +str status
        +int contributing_households
        +int valid_voucher_count
        +int total_collected
    }
    ReportsRouter --> DonationSettlementService : "delegates aggregation & Ward export"
    DonationSettlementService --> DonationSettlementReport : "builds rows & grand total"
    DonationSettlementReport "1" *-- "0..*" DonationSettlementRow
```

#### ReportsRouter (`get_donation_settlement_report`)

##### Thuộc tính
- `router`: Gắn tại `/api/v1/reports/donation-settlements` với `require_roles("ACCOUNTANT", "BQT")` (`ADMIN`, `TREASURER`, `RESIDENT` bị chặn `403 FORBIDDEN`).

##### Phương thức
- `get_donation_settlement_report(format, campaign_id, from_date, to_date, db)`: kiểm chuẩn `from_date <= to_date` (nếu sai trả `400 VALIDATION_ERROR`), kiểm tra `campaign_id` tồn tại nếu được truyền (`404 NOT_FOUND`), gọi `build_donation_settlements` và trả JSON (`DonationSettlementReport`) hoặc stream tệp `.xlsx`/`.pdf` theo biểu mẫu Phường/MTTQ.

#### DonationSettlementService

##### Thuộc tính
- Quy chuẩn cột biểu mẫu quyết toán Phường: `campaign_code`, `campaign_name`, `start_date`, `end_date`, `status`, `contributing_households`, `valid_voucher_count`, `total_collected` và dòng tổng hợp `grand_total_collected`.

##### Phương thức
- `build_donation_settlements(...)`: nhóm theo `DonationCampaign`, chỉ tổng hợp các bản ghi `Donation.status == 'VALID'` trong khoảng ngày `[from_date, to_date]` (nếu truyền), tính `COUNT(DISTINCT Donation.household_id)`, `COUNT(Donation.id)` và `COALESCE(SUM(Donation.amount), 0)` ép về số nguyên VNĐ.
- `export_settlement_xlsx` / `export_settlement_pdf`: xuất bảng Excel (`openpyxl`) và PDF (`reportlab`) khổ A4 tiếng Việt có dấu chuẩn biểu mẫu Phường, kèm ngày lập báo cáo và phần chữ ký xác nhận (`AC-42.1`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant U as Accountant / BQT
    participant R as ReportsRouter
    participant S as DonationSettlementService
    participant DB as PostgreSQL

    U->>R: GET /api/v1/reports/donation-settlements?format=pdf&campaign_id=...
    R->>R: Kiem tra role (ACCOUNTANT/BQT) va from <= to
    R->>S: build_donation_settlements(db, campaign_id, from, to)
    S->>DB: SELECT campaigns LEFT JOIN donations (status = VALID) GROUP BY campaign_id
    DB-->>S: Aggregated campaign rows
    alt format == xlsx hoac pdf
        S-->>R: Stream file mau Phuong (.xlsx/.pdf)
        R-->>U: 200 OK (Attachment)
    else JSON
        S-->>R: DonationSettlementReport
        R-->>U: 200 OK (JSON)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    donation_campaigns ||--o{ donations : "tong hop VALID"
    households ||--o{ donations : "COUNT DISTINCT ho"
    donation_campaigns {
        bigint id PK
        text code UK
        text name
        date start_date
        date end_date
        text status
    }
    donations {
        bigint id PK
        bigint campaign_id FK
        bigint household_id FK
        numeric amount
        timestamptz donated_at
        text status
    }
```

#### Danh sách bảng
- **`donation_campaigns`** & **`donations`**: Truy vấn chỉ đọc trên các chỉ mục hiện có, loại bỏ hoàn toàn bản ghi `status = 'CANCELLED'` khi quyết toán (`AC-42.1`).

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-42 / AC-42.1` | `ReportsRouter` (`get_donation_settlement_report`), `DonationSettlementService` (`build_donation_settlements`, `export_settlement_xlsx`, `export_settlement_pdf`), `DonationSettlementReport`, `DonationSettlementRow` | Chỉ tổng hợp `Donation.status == 'VALID'`, tính `contributing_households`, `valid_voucher_count`, `total_collected`, `grand_total_collected`; xuất `.xlsx`/`.pdf` mẫu Phường; `require_roles("ACCOUNTANT", "BQT")`. |
| `US-26 / AC-26.1` (tham chiếu) | `DonationSettlementService` (`build_donation_settlements`, `export_settlement_xlsx`, `export_settlement_pdf`) | Dùng chung dữ liệu tổng hợp giữa kết xuất JSON và tệp `.xlsx`/`.pdf`. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc gói | Chưa có | Bổ sung phân rã `models/donation.py`, `schemas/report.py`, `services/donation_settlement.py`, `routers/reports.py`. | `US-42` |
| `GET /api/v1/reports/donation-settlements` | Chưa có | Thiết kế `get_donation_settlement_report` với `require_roles("ACCOUNTANT", "BQT")`, kiểm tra `from <= to` và `404`. | `US-42`, [openapi.yaml](../../../openapi.yaml) |
| Schema báo cáo quyết toán | Chưa có | Thiết kế `DonationSettlementReport`, `DonationSettlementRow`, `ReportFormat` trong `schemas/report.py`. | `AC-42.1`, [openapi.yaml](../../../openapi.yaml) |
| `DonationSettlementService` | Chưa có | Thiết kế `build_donation_settlements` (chỉ lấy `status = 'VALID'`), `export_settlement_xlsx`, `export_settlement_pdf`. | `AC-42.1` |
| Sơ đồ lớp, trình tự & ER | Chưa có | Bổ sung `classDiagram`, `sequenceDiagram` và ER `donation_campaigns`, `donations`, `households`. | `US-42`, [01_schema.sql](../../../../database/01_schema.sql) |
