# Thiết kế Backend cụm Nhân khẩu Tìm kiếm

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENTS_SEARCH.md](../../../specs/sprint_2/RESIDENTS_SEARCH.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhân khẩu và Tìm kiếm đặt tại router `residents.py`, `import_data.py`, `search.py`, service `import_service.py` và các schema tương ứng (phối hợp với `Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `Vehicle`, `FeeType`, `User`, `Role`, `AuditLog`):

```text
backend/app/
├── main.py                       # Mount residents_router, import_data_router, search_router (/api/v1)
├── schemas/
│   ├── resident.py               # ResidentCreate (permanent_address, no_cccd_reason, arrival_event), ResidentUpdate, Resident, ResidentPage
│   ├── import_data.py            # ImportPreviewResult, ImportResult (+ created_accounts)
│   └── search.py                 # SearchEntityType (+ FEE_TYPE), SearchHit, SearchResult
├── services/
│   └── import_service.py         # preview_residents_excel, import_residents_excel
└── routers/
    ├── residents.py              # GET /households/{id}/residents, POST, GET/PATCH/DELETE /residents/{id} (chỉ BQT)
    ├── import_data.py            # POST /api/v1/import/excel/preview, POST /api/v1/import/excel (chỉ BQT)
    └── search.py                 # GET /api/v1/search (BQT & ACCOUNTANT; hỗ trợ không dấu + NFR-011)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class ResidentsRouter {
        +list_household_residents(household_id, page, page_size, residence_status, include_deleted, db, current_user) ResidentPage
        +create_resident(household_id, req, request, db, current_user) Resident
        +get_resident(resident_id, db, current_user) Resident
        +update_resident(resident_id, req, request, db, current_user) Resident
        +delete_resident(resident_id, request, reason, db, current_user) None
    }
    class ImportDataRouter {
        +preview_excel(file, current_user, db) ImportPreviewResult
        +import_excel(request, file, db, current_user) ImportResult
    }
    class ImportService {
        +preview_residents_excel(file_bytes, db) ImportPreviewResult
        +import_residents_excel(file_bytes, db, current_user_id, ip, ua) ImportResult
    }
    class SearchRouter {
        +global_search(q, limit, db, current_user) SearchResult
    }
    ImportDataRouter --> ImportService : "preview & commit .xlsx"
    ImportService --> AuditLog : "IMPORT_EXCEL"
    ResidentsRouter --> AuditLog : "CREATE/UPDATE/DELETE_RESIDENT"
```

#### ResidentsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Residents"])`, gắn tại `/api/v1`, mọi thao tác đọc/ghi giới hạn `require_roles("BQT")` (`ADMIN` và `ACCOUNTANT` bị chặn `403 FORBIDDEN` theo `NFR-011`).

##### Phương thức
- `list_household_residents(...)` & `get_resident(...)`: chỉ `BQT` với `include_deleted = True` mới xem bản ghi đã xóa mềm; lọc `residence_status`; sắp `is_head DESC, id ASC`.
- `create_resident(...)`: kiểm tra hộ tồn tại (`404 NOT_FOUND`) và đang `ACTIVE` (`409 HOUSEHOLD_INACTIVE`), bắt buộc `permanent_address`, kiểm tra `cccd` hợp lệ hoặc có `no_cccd_reason` đối với trẻ nhỏ (`D-08`), kiểm tra trùng `cccd` (`409 DUPLICATE_CCCD` kèm `apartment_code` trong `details`), tối đa 1 chủ hộ hoạt động (`residence_status IN ('THUONG_TRU', 'TAM_VANG')` $\rightarrow$ `409 HEAD_ALREADY_EXISTS`), hỗ trợ `arrival_event` nếu có, bắt `IntegrityError` và ghi `AuditLog (CREATE_RESIDENT)`.
- `update_resident(...)`: kiểm tra các trường hiện diện trong `model_fields_set` (quy tắc `cccd` / `no_cccd_reason`, `permanent_address`), bắt `IntegrityError` (`409 DUPLICATE_CCCD` kèm Mã căn hộ), ghi `AuditLog (UPDATE_RESIDENT)`.
- `delete_resident(...)`: từ chối `reason` toàn khoảng trắng (`400 VALIDATION_ERROR`), chặn xóa Chủ hộ khi hộ `ACTIVE` (`409 CANNOT_DELETE_HEAD`), cập nhật `is_deleted = True`, `deleted_at`, `deleted_by`, `delete_reason`, ghi `AuditLog (DELETE_RESIDENT)` và trả `204`.

#### ImportService

##### Thuộc tính
- Bảng ánh xạ cột chuẩn theo `DOC-01` (gồm `apartment_code`, `address`, `floor`, `area_m2`, `household_code`, `contact_phone`, `full_name`, `date_of_birth`, `gender`, `relationship_to_head`, `permanent_address`, `cccd`, `no_cccd_reason`) và bộ thu thập lỗi/trùng lặp nội file & CSDL.

##### Phương thức
- `preview_residents_excel(file_bytes, db)`: phân tích `openpyxl.load_workbook(..., data_only=True)`, kiểm tra cấu trúc cột, `area_m2 > 0`, `address`/`permanent_address`, quy tắc `cccd`/`no_cccd_reason`, trùng Mã căn hộ/mã hộ/CCCD mà **không ghi CSDL**, trả về `ImportPreviewResult` (`total_rows`, `valid_rows`, `error_rows`, `errors`).
- `import_residents_excel(...)`: xác thực lại toàn bộ file & CSDL; nếu có lỗi thì `db.rollback()` và ném `422 IMPORT_FAILED`; nếu sạch 100% thì ghi đồng loạt `Apartment`, `Household`, `ApartmentOccupancy`, `User (RESIDENT)`, `Resident`, `AuditLog (IMPORT_EXCEL)` trong 1 transaction ACID và trả `ImportResult` kèm `households_created`, `residents_created`, `created_accounts`.

#### SearchRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["Search"])` gắn tại `/api/v1/search`, phân quyền `require_roles("BQT", "ACCOUNTANT")` (`ADMIN` và `TREASURER` nhận `403 FORBIDDEN`).

##### Phương thức
- `global_search(q, limit, db, current_user)`: chuẩn hóa `q` dạng không dấu tiếng Việt và chữ thường (`unicodedata`/bảng bỏ dấu, hỗ trợ `pg_trgm`), thoát wildcard SQL, thực thi lọc theo vai trò:
  - **`BQT`:** tìm trên cả `HOUSEHOLD`, `APARTMENT`, `RESIDENT` (tên, CCCD, SĐT), `VEHICLE` (biển số chuẩn hóa bỏ `' '`, `'-'`, `'.'`) và `FEE_TYPE` (`FeeType.name`, `code`).
  - **`ACCOUNTANT` (`NFR-011`, `AC-23.5`):** chỉ truy vấn **`HOUSEHOLD`** (theo Mã căn hộ hoặc tên Chủ hộ), **`APARTMENT`** (Mã căn hộ/địa chỉ) và **`FEE_TYPE`** (tên/mã khoản thu); tuyệt đối bỏ qua truy vấn `RESIDENT` (không tra CCCD, không trả nhân khẩu cá nhân) và `VEHICLE`.
  - Xếp hạng độ liên quan (khớp hoàn toàn $\rightarrow$ tiền tố $\rightarrow$ chuỗi con) và trả `SearchResult` trong $\le 1\text{s}$ (`1.000` Hộ / `5.000` Nhân khẩu).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant B as BQT Client
    participant R as ImportDataRouter
    participant S as ImportService
    participant DB as PostgreSQL

    B->>R: POST /api/v1/import/excel/preview (.xlsx <= 10MB)
    R->>S: preview_residents_excel(bytes, db)
    S->>DB: SELECT kiem tra trung Apartment / Household / CCCD (chi doc)
    S-->>B: 200 OK ImportPreviewResult (valid_rows, error_rows, errors)

    B->>R: POST /api/v1/import/excel (xac nhan nhap)
    R->>S: import_residents_excel(bytes, db, user_id, ip, ua)
    alt Co loi du lieu hoac trung lap
        S->>DB: ROLLBACK
        S-->>B: 422 IMPORT_FAILED (details sorted by row)
    else Hop le 100%
        S->>DB: INSERT Apartments, Households, Occupancies, Users, Residents, AuditLog
        S->>DB: COMMIT
        S-->>B: 200 OK ImportResult (+ created_accounts)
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
        text full_name
        date date_of_birth
        text gender
        text cccd
        text no_cccd_reason
        text permanent_address
        boolean is_head
        text residence_status
        boolean is_deleted
        bigint deleted_by FK
        text delete_reason
    }
