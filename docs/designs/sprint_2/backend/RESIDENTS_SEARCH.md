# Thiết kế Backend cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENTS_SEARCH.md](../../../specs/sprint_2/RESIDENTS_SEARCH.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhân khẩu và Tìm kiếm gồm các router `residents.py`, `import_data.py`, `search.py`, service `import_service.py` và các schema tương ứng (sử dụng ORM model `Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `Vehicle`, `User`, `Role`, `AuditLog`):

```text
backend/app/
├── main.py                       # Mount residents_router, import_data_router, search_router
├── schemas/
│   ├── resident.py               # _validate_cccd, ResidentCreate, ResidentUpdate, ResidentResponse, ResidentPage
│   ├── import_data.py            # ImportResult
│   └── search.py                 # SearchEntityType, SearchHit, SearchResult
├── services/
│   └── import_service.py         # import_residents_excel + helpers (_parse_date, _normalize_gender, _is_truthy)
└── routers/
    ├── residents.py              # GET /households/{id}/residents, POST, GET/PATCH/DELETE /residents/{id} (+ events ở Sprint 3)
    ├── import_data.py            # POST /api/v1/import/excel (UploadFile, 10MB max)
    └── search.py                 # GET /api/v1/search (_calc_relevance_score, global_search)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ResidentsRouter {
        +list_household_residents(household_id, page, page_size, residence_status, include_deleted, db, current_user) ResidentPage
        +create_resident(household_id, req, request, db, current_user) ResidentResponse
        +get_resident(resident_id, db) ResidentResponse
        +update_resident(resident_id, req, request, db, current_user) ResidentResponse
        +delete_resident(resident_id, request, reason, db, current_user) None
    }
    class ImportDataRouter {
        +import_excel(request, file, db, current_user) ImportResult
    }
    class ImportService {
        +import_residents_excel(file_bytes, db, current_user_id, client_ip, user_agent) ImportResult
    }
    class SearchRouter {
        -_calc_relevance_score(fields, q_lower) int
        +global_search(q, limit, db) SearchResult
    }
    ImportDataRouter --> ImportService : "delegates .xlsx"
    ImportService --> AuditLog : "IMPORT_EXCEL"
    ResidentsRouter --> AuditLog : "CREATE/UPDATE/DELETE_RESIDENT"
```

#### ResidentsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Residents"])`, gắn tại `/api/v1`.

##### Phương thức
- `list_household_residents(...)`: chỉ `ADMIN` với `include_deleted = True` mới xem được bản ghi đã xóa mềm; lọc `residence_status`; sắp `is_head DESC, id ASC`.
- `create_resident(...)`: kiểm tra hộ tồn tại (`404 NOT_FOUND`), tuổi `>= 14` bắt buộc `cccd`, không trùng `cccd` (`DUPLICATE_CCCD`), tối đa 1 chủ hộ hoạt động (`residence_status IN ('THUONG_TRU', 'TAM_VANG')`), bắt `IntegrityError` và ghi `AuditLog`.
- `update_resident(...)`: kiểm tra `date_of_birth` hoặc `cccd` chỉ khi có mặt trong `model_fields_set`; bắt `IntegrityError` (`DUPLICATE_CCCD`); ghi `AuditLog`.
- `delete_resident(...)`: từ chối `reason` toàn khoảng trắng (`400`), chặn xóa Chủ hộ khi hộ `ACTIVE` (`409 CANNOT_DELETE_HEAD`), cập nhật `is_deleted = True`, `deleted_at`, `deleted_by`, `delete_reason` và ghi `AuditLog`.

#### ImportService

##### Thuộc tính
- Bảng ánh xạ từ khóa 12 cột Excel (`7` cột bắt buộc: `apartment_code`, `floor`, `area_m2`, `household_code`, `full_name`, `date_of_birth`, `gender`) và bộ đếm `errors`, `file_apartments`, `file_households`, `file_cccds`, `apt_to_household`.

##### Phương thức
- `_calculate_age`, `_parse_date`, `_is_truthy`, `_normalize_gender`: chuẩn hóa kiểu dữ liệu từng ô Excel.
- `import_residents_excel(...)`: đọc `openpyxl.load_workbook(..., data_only=True)`, kiểm tra toàn bộ file & đối chiếu DB (căn hộ đang có hộ ở, mã hộ trùng, CCCD trùng); nếu có lỗi thì `db.rollback()` và ném `422 IMPORT_FAILED`; nếu hợp lệ thì ghi toàn bộ trong 1 transaction ACID và sinh tài khoản `RESIDENT` tự động.

#### SearchRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Search"])` gắn tại `/api/v1/search`, phân quyền `ADMIN`, `ACCOUNTANT`, `TREASURER`.

