# Thiết kế Backend cụm Nhật ký Thao tác

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUDIT_LOG.md](../../../specs/sprint_2/AUDIT_LOG.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Nhật ký Thao tác nằm tại router `audit_logs.py`, schema `audit_log.py` và dùng lại ORM model `AuditLog` + `User` trong `models/user.py`:

```text
backend/app/
├── main.py                      # Gắn audit_logs_router tại /api/v1/audit-logs (chỉ tiền tố /api/v1)
├── core/
│   └── rbac_middleware.py       # require_roles("ADMIN"), AppAPIException, sanitize_ip_address
├── models/
│   └── user.py                  # User, AuditLog (WORM immutable qua trigger PostgreSQL, INET)
├── schemas/
│   ├── common.py                # PageMeta (page, page_size, total, total_pages)
│   └── audit_log.py             # AuditLog (AuditLogResponse: bổ sung username, user_full_name), AuditLogPage
└── routers/
    └── audit_logs.py            # GET /api/v1/audit-logs (list_audit_logs)
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class AuditLogsRouter {
        +list_audit_logs(page, page_size, user_id, action, entity_type, from_date, to_date, current_user, db) AuditLogPage
    }
    class AuditLogSchema {
        +int id
        +int user_id
        +str username
        +str user_full_name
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
    class AuditLogPage {
        +int page
        +int page_size
        +int total
        +int total_pages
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
    AuditLogsRouter --> AuditLog : "SELECT + outerjoin User"
    AuditLogsRouter --> AuditLogPage : "returns"
    AuditLogPage *-- AuditLogSchema : "items"
```

#### AuditLogsRouter

##### Thuộc tính
- `router`: `APIRouter(tags=["System"])` gắn tại prefix `/api/v1/audit-logs` (`require_roles("ADMIN")`).

##### Phương thức
- `list_audit_logs(page, page_size, user_id, action, entity_type, from_date, to_date, current_user, db)`: xác thực `ADMIN`, kiểm tra `from_date <= to_date` (`400 VALIDATION_ERROR` với chi tiết trường `from`), áp dụng bộ lọc và gắn `tzinfo=timezone.utc` cho `AuditLog.created_at`, đếm `total` bằng `func.count(AuditLog.id)`, nối `outerjoin(User)` (tránh bỏ sót sự kiện hệ thống có `user_id IS NULL`) để nạp `username` & `user_full_name`, sắp xếp `created_at DESC, id DESC` và trả `AuditLogPage`.

#### AuditLogSchema (`AuditLog` / `AuditLogResponse`)

##### Thuộc tính
- `id`, `user_id`, `username` (nullable), `user_full_name` (nullable), `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `reason`, `ip_address`, `user_agent`, `created_at`.

##### Phương thức
- Chuyển đổi kiểu `IPv4Address`/`IPv6Address` trả về từ PostgreSQL `psycopg` sang chuỗi `str` an toàn (hoặc `None`) và ánh xạ `username`/`user_full_name` từ quan hệ `User`.

#### AuditLogPage

##### Thuộc tính
- Kế thừa `PageMeta` (`page`, `page_size`, `total`, `total_pages`) và danh sách `items: List[AuditLogSchema]`.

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
        R->>DB: SELECT * FROM audit_logs LEFT JOIN users WHERE ... ORDER BY created_at DESC, id DESC
        DB-->>R: total, records (co username, user_full_name)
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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-32.1` | `GET /api/v1/audit-logs`, `AuditLogsRouter.list_audit_logs`, `AuditLogSchema`, `AuditLogPage` | Trả `created_at`, `user_id`, `username`, `user_full_name` (qua `outerjoin(User)`), `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `reason`, `ip_address`, `user_agent`; lọc theo `from`/`to` (UTC), `user_id`, `action`, `entity_type` |
| `AC-32.2` | `AuditLogsRouter` (`require_roles("ADMIN")`), bảng `audit_logs` (`trg_audit_logs_immutable`, `trg_audit_logs_no_truncate`) | Chỉ cung cấp endpoint `GET` (không có `POST`/`PUT`/`PATCH`/`DELETE`), trigger PostgreSQL chặn `UPDATE`/`DELETE`/`TRUNCATE` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `AuditLogsRouter` | Chưa có thiết kế router | Thiết lập `routers/audit_logs.py` cho `GET /api/v1/audit-logs` phân quyền `ADMIN` | `US-32` |
| Schema `AuditLog` | Chưa có schema phản hồi | Thiết lập `AuditLogResponse` và `AuditLogPage` trong `schemas/audit_log.py` | `US-32` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `AuditLog.ip_address` | Khai báo `String(50)` chưa khớp kiểu `INET` | Đổi sang `INET().with_variant(String(50), "sqlite")` trong `models/user.py` | Đồng bộ theo phiên bản |
| `coerce_ip_to_str` | Chưa chuyển đổi đối tượng `INET` sang chuỗi JSON | Thêm `@field_validator("ip_address", mode="before")` trong `schemas/audit_log.py` | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Bộ lọc `from` / `to` | `datetime.combine` dạng naive thiếu múi giờ | Gắn `tzinfo=timezone.utc` cho `start_dt` và `end_dt` trong `audit_logs.py` | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu cuối Sprint | Chưa rà soát đồng bộ sơ đồ lớp và trình tự | Đối chiếu với `AUDIT_LOG.md` (`v1.3`), `docs/openapi.yaml`, bảng `audit_logs` và kiểm thử | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `AuditLog.username` / `user_full_name` | Thiếu trên `AuditLogResponse` và truy vấn | Bổ sung hai trường qua `outerjoin(User)` (giữ sự kiện `user_id IS NULL`) | `CR-BE-01` |
| `PageMeta.total_pages` | Thiếu trên `AuditLogPage` | Bổ sung `total_pages` trong `AuditLogPage` | `CR-BE-01` |
| Tiền tố router | Chưa chuẩn hóa đường dẫn gắn router | Chỉ dùng tiền tố `/api/v1` | `CR-BE-01` |
| `docs/API_CONTRACT.md` | Còn tham chiếu trong tài liệu | Đã gỡ tham chiếu | `CR-BE-01` |