```

#### Danh sách bảng
- **`residents`**: Chứa `permanent_address`, `no_cccd_reason`, 2 partial unique index tại PostgreSQL (`ux_residents_cccd` và `ux_residents_one_head`).
- **`apartments`, `households`, `apartment_occupancies`, `users`, `vehicles`, `fee_types`**: Tham gia kiểm tra tính duy nhất trong quá trình preview/import và truy vấn không dấu qua `global_search`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân trang | Chưa có thiết kế Backend cho quản lý nhân khẩu, import Excel và tìm kiếm Omnibox. | Thiết kế và triển khai `ResidentsRouter` (`routers/residents.py`, `schemas/resident.py`) đáp ứng các thao tác CRUD, phân trang và xóa mềm nhân khẩu. | Khởi tạo phiên bản |
| Thay đổi #2 | — | Thiết kế `ImportDataRouter` (`routers/import_data.py`) kết hợp `ImportService` (`services/import_service.py`) thực hiện kiểm tra hợp lệ 2 pha và ghi giao dịch ACID từ tệp `.xlsx`. | Khởi tạo phiên bản |
| Thay đổi #3 | — | Thiết kế `SearchRouter` (`routers/search.py`, `schemas/search.py`) cung cấp tìm kiếm đa thực thể `global_search` xếp hạng độ liên quan qua `_calc_relevance_score`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp phát hiện các sai sót: thiếu lọc trạng thái chủ hộ đang hoạt động (`BUG_BE_US_05_HEAD_STATUS_FILTER_01`), ép kiểm tra quy tắc tuổi 14 ngay cả khi không sửa ngày sinh/CCCD (`BUG_BE_US_05_PATCH_AGE14_LOCK_02`), thiếu tham số `reason` khi xóa logic (`BUG_BE_US_06_DELETE_REASON_03`), thiếu chuẩn hóa dấu `'-'`/`. '` trên biển số trong `global_search` (`BUG_BE_US_23_PLATE_SEARCH_04`), và thiếu `sanitize_ip_address`. | Bổ sung lọc trạng thái chủ hộ đang hoạt động (`THUONG_TRU`, `TAM_VANG`) khớp partial index `ux_residents_one_head`, tách kiểm tra quy tắc tuổi 14 qua `model_fields_set` và bổ sung `IntegrityError` guard cho `create_resident` và `update_resident`. | `BUG_BE_US_05_HEAD_STATUS_FILTER_01`, `BUG_BE_US_05_PATCH_AGE14_LOCK_02`, `BUG_BE_US_06_DELETE_REASON_03`, `BUG_BE_US_23_PLATE_SEARCH_04` |
| Thay đổi #2 | — | Bổ sung tham số query `reason` tùy chọn khi xóa logic, chuẩn hóa biển số bỏ `' '`, `'-'`, `'.'` trong `global_search` và áp dụng đồng bộ `sanitize_ip_address`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Tài liệu OpenAPI chưa khai báo `residence_status`, `include_deleted` trên `/households/{id}/residents` và tham số `reason` tùy chọn trên `DELETE /residents/{id}`. | Cập nhật đầy đủ các tham số truy vấn trên vào `docs/openapi.yaml` để đồng bộ hợp đồng API với cài đặt của `ResidentsRouter`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | `residents.py` mới dừng ở CRUD cơ bản, chưa có API biến động cư trú (`US-07`, `US-11`). | Trong giai đoạn Sprint 3, mở rộng `residents.py` với `GET/POST /residents/{resident_id:int}/events` (được mô tả chi tiết tại thiết kế cụm Biến động Cư trú). | `US-07`, `US-11` |
| Hợp đồng OpenAPI | — | Rà soát cập nhật tài liệu thiết kế Backend cuối Sprint, đồng bộ với đặc tả `RESIDENTS_SEARCH.md` (`v1.3`), `docs/openapi.yaml`, lược đồ CSDL và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Tham chiếu tài liệu | Thiết kế Backend `v1.3` gán quyền nhân khẩu/import cho `ADMIN` và mở `GET` cho `ACCOUNTANT`, thiếu `POST /import/excel/preview` (`ImportPreviewResult`), thiếu `permanent_address`/`no_cccd_reason`/`HOUSEHOLD_INACTIVE`/`created_accounts`, mở `GET /search` cho `ADMIN`/`TREASURER` nhưng thiếu `FEE_TYPE`, tìm không dấu tiếng Việt và lọc PII cho `ACCOUNTANT`, còn tham chiếu `docs/API_CONTRACT.md` và hàm helper nội bộ. | Đồng bộ chuẩn 4 SSOT (`CR-DB-01`, `CR-BE-01`): chuyển `ResidentsRouter` & `ImportDataRouter` về `require_roles("BQT")`, bổ sung `preview_residents_excel`, `ImportResult.created_accounts`, `permanent_address`, `no_cccd_reason`, `HOUSEHOLD_INACTIVE`, `DUPLICATE_CCCD` kèm `apartment_code`; cập nhật `SearchRouter` về `require_roles("BQT", "ACCOUNTANT")`, hỗ trợ bỏ dấu tiếng Việt, `FEE_TYPE` và chặn `RESIDENT`/CCCD cho `ACCOUNTANT` (`NFR-011`); gỡ `API_CONTRACT.md` và helper nội bộ khỏi `classDiagram`. | `CR-DB-01`, `CR-BE-01`, `NFR-011` |
