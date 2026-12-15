# Thiết kế Backend cụm Báo cáo Công an

## Phiên bản hiện tại
v1.1

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [POLICE_REPORT.md](../../../specs/sprint_3/POLICE_REPORT.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Báo cáo Công an ở tầng Backend hiện khai thác endpoint `list_residency_events` trong `routers/residents.py` cùng dữ liệu từ `models/residency.py` và các truy vấn danh sách tạm trú/tạm vắng tại `routers/temporary_stays.py`:

```text
backend/app/
├── models/
│   ├── property.py              # Resident (full_name, cccd, residence_status, is_deleted)
│   └── residency.py             # ResidencyEvent, TemporaryResidence, TemporaryAbsence
├── schemas/
│   └── residency.py             # ResidencyEvent, ResidencyEventType
└── routers/
    ├── residents.py             # GET /api/v1/residents/{resident_id:int}/events (list_residency_events)
    └── temporary_stays.py       # GET /temporary-stays, GET /temporary-stays/expiring, GET /temporary-absences
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ResidentEventsReadRouter {
        +list_residency_events(resident_id, db) List
    }
    class ResidencyEventSchema {
        +int id
        +int resident_id
        +int temporary_residence_id
        +ResidencyEventType event_type
        +date effective_date
        +str reason
        +int created_by
        +datetime created_at
    }
    ResidentEventsReadRouter --> ResidencyEventSchema : "returns ordered DESC"
```

#### ResidentEventsReadRouter

##### Thuộc tính
- `router`: Gắn trong `residents_router` tại `/api/v1/residents/{resident_id:int}/events`, phân quyền `require_roles("ADMIN", "ACCOUNTANT")`.

##### Phương thức
- `list_residency_events(resident_id, db)`: kiểm tra nhân khẩu tồn tại với `is_deleted = False` (nếu không trả `404 NOT_FOUND`), truy vấn `ResidencyEvent` lọc theo `resident_id`, sắp xếp `effective_date DESC, id DESC` và trả danh sách `ResidencyEventSchema`.
- **Ghi chú phạm vi**: Tại phiên bản `HEAD`, chưa cài đặt service/endpoint xuất tệp gộp toàn khu `DOC-03` (như `export_police_report_pdf`/`xlsx`) trong `routers/reports.py` hay `services/`.

#### ResidencyEventSchema

##### Thuộc tính
- `id`, `resident_id`, `temporary_residence_id`, `event_type` (`ResidencyEventType`), `effective_date`, `reason`, `created_by`, `created_at`.

##### Phương thức
- Ánh xạ `ConfigDict(from_attributes=True, extra="ignore")` từ ORM `ResidencyEvent`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin / Accountant
    participant R as ResidentsRouter
    participant DB as PostgreSQL

    C->>R: GET /api/v1/residents/{resident_id}/events
    R->>DB: SELECT Resident WHERE id = resident_id AND is_deleted = false
    alt Khong ton tai hoac da xoa mem
        R-->>C: 404 NOT_FOUND
    else Ton tai
        R->>DB: SELECT * FROM residency_events WHERE resident_id = id ORDER BY effective_date DESC, id DESC
        DB-->>R: List[ResidencyEvent]
        R-->>C: 200 OK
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
        varchar full_name
        varchar cccd
        varchar residence_status
        boolean is_deleted
    }
    residency_events {
        bigint id PK
        bigint resident_id FK
        bigint temporary_residence_id FK
        varchar event_type
        date effective_date
        text reason
    }
```

#### Danh sách bảng
- **`residency_events`**: Lưu toàn bộ dòng lịch sử biến động cư trú; không sửa đổi hay xóa bản ghi.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế Backend cho endpoint truy vấn lịch sử biến động cư trú phục vụ `US-11`.

#### Nội dung mới
- Thiết lập thiết kế Backend cho endpoint `GET /api/v1/residents/{resident_id:int}/events` (`operationId: listResidencyEvents`) tại `routers/residents.py`, áp dụng phân quyền `require_roles("ADMIN", "ACCOUNTANT")` và trả danh sách `ResidencyEventSchema` sắp giảm dần theo `effective_date DESC, id DESC` đồng bộ với `docs/openapi.yaml`.
- Kết nối khai thác dữ liệu từ `models/residency.py` và các truy vấn tạm trú/tạm vắng trong `routers/temporary_stays.py`.

### v1.1

#### Nội dung cũ
- Cần ghi nhận chính xác phạm vi thiết kế Backend của `US-11` khi đối chiếu với mô tả biểu mẫu tổng hợp `DOC-03` trong `Plan.pdf` trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Thiết kế Backend cụm Báo cáo Công an cho giai đoạn nghiệm thu cuối Sprint 3.
- Giữ nguyên ghi chú phạm vi cụ thể: `list_residency_events` là endpoint Backend chính thức của `US-11` trong Sprint 3, chưa cài đặt service hay endpoint xuất gộp nhị phân `DOC-03` trên `routers/reports.py` hay `services/`.
- Xác nhận đồng bộ nhất quán giữa thiết kế Backend với đặc tả `POLICE_REPORT.md`, hợp đồng API `docs/openapi.yaml`, lược đồ `database/01_schema.sql` và bộ kiểm thử tích hợp `test_us07_11_residency_stays.py`.
