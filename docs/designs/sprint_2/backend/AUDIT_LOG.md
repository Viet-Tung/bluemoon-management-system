# Thiết kế Backend cụm Nhật ký Thao tác

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUDIT_LOG.md](../../../specs/sprint_2/AUDIT_LOG.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhật ký Thao tác nằm tại router `audit_logs.py`, schema `audit_log.py` và dùng lại ORM model `AuditLog` trong `models/user.py`:

```text
backend/app/
├── main.py                      # Gắn audit_logs_router tại /api/v1/audit-logs
├── core/
│   └── rbac_middleware.py       # require_roles("ADMIN"), AppAPIException, sanitize_ip_address
├── models/
│   └── user.py                  # AuditLog (WORM immutable qua trigger PostgreSQL, INET)
├── schemas/
│   ├── common.py                # PageMeta (page, page_size, total)
│   └── audit_log.py             # AuditLogResponse (coerce_ip_to_str), AuditLogPage
└── routers/
    └── audit_logs.py            # GET /api/v1/audit-logs (list_audit_logs)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class AuditLogsRouter {
        +list_audit_logs(page, page_size, user_id, action, entity_type, from_date, to_date, current_user, db) AuditLogPage
    }
    class AuditLogResponse {
        +int id
        +int user_id
        +str action
        +str entity_type
        +str entity_id
        +Dict old_value
        +Dict new_value
        +str reason
        +str ip_address
        +str user_agent
        +datetime created_at
        +coerce_ip_to_str(v) str
    }
    class AuditLogPage {
        +int page
        +int page_size
        +int total
        +List items
    }
    class AuditLog {
        +int id
        +int user_id
        +str action
        +str entity_type
        +str entity_id
        +Dict old_value
        +Dict new_value
        +str reason
        +str ip_address
        +str user_agent
        +datetime created_at
    }
    AuditLogsRouter --> AuditLog : "SELECT filter & order"
    AuditLogsRouter --> AuditLogPage : "returns"
    AuditLogPage *-- AuditLogResponse : "items"
```

#### AuditLogsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["System"])` gắn tại prefix `/api/v1/audit-logs`.

##### Phương thức
- `list_audit_logs(page, page_size, user_id, action, entity_type, from_date, to_date, current_user, db)`: xác thực `require_roles("ADMIN")`, kiểm tra `from_date <= to_date`, áp dụng điều kiện lọc và `datetime.combine(..., timezone.utc)` lên `AuditLog.created_at`, đếm `total` bằng `func.count(AuditLog.id)`, truy vấn sắp xếp `AuditLog.created_at.desc(), AuditLog.id.desc()` và trả `AuditLogPage`.

#### AuditLogResponse

##### Thuộc tính
- `id`, `user_id`, `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `reason`, `ip_address`, `user_agent`, `created_at` với `ConfigDict(from_attributes=True, extra="ignore")`.

##### Phương thức
- `coerce_ip_to_str(cls, v)`: `@field_validator("ip_address", mode="before")` chuyển đổi đối tượng `IPv4Address`/`IPv6Address` trả về từ PostgreSQL `psycopg` sang chuỗi `str` (hoặc `None`).

#### AuditLogPage

##### Thuộc tính
- Kế thừa `PageMeta` (`page`, `page_size`, `total`) và danh sách `items: List[AuditLogResponse]`.

##### Phương thức
- Ánh xạ trực tiếp kết quả phân trang sang JSON theo hợp đồng OpenAPI `AuditLogPage`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin Client
    participant R as AuditLogsRouter
    participant M as RBACMiddleware
    participant DB as PostgreSQL

    C->>R: GET /api/v1/audit-logs?action=CHANGE_ROLE&from=2026-11-01&to=2026-11-30
    R->>M: require_roles("ADMIN")
    M-->>R: User (ADMIN)
    alt from_date > to_date
        R-->>C: 400 VALIDATION_ERROR
    else Hop le
        R->>R: Gan tzinfo=timezone.utc cho from_date va to_date
        R->>DB: SELECT COUNT(*) FROM audit_logs WHERE ...
        R->>DB: SELECT * FROM audit_logs WHERE ... ORDER BY created_at DESC, id DESC
        DB-->>R: total, records
        R-->>C: 200 OK (AuditLogPage)
    end
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    users ||--o{ audit_logs : "thuc hien"
    users {
        bigint id PK
        varchar username UK
        smallint role_id FK
        boolean is_active
    }
    audit_logs {
        bigint id PK
        bigint user_id FK
        varchar action
        varchar entity_type
        varchar entity_id
        jsonb old_value
        jsonb new_value
        text reason
        inet ip_address
        text user_agent
        timestamptz created_at
    }
```

#### Danh sách bảng
- **`audit_logs`**: Khóa chính `id`, khóa ngoại `user_id -> users.id`, lưu snapshot JSONB `old_value`/`new_value`, địa chỉ `ip_address INET`, khóa sửa/xóa/truncate bằng trigger `trg_audit_logs_immutable` và `trg_audit_logs_no_truncate`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có thiết kế router và schema cho endpoint truy xuất nhật ký thao tác `US-32`.

#### Nội dung mới
Thiết kế `AuditLogsRouter`, `AuditLogResponse` và `AuditLogPage` tại commit `3feb71b` (`04/11/2026`), khi đó còn dùng `datetime.combine` chưa có `tzinfo=timezone.utc` và chưa có validator `coerce_ip_to_str`.

### v1.1

#### Nội dung cũ
`AuditLog.ip_address` khai báo `String(50)` và `AuditLogResponse` chưa chuyển đối tượng `INET` sang chuỗi.

#### Nội dung mới
Cập nhật `INET().with_variant(String(50), "sqlite")` trong `models/user.py` và bổ sung `coerce_ip_to_str` trong `schemas/audit_log.py` tại commit `5fd8b3c` (`21/11/2026`).

### v1.2

#### Nội dung cũ
Bộ lọc ngày `from`/`to` dùng `datetime` naive gây lệch chuẩn UTC khi truy vấn `timestamptz`.

#### Nội dung mới
Bổ sung `tzinfo=timezone.utc` cho `start_dt` và `end_dt` trong `audit_logs.py` tại commit `5a9ce51` (`24/11/2026`).

### v1.3

#### Nội dung cũ
Cần chốt đồng bộ mô tả sơ đồ lớp và danh sách gợi ý trường lọc khớp với bản Frontend Sprint 2.

#### Nội dung mới
Rà soát và đồng bộ tài liệu thiết kế Backend với mã nguồn hiện hành tại `HEAD` và đặc tả `AUDIT_LOG.md v1.3`.
