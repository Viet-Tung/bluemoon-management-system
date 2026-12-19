# Thiết kế Backend cụm Biến động Cư trú

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENCY_STAYS.md](../../../specs/sprint_3/RESIDENCY_STAYS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Biến động Cư trú nằm tại `models/residency.py`, `schemas/residency.py`, router `routers/temporary_stays.py` và phần endpoint biến động trong `routers/residents.py` & `routers/households.py`:

```text
backend/app/
├── main.py                       # Mount temporary_stays_router, households_router và residents_router tại /api/v1
├── models/
│   └── residency.py              # TemporaryResidence, TemporaryAbsence, ResidencyEvent
├── schemas/
│   └── residency.py              # TemporaryStay*, TemporaryAbsence*, ResidencyEvent*, ResidencyEventPage, ExpiringStay
└── routers/
    ├── households.py             # GET /households/{id:int}/events (ResidencyEventPage, AC-10.1)
    ├── residents.py              # GET/POST /residents/{id:int}/events (US-07, US-10; require_roles("BQT"))
    └── temporary_stays.py        # temporary-stays/*, expiring, temporary-absences/* (require_roles("BQT"))
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class TemporaryResidence {
        +int id
        +int household_id
        +int apartment_id
        +str full_name
        +str cccd
        +str no_cccd_reason
        +str permanent_address
        +date start_date
        +date end_date
        +str status
        +household_code() str
        +apartment_code() str
    }
    class TemporaryAbsence {
        +int id
        +int resident_id
        +date start_date
        +date end_date
        +str destination
        +str reason
        +str status
        +date returned_date
        +resident_name() str
        +household_id() int
        +household_code() str
    }
    class ResidencyEvent {
        +int id
        +int resident_id
        +int temporary_residence_id
        +str event_type
        +date effective_date
        +str reason
        +int created_by
    }
    class TemporaryStaysRouter {
        +list_temporary_stays(...) TemporaryStayPage
        +create_temporary_stay(...) TemporaryStay
        +update_temporary_stay(...) TemporaryStay
        +list_expiring_stays(db) List~ExpiringStay~
        +end_temporary_stay(...) TemporaryStay
        +list_temporary_absences(...) TemporaryAbsencePage
        +create_temporary_absence(...) TemporaryAbsence
        +update_temporary_absence(...) TemporaryAbsence
        +return_temporary_absence(...) TemporaryAbsence
    }
    TemporaryStaysRouter --> TemporaryResidence : "registers, extends & ends"
    TemporaryStaysRouter --> TemporaryAbsence : "creates, extends & returns"
    TemporaryStaysRouter --> ResidencyEvent : "auto logs TAM_TRU/TAM_VANG/TRO_VE/CHUYEN_DI"
```

#### TemporaryResidence

##### Thuộc tính
- `id`, `household_id`, `apartment_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `no_cccd_reason`, `phone`, `permanent_address`, `start_date`, `end_date`, `status` (`ACTIVE` | `EXPIRED` | `ENDED`), `note`, `created_by`.

##### Phương thức
- `household_code` và `apartment_code` tính qua quan hệ `household`/`apartment`; kiểm chuẩn có `cccd` hoặc `no_cccd_reason` (`D-08`), khoảng ngày `end_date > start_date` khi tạo (`01_schema.sql`), `end_date >= start_date` khi gia hạn trong `TemporaryStayCreate`/`TemporaryStayUpdate`, và chống chồng lấn thời hạn với hồ sơ `ACTIVE` (`409 STAY_PERIOD_OVERLAP`).

#### TemporaryAbsence

##### Thuộc tính
- `id`, `resident_id`, `start_date`, `end_date`, `destination`, `reason`, `status` (`ACTIVE` | `EXPIRED` | `ENDED` | `RETURNED`), `returned_date`, `created_by`.

##### Phương thức
- `resident_name`, `household_id`, `household_code` suy từ relation `resident`; kiểm chuẩn nhân khẩu phải ở trạng thái `THUONG_TRU` (`409 RESIDENT_NOT_PERMANENT`), khoảng ngày `end_date >= start_date`, và chống chồng lấn với hồ sơ tạm vắng `ACTIVE` (`409 ABSENCE_PERIOD_OVERLAP`) qua `TemporaryAbsenceCreate`/`TemporaryAbsenceUpdate`.

#### ResidencyEvent

##### Thuộc tính
- `id`, `resident_id`, `temporary_residence_id`, `event_type`, `effective_date`, `reason`, `created_by`, `created_at`.

##### Phương thức
- Lưu bất biến các sự kiện phát sinh từ `create_residency_event` (`routers/residents.py`, giới hạn 4 loại `CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`; trả `409 HEAD_CANNOT_LEAVE` / `409 INVALID_RESIDENT_STATUS`) và tự động từ `create_temporary_stay`, `end_temporary_stay`, `create_temporary_absence`, `return_temporary_absence`; truy vấn phân trang `ResidencyEventPage` theo nhân khẩu (`GET /residents/{id}/events`) và theo toàn hộ (`GET /households/{id}/events`, `AC-10.1`).

#### TemporaryStaysRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Temporary stays"])`, hằng `_EXPIRING_WARNING_DAYS = 15`, phân quyền bắt buộc `require_roles("BQT")` (`ADMIN` và `ACCOUNTANT` bị chặn `403`).

##### Phương thức
- `create_temporary_stay`: xác thực `Household` & `Apartment` tồn tại, `Household.status == 'ACTIVE'`, không có hộ khác đang ở `apartment_id`, kiểm tra không trùng thời hạn tạm trú `ACTIVE` (`409 STAY_PERIOD_OVERLAP`), tạo `ResidencyEvent (TAM_TRU)` và `AuditLog`.
- `update_temporary_stay` & `update_temporary_absence`: gia hạn hoặc cập nhật thông tin hồ sơ `ACTIVE` (`409 ALREADY_ENDED` nếu đã kết thúc/báo về), kiểm tra `end_date >= start_date` và không chồng lấn thời hạn (`409 STAY_PERIOD_OVERLAP` / `409 ABSENCE_PERIOD_OVERLAP`), ghi `AuditLog`.
- `list_expiring_stays`: tổng hợp `TemporaryResidence` và `TemporaryAbsence` (`status == 'ACTIVE'`, `end_date <= today + 15 days`), tính `days_left`, cờ `is_overdue` (`days_left < 0`) và `days_overdue` (`max(0, -days_left)`), sắp xếp theo `days_left ASC` (`AC-09.1`, `AC-09.2`).
- `end_temporary_stay` và `return_temporary_absence`: truy vấn `.with_for_update()` độc lập không kèm `joinedload`, đồng bộ trạng thái `Resident`/`ResidencyEvent` và ghi `AuditLog` trong cùng 1 transaction ACID.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant B as BQT
    participant R as TemporaryStaysRouter
    participant DB as PostgreSQL

    B->>R: POST /api/v1/temporary-absences/{id}/return (returned_date)
    R->>DB: SELECT TemporaryAbsence FOR UPDATE
    R->>DB: SELECT Resident FOR UPDATE
    R->>R: Kiem tra role=BQT, status=ACTIVE va returned_date >= start_date
    R->>DB: UPDATE absence=RETURNED, resident=THUONG_TRU
    R->>DB: INSERT ResidencyEvent (TRO_VE) + AuditLog
    R->>DB: COMMIT
    R-->>B: 200 OK (TemporaryAbsence)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ temporary_residences : "tiep nhan"
    apartments ||--o{ temporary_residences : "dia chi"
    residents ||--o{ temporary_absences : "khai bao"
    residents ||--o{ residency_events : "lich su"
    temporary_residences ||--o{ residency_events : "lien ket"
    temporary_residences {
        bigint id PK
        bigint household_id FK
        bigint apartment_id FK
        text cccd
        text no_cccd_reason
        date start_date
        date end_date
        text status
    }
    temporary_absences {
        bigint id PK
        bigint resident_id FK
        date start_date
        date end_date
        text status
        date returned_date
    }
    residency_events {
        bigint id PK
        bigint resident_id FK
        bigint temporary_residence_id FK
        text event_type
        date effective_date
    }
```

#### Danh sách bảng
- **`temporary_residences`**, **`temporary_absences`**, **`residency_events`**: Lưu toàn bộ trạng thái cư trú tạm thời và lịch sử biến động, gắn khóa ngoại chuẩn về `households`, `apartments`, `residents` và `users` kèm ràng buộc `no_cccd_reason` và `status`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-07` / `AC-07.1` | `create_residency_event` (`routers/residents.py`), `ResidencyEvent` | Ghi `CHUYEN_DEN`, đặt `THUONG_TRU`, ghi `AuditLog` |
| `US-07` / `AC-07.2` | `create_residency_event` (`routers/residents.py`), `ResidencyEvent` | Ghi `CHUYEN_DI`/`QUA_DOI`, cập nhật trạng thái không xóa vật lý |
| `US-07` / `AC-07.3` | `create_residency_event` (`routers/residents.py`) | Hỗ trợ trẻ `SINH` chưa có CCCD kèm lý do hợp lệ |
| `US-07` / `AC-07.4` | `create_residency_event` (`routers/residents.py`) | Chặn Chủ hộ (`409 HEAD_CANNOT_LEAVE`), `INVALID_RESIDENT_STATUS` |
| `US-08` / `AC-08.1` | `TemporaryStaysRouter.create_temporary_stay`, `TemporaryResidence` | Hỗ trợ `no_cccd_reason`, tự sinh `ResidencyEvent (TAM_TRU)` |
| `US-08` / `AC-08.2` | `TemporaryStayCreate`, `TemporaryStayUpdate`, `TemporaryAbsenceCreate`, `TemporaryAbsenceUpdate` | Chặn khoảng ngày không hợp lệ (`400 VALIDATION_ERROR`) |
| `US-08` / `AC-08.3` | `TemporaryStaysRouter.create_temporary_absence`, `TemporaryAbsence` | Kiểm `THUONG_TRU` (`409 RESIDENT_NOT_PERMANENT`), sinh `TAM_VANG` |
| `US-08` / `AC-08.4` | `TemporaryStaysRouter.return_temporary_absence`, `end_temporary_stay` | Khóa `FOR UPDATE`, sinh `TRO_VE` / `CHUYEN_DI` |
| `US-08` / `AC-08.5` | `TemporaryStaysRouter` (`create`/`update` stay & absence) | Chặn trùng thời hạn `STAY_PERIOD_OVERLAP` / `ABSENCE_PERIOD_OVERLAP` |
| `US-09` / `AC-09.1` | `TemporaryStaysRouter.list_expiring_stays` (`_EXPIRING_WARNING_DAYS = 15`) | Liệt kê hồ sơ sắp hết hạn kèm `days_left` |
| `US-09` / `AC-09.2` | `TemporaryStaysRouter.list_expiring_stays`, `ExpiringStay` | Đánh dấu `is_overdue`, `days_overdue`, xếp quá hạn trước |
| `US-10` / `AC-10.1` | `GET /households/{id:int}/events` (`routers/households.py`), `GET /residents/{id:int}/events` | Trả `ResidencyEventPage` theo thứ tự thời gian |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Module Biến động cư trú | Chưa có thiết kế mô hình, schema và router cư trú | Khởi tạo `models/residency.py`, `schemas/residency.py`, `routers/temporary_stays.py`, endpoint biến động ở `routers/residents.py` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt bảo vệ `create_residency_event` | Thiếu kiểm tra hộ `ACTIVE`, trạng thái nhân khẩu, Chủ hộ và ngày hiệu lực | Bổ sung đủ chốt bảo vệ và tự đóng `TemporaryAbsence` đang `ACTIVE` | `BUG_BE_US_07_RESIDENCY_GUARDS_01` |
| `other_household_occupancy` | Thiếu kiểm tra hộ khác cư trú trong `create_temporary_stay` | Chặn đăng ký tạm trú khi căn hộ có hộ khác đang ở | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |
| Khóa dòng `.with_for_update()` | Gọi `.with_for_update()` chung với `joinedload` | Tách khóa dòng độc lập ở `end_temporary_stay`, `return_temporary_absence` | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |
| Ngày hiệu lực `effective_date` | Chưa chuẩn hóa ngày kết thúc tạm trú | Dùng `effective_date = max(date.today(), stay.start_date)` | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đồng bộ cuối kỳ | Chốt tài liệu khớp `RESIDENCY_STAYS.md`, `docs/openapi.yaml`, `database/01_schema.sql`, `test_us07_11_residency_stays.py` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `require_roles("BQT")` | Router khóa theo `ADMIN` | Chuyển toàn cụm sang `require_roles("BQT")` | Đồng bộ SSOT |
| `GET /households/{id}/events` | Chưa liệt kê endpoint lịch sử toàn hộ | Bổ sung `GET /households/{id}/events` (`ResidencyEventPage`) | `AC-10.1` |
| `PATCH` gia hạn/sửa đổi | Chưa có `update_temporary_stay`, `update_temporary_absence` | Bổ sung 2 endpoint `PATCH` kèm kiểm tra `ALREADY_ENDED` | Đồng bộ SSOT |
| `no_cccd_reason` | Chưa mô tả trường lý do chưa cấp CCCD | Bổ sung `no_cccd_reason` trên `TemporaryResidence` | `D-08` |
| Kiểm tra chồng lấn & mã lỗi | Thiếu `STAY_PERIOD_OVERLAP`, `ABSENCE_PERIOD_OVERLAP`, `HEAD_CANNOT_LEAVE` | Bổ sung đủ chốt chồng lấn và mã lỗi `RESIDENT_NOT_PERMANENT`/`HEAD_CANNOT_LEAVE` | `AC-08.5`, `AC-07.4` |
| `is_overdue` / `days_overdue` | Thiếu cờ và số ngày quá hạn trên `ExpiringStay` | Bổ sung tính `is_overdue`, `days_overdue` trong `list_expiring_stays` | `AC-09.2` |
| Liên kết `API_CONTRACT.md` | Còn dead link `API_CONTRACT.md` | Đã gỡ dead link `API_CONTRACT.md` | Đồng bộ SSOT |