##### Phương thức
- `_calc_relevance_score(fields, q_lower)`: cho điểm `0` (exact), `1` (prefix), `2` (substring), `3` (khác).
- `global_search(q, limit, db)`: escape wildcard `\`, `%`, `_`; dùng `selectinload` tránh nhân bản dòng trên `Household` & `Apartment`; chuẩn hóa biển số xe (`canon_plate_col` bỏ `' '`, `'-'`, `'.'`); gộp kết quả 4 nhóm `HOUSEHOLD`, `RESIDENT`, `APARTMENT`, `VEHICLE`, sắp tăng dần theo score rồi cắt `[:limit]`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant A as Admin
    participant R as ImportDataRouter
    participant S as ImportService
    participant DB as PostgreSQL

    A->>R: POST /api/v1/import/excel (multipart .xlsx <= 10MB)
    R->>S: import_residents_excel(bytes, db, user_id, sanitize_ip)
    S->>S: Quet dong Excel va kiem tra chong cheo noi bo
    S->>DB: SELECT Apartment / Occupancy / Household / Resident (check conflict)
    alt Co loi du lieu hoac trung lap
        S->>DB: ROLLBACK
        S-->>A: 422 IMPORT_FAILED (details sorted by row)
    else Hop le 100%
        S->>DB: INSERT Apartments, Households, Occupancies, Users, Residents, AuditLog
        S->>DB: COMMIT
        S-->>A: 200 OK (ImportResult)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    households ||--o{ residents : "gom nhan khau"
    users ||--o{ residents : "xoa mem"
    apartments ||--o{ apartment_occupancies : "gan"
    households ||--o{ apartment_occupancies : "cu tru"
    residents {
        bigint id PK
        bigint household_id FK
        varchar full_name
        date date_of_birth
        varchar gender
        varchar cccd
        boolean is_head
        varchar residence_status
        boolean is_deleted
        bigint deleted_by FK
        text delete_reason
    }
```

#### Danh sách bảng
- **`residents`**: Áp dụng 2 partial unique index tại PostgreSQL: `ux_residents_cccd` (`cccd IS NOT NULL AND is_deleted = false`) và `ux_residents_one_head` (`is_head = true AND is_deleted = false AND residence_status IN ('THUONG_TRU', 'TAM_VANG')`).
- **`apartments`, `households`, `apartment_occupancies`, `users`, `vehicles`**: Tham gia kiểm tra tính duy nhất trong quá trình `import_residents_excel` và `global_search`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế Backend cho quản lý nhân khẩu, import Excel và tìm kiếm Omnibox.

#### Nội dung mới
- Thiết kế và triển khai `ResidentsRouter` (`routers/residents.py`, `schemas/resident.py`) đáp ứng các thao tác CRUD, phân trang và xóa mềm nhân khẩu.
- Thiết kế `ImportDataRouter` (`routers/import_data.py`) kết hợp `ImportService` (`services/import_service.py`) thực hiện kiểm tra hợp lệ 2 pha và ghi giao dịch ACID từ tệp `.xlsx`.
- Thiết kế `SearchRouter` (`routers/search.py`, `schemas/search.py`) cung cấp tìm kiếm đa thực thể `global_search` xếp hạng độ liên quan qua `_calc_relevance_score`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp phát hiện các sai sót: thiếu lọc trạng thái chủ hộ đang hoạt động (`BUG_BE_US_05_HEAD_STATUS_FILTER_01`), ép kiểm tra quy tắc tuổi 14 ngay cả khi không sửa ngày sinh/CCCD (`BUG_BE_US_05_PATCH_AGE14_LOCK_02`), thiếu tham số `reason` khi xóa logic (`BUG_BE_US_06_DELETE_REASON_03`), thiếu chuẩn hóa dấu `'-'`/`. '` trên biển số trong `global_search` (`BUG_BE_US_23_PLATE_SEARCH_04`), và thiếu `sanitize_ip_address`.

#### Nội dung mới
- Bổ sung lọc trạng thái chủ hộ đang hoạt động (`THUONG_TRU`, `TAM_VANG`) khớp partial index `ux_residents_one_head`, tách kiểm tra quy tắc tuổi 14 qua `model_fields_set` và bổ sung `IntegrityError` guard cho `create_resident` và `update_resident`.
- Bổ sung tham số query `reason` tùy chọn khi xóa logic, chuẩn hóa biển số bỏ `' '`, `'-'`, `'.'` trong `global_search` và áp dụng đồng bộ `sanitize_ip_address`.

### v1.2

#### Nội dung cũ
- Tài liệu OpenAPI chưa khai báo `residence_status`, `include_deleted` trên `/households/{id}/residents` và tham số `reason` tùy chọn trên `DELETE /residents/{id}`.

#### Nội dung mới
- Cập nhật đầy đủ các tham số truy vấn trên vào `docs/openapi.yaml` để đồng bộ hợp đồng API với cài đặt của `ResidentsRouter`.

### v1.3

#### Nội dung cũ
- `residents.py` mới dừng ở CRUD cơ bản, chưa có API biến động cư trú (`US-07`, `US-11`).

#### Nội dung mới
- Trong giai đoạn Sprint 3, mở rộng `residents.py` với `GET/POST /residents/{resident_id:int}/events` (được mô tả chi tiết tại thiết kế cụm Biến động Cư trú).
- Rà soát hoàn thiện tài liệu thiết kế Backend cuối Sprint, đồng bộ với đặc tả `RESIDENTS_SEARCH.md` (`v1.3`), `docs/openapi.yaml`, lược đồ CSDL và kiểm thử tích hợp.
