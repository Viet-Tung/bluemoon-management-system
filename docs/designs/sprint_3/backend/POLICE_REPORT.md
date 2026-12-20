# Thiết kế Backend cụm Báo cáo Công an

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [POLICE_REPORT.md](../../../specs/sprint_3/POLICE_REPORT.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Báo cáo Công an ở tầng Backend đặt endpoint báo cáo tổng hợp định kỳ `get_residency_report` tại `routers/reports.py` (kết hợp service tổng hợp & kết xuất Excel/PDF mẫu `DOC-03`) cùng các endpoint chi tiết biến động tại `routers/residents.py` và `routers/households.py`:

```text
backend/app/
├── models/
│   ├── property.py              # Household, Apartment, Resident (full_name, cccd, residence_status, permanent_address, is_deleted)
│   └── residency.py             # ResidencyEvent, TemporaryResidence, TemporaryAbsence
├── schemas/
│   └── residency.py             # ResidencyReport, ResidencyReportRow, ResidencyEventPage
├── services/
│   └── residency_report.py      # Tổng hợp số liệu kỳ (from..to) và xuất XLSX/PDF mẫu DOC-03
└── routers/
    ├── reports.py               # GET /api/v1/reports/residency (getResidencyReport; JSON / XLSX / PDF)
    ├── households.py            # GET /api/v1/households/{id:int}/events
    └── residents.py             # GET /api/v1/residents/{id:int}/events
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ReportsRouter {
        +get_residency_report(from_date, to_date, format, db) ResidencyReport_or_File
    }
    class ResidencyReportService {
        +build_report(from_date, to_date, db) ResidencyReport
        +export_xlsx_doc03(report) bytes
        +export_pdf_doc03(report) bytes
    }
    class ResidencyReport {
        +date from_date
        +date to_date
        +int permanent_count
        +int temporary_stay_count
        +int temporary_absence_count
        +int increase_count
        +int decrease_count
        +List~ResidencyReportRow~ items
    }
    class ResidencyReportRow {
        +int resident_id
        +str household_code
        +str apartment_code
        +str full_name
        +date date_of_birth
        +GenderCode gender
        +str cccd
        +str relationship_to_head
        +str residence_status
        +str permanent_address
        +ResidencyEventTypeCode event_type
        +date effective_date
    }
    ReportsRouter --> ResidencyReportService : "delegates query & DOC-03 export"
    ResidencyReportService --> ResidencyReport : "builds matching counts"
    ResidencyReport "1" *-- "0..*" ResidencyReportRow
```

#### ReportsRouter (`get_residency_report`)

##### Thuộc tính
- `router`: `APIRouter(tags=["Search & Reports"])` gắn tại `/api/v1/reports/residency`, phân quyền bắt buộc `require_roles("BQT")` (`ADMIN` và `ACCOUNTANT` bị chặn `403 FORBIDDEN` theo `NFR-011`).

##### Phương thức
- `get_residency_report(from_date, to_date, format, db)`: kiểm chuẩn `from_date <= to_date` (sai trả `400 VALIDATION_ERROR`), tổng hợp đồng nhất số đếm `permanent_count`, `temporary_stay_count`, `temporary_absence_count`, `increase_count`, `decrease_count` khớp với danh sách chi tiết `items`; trả JSON (`ResidencyReport`) hoặc tải về Excel (`.xlsx`) / PDF (`.pdf`) chuẩn mẫu `DOC-03` tiếng Việt có dấu (`Content-Disposition: attachment`).

#### ResidencyReportService

##### Thuộc tính
- Quy chuẩn cột báo cáo `DOC-03` gồm `apartment_code`, `household_code`, `full_name`, `date_of_birth`, `gender`, `cccd`, `permanent_address`, `relationship_to_head`, `residence_status`, `event_type`, `effective_date`.

##### Phương thức
- `build_report`: truy vấn nhân khẩu `is_deleted = False` tại các hộ, tạm trú `temporary_residences` còn hiệu lực trong kỳ `[from, to]`, tạm vắng `temporary_absences` và biến động tăng/giảm `residency_events` trong `[from, to]`, đảm bảo tổng cộng khớp với độ dài/tổng từng nhóm của `items` (`AC-11.1`).
- `export_xlsx_doc03` / `export_pdf_doc03`: kết xuất Excel (openpyxl) và PDF (WeasyPrint/ReportLab) hỗ trợ đầy đủ Unicode tiếng Việt theo mẫu `DOC-03` (`AC-11.2`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant B as BQT
    participant R as ReportsRouter
    participant S as ResidencyReportService
    participant DB as PostgreSQL

    B->>R: GET /api/v1/reports/residency?from=...&to=...&format=xlsx
    R->>R: Kiem tra role=BQT va from <= to
    R->>S: build_report(from, to, db)
    S->>DB: Query residents (not deleted), stays, absences, residency_events
    DB-->>S: Aggregated rows & counts
    alt format == xlsx hoac pdf
        S-->>R: Stream file DOC-03 (.xlsx/.pdf)
        R-->>B: 200 OK (File Attachment DOC-03)
    else JSON
        S-->>R: ResidencyReport
        R-->>B: 200 OK (JSON)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    residents ||--o{ residency_events : "phat sinh"
    temporary_residences ||--o{ residency_events : "lien ket"
    residents {
        bigint id PK
        bigint household_id FK
        text full_name
        date date_of_birth
        text cccd
        text permanent_address
        text residence_status
        boolean is_deleted
    }
    residency_events {
        bigint id PK
        bigint resident_id FK
        bigint temporary_residence_id FK
        text event_type
        date effective_date
        text reason
    }
```

#### Danh sách bảng
- **`residents`**, **`temporary_residences`**, **`temporary_absences`**, **`residency_events`**: Nguồn dữ liệu bất biến phục vụ tổng hợp báo cáo `DOC-03` và truy vết lịch sử biến động.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-11` / `AC-11.1` | `ReportsRouter.get_residency_report`, `ResidencyReportService.build_report`, `ResidencyReport` | Kiểm `from <= to`, loại `is_deleted = true`, tổng khớp `items` |
| `US-11` / `AC-11.2` | `ResidencyReportService.export_xlsx_doc03`, `export_pdf_doc03`, `ResidencyReportRow` | Xuất `.xlsx`/`.pdf` mẫu `DOC-03` tiếng Việt có dấu |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `GET /residents/{resident_id:int}/events` | Chưa có thiết kế Backend cho lịch sử biến động cư trú | Khởi tạo `listResidencyEvents` tại `routers/residents.py` (`ADMIN`, `ACCOUNTANT`) | `US-11` |
| Nguồn dữ liệu `models/residency.py` | Chưa gắn nguồn tạm trú/tạm vắng cho đối chiếu | Liên kết `models/residency.py` và `routers/temporary_stays.py` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi `DOC-03` trên Backend | Chưa chốt ranh giới `list_residency_events` với xuất `DOC-03` | Ghi nhận Sprint 3 mới có `list_residency_events`, chưa có service xuất `DOC-03` | `US-11`, `DOC-03` |
| Đối chiếu `openapi.yaml` & kiểm thử | Chưa xác nhận đồng bộ cuối kỳ | Xác nhận khớp `POLICE_REPORT.md`, `docs/openapi.yaml`, `database/01_schema.sql`, `test_us07_11_residency_stays.py` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `ReportsRouter` & `ResidencyReportService` | Chỉ có `list_residency_events`, chưa có xuất `DOC-03` | Bổ sung `GET /api/v1/reports/residency` tính `ResidencyReport` và xuất `.xlsx`/`.pdf` | `DOC-03`, `AC-11.1`, `AC-11.2` |
| RBAC `require_roles("BQT")` | Phân quyền `ADMIN` và `ACCOUNTANT` | Thu hẹp sang `require_roles("BQT")` (chặn `ADMIN`/`ACCOUNTANT` bằng `403`) | `NFR-011` |
| Liên kết `API_CONTRACT.md` | Còn dead link `API_CONTRACT.md` | Đã gỡ dead link `API_CONTRACT.md` | Đồng bộ SSOT |
