# Thiết kế Backend cụm Tài khoản Phân quyền

## Phiên bản hiện tại
v1.3

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [USER_RBAC.md](../../../specs/sprint_1/USER_RBAC.md) (`v1.5`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml) và [API_CONTRACT.md](../../../API_CONTRACT.md)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Tài khoản Phân quyền gồm 3 router nghiệp vụ gắn trên `FastAPI` kết nối trực tiếp vào `core/security.py`, `core/rbac_middleware.py` và `models/user.py`:

```text
backend/app/
├── models/
│   └── user.py                 # Role, User, AuditLog
├── schemas/
│   ├── auth.py                 # TokenPayload, RoleResponse, UserResponse, LoginRequest, LoginResponse, ChangePasswordRequest
│   └── user.py                 # UserCreate, UserUpdate, UserWithTempPassword, TempPassword, UserPage, UserRoleUpdate
└── routers/
    ├── auth.py                 # /api/v1/auth/{login, logout, me, change-password}
    ├── roles.py                # /api/v1/roles
    └── users.py                # /api/v1/users, /{userId:int}, /{userId:int}/role, /lock, /unlock, /reset-password
```

### Sơ đồ lớp thiết kế

```mermaid
classDiagram
    class Role {
        +int id
        +str code
        +str name
        +str description
        +List~User~ users
    }
    class User {
        +int id
        +str username
        +str password_hash
        +str full_name
        +str email
        +str phone
        +int role_id
        +int household_id
        +bool is_active
        +bool must_change_password
        +int failed_login_count
        +datetime locked_until
        +datetime last_login_at
        +datetime password_changed_at
        +Role role
    }
    class AuthRouter {
        +login(req, db) LoginResponse
        +logout(request, current_user) Response
        +get_me(current_user) UserResponse
        +change_password(req, current_user, db) Response
    }
    class RolesRouter {
        +list_roles(db, current_user) List~RoleResponse~
    }
    class UsersRouter {
        +generate_secure_temporary_password(length) str
        +list_users(page, page_size, q, role, is_active, db, current_user) UserPage
        +create_user(req, current_user, db) UserWithTempPassword
        +get_user(userId, db, current_user) UserResponse
        +update_user(userId, req, request, db, current_user) UserResponse
        +set_user_role(userId, req, request, db, current_user) UserResponse
        +lock_user(userId, request, db, current_user) UserResponse
        +unlock_user(userId, request, db, current_user) UserResponse
        +reset_user_password(userId, request, db, current_user) TempPassword
    }
    User "*" --> "1" Role : role_id
    AuthRouter --> User
    RolesRouter --> Role
    UsersRouter --> User
    UsersRouter --> Role
```

#### Role

##### Thuộc tính
- `id` (`SmallInteger`, khóa chính tự tăng), `code` (`String(50)`, unique, index), `name` (`String(100)`), `description` (`Text`, nullable).

##### Phương thức
- Quan hệ `users` tới `User` với `back_populates="role"`.

#### User

##### Thuộc tính
- `id`, `username` (`String(100)`, unique không phân biệt hoa thường trên PostgreSQL qua `ux_users_username`), `password_hash`, `full_name`, `email`, `phone`.
- `role_id` (FK `roles.id`), `household_id` (unique non-null qua `ux_users_household`), `is_active`, `must_change_password`, `failed_login_count`, `locked_until`, `last_login_at`, `password_changed_at`, `created_at`, `updated_at`.

##### Phương thức
- Nạp quan hệ `role` (`lazy="joined"`) phục vụ đánh giá phân quyền trên từng request trong `get_current_user` và tuần tự hóa `UserResponse`.

#### AuthRouter

##### Thuộc tính
- Router gắn tiền tố `/api/v1/auth` tại `main.py` (không dùng alias ngoài `/api/v1/auth`).

##### Phương thức
- `login`: `POST /api/v1/auth/login` xác minh tên đăng nhập/mật khẩu, tăng `failed_login_count`, khóa `ACCOUNT_LOCKOUT_MINUTES = 15` phút nếu đạt `5` lần, thống nhất thông báo lỗi `401 INVALID_CREDENTIALS` chống dò quét username, phát hành JWT `HS256`.
- `logout`: `POST /api/v1/auth/logout` (`logout(request, current_user)`) tách Bearer token từ `request.headers`, thu hồi qua `revoke_token` và trả `204`.
- `get_me`: `GET /api/v1/auth/me` trả hồ sơ `UserResponse` hiện tại.
- `change_password`: `POST /api/v1/auth/change-password` (`change_password(req, current_user, db)`) kiểm tra `old_password`, `validate_password_strength(new_password)`, cập nhật `password_hash`, `must_change_password = False` và `password_changed_at`.

#### RolesRouter

##### Thuộc tính
- Router gắn tiền tố `/api/v1/roles` (`ADMIN`).

##### Phương thức
- `list_roles`: `GET /api/v1/roles` trả danh sách `RoleResponse` sắp xếp theo `id`.

#### UsersRouter

##### Thuộc tính
- Router gắn tiền tố `/api/v1/users` (`ADMIN`).

##### Phương thức
- `generate_secure_temporary_password(length)`: sinh mật khẩu tạm ngẫu nhiên đáp ứng độ mạnh mật khẩu (`12` ký tự mặc định; ghi chú: hàm này hiện cũng đang tồn tại song song trong `core/security.py`).
- `list_users`: truy vấn phân trang (`page`, `page_size`) có bộ lọc `q`, `role`, `is_active` phía server.
- `create_user`: (`create_user(req, current_user, db)`) kiểm tra trùng `username` (kể cả qua bắt `IntegrityError`), chặn gắn `role.code == "RESIDENT"`, đặt `must_change_password = True` và trả `UserWithTempPassword` (chứa `temporary_password` kèm alias tương thích `temp_password`; thao tác tạo mới không ghi `AuditLog`).
- `get_user`, `update_user`: thao tác theo `{userId:int}` (trả `404 USER_NOT_FOUND`); `update_user` nhận thêm `is_active` trong `UserUpdate` (mở rộng so với `docs/openapi.yaml`), chặn tự khóa `409 CANNOT_LOCK_SELF` khi `is_active = False` và ghi `AuditLog (LOCK_USER / UNLOCK_USER)`.
- `set_user_role`: chặn `409 CANNOT_CHANGE_OWN_ROLE`, trả `404 NOT_FOUND` nếu thiếu user đích, chặn trộn vai trò nhân sự với `RESIDENT`, ghi `AuditLog (CHANGE_ROLE)`.
- `lock_user`, `unlock_user`, `reset_user_password`: khóa/mở khóa và cấp lại mật khẩu tạm `TempPassword` (gồm `temporary_password` và alias `temp_password`), bắt buộc `must_change_password = True`, ghi `AuditLog` (`LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Admin Client
    participant U as UsersRouter
    participant A as AuthRouter
    participant M as RBACMiddleware
    participant DB as PostgreSQL

    C->>U: PUT /api/v1/users/{userId}/role (role_id)
    U->>M: require_roles("ADMIN")
    U->>U: Kiem tra userId != current_user.id (else 409 CANNOT_CHANGE_OWN_ROLE)
    U->>DB: Truy van User va Role dich, chan tron nhom RESIDENT
    U->>DB: UPDATE users SET role_id = new_role_id
    U->>DB: INSERT audit_logs (action=CHANGE_ROLE)
    U->>DB: COMMIT
    U-->>C: 200 OK UserResponse

    Note over C,DB: Request tiep theo cua user bi doi quyen
    C->>A: GET /api/v1/... (Bearer JWT cu)
    A->>M: get_current_user() -> doc lai user.role.code tu DB
    M-->>C: Ap dung quyen moi tuc thi (403 FORBIDDEN neu khong du quyen)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    roles ||--o{ users : "phan quyen"
    households ||--o| users : "cap tai khoan"
    users ||--o{ audit_logs : "ghi vet"
    roles {
        smallint id PK
        varchar code UK
        varchar name
        text description
    }
    users {
        bigint id PK
        varchar username UK
        varchar password_hash
        varchar full_name
        varchar email
        varchar phone
        smallint role_id FK
        bigint household_id
        boolean is_active
        boolean must_change_password
        smallint failed_login_count
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz password_changed_at
    }
    audit_logs {
        bigint id PK
        bigint user_id FK
        varchar action
        varchar entity_type
        varchar entity_id
        jsonb old_value
        jsonb new_value
        inet ip_address
    }
```

#### Danh sách bảng
- **`roles`**: lưu danh mục vai trò cố định (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).
- **`users`**: ràng buộc `ux_users_username` trên `lower(username)`, `ux_users_household` trên `household_id IS NOT NULL`, `role_id` tham chiếu `roles.id`.
- **`audit_logs`**: ghi nhận `ACCESS_DENIED`, `LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`, `CHANGE_ROLE` (cùng khóa ngoại `user_id`).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế chi tiết cho `routers/auth.py`, `routers/roles.py`, `routers/users.py` và các Pydantic schema đi kèm (`US-28`, `US-29`, `US-30`, `US-31`).

#### Nội dung mới
- Thiết kế kiến trúc 3 router `AuthRouter` (`routers/auth.py`), `RolesRouter` (`routers/roles.py`), `UsersRouter` (`routers/users.py`), mô hình ORM `Role`, `User` (`models/user.py`) cùng các Pydantic schema (`schemas/auth.py`, `schemas/user.py`) đáp ứng `US-28`, `US-29`, `US-30`, `US-31`.
- Thiết lập cơ chế xác thực JWT (`HS256`), khóa tạm sau 5 lần đăng nhập sai, đổi mật khẩu với `validate_password_strength`, sinh mật khẩu tạm thời (`generate_secure_temporary_password`), quản trị nhân sự (`ADMIN`) và điều chỉnh vai trò có ghi nhận `AuditLog`.

### v1.1

#### Nội dung cũ
- `require_roles` chưa chặn tài khoản đang có `must_change_password = True`.
- Các route `/api/v1/users/{userId}` chưa có path converter `:int`.

#### Nội dung mới
- Xử lý `BUG_BE_US_31_PASSWORD_GUARD_01`: cập nhật `require_roles` trong `core/rbac_middleware.py` để kiểm tra `must_change_password = True` và trả HTTP `403 PASSWORD_CHANGE_REQUIRED`.
- Xử lý `BUG_BE_US_30_INT_PATH_02`: bổ sung path converter `{userId:int}` cho các route quản lý người dùng trong `routers/users.py`.

### v1.2

#### Nội dung cũ
- Hàm `auth.login` trả chi tiết số lần thử còn lại (`"Bạn còn X lần thử"`) làm lộ sự tồn tại của `username`.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_ENUMERATION_02`: thống nhất một thông điệp lỗi `401 INVALID_CREDENTIALS` trong `routers/auth.py` để chống dò quét danh sách tài khoản.

### v1.3

#### Nội dung cũ
- `POST /api/v1/auth/logout` chưa thu hồi token JWT trên server.
- `PATCH /api/v1/users/{userId:int}` chưa kiểm tra `CANNOT_LOCK_SELF` khi truyền `is_active = False` và `create_user` chưa bắt `IntegrityError` khi trùng username đồng thời.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_TOKEN_REVOKE_01`: tích hợp gọi `revoke_token` trong `AuthRouter.logout` (`routers/auth.py`) để vô hiệu hóa JWT sau khi đăng xuất.
- Xử lý `BUG_BE_US_30_SELF_LOCK_PATCH_03`: bổ sung kiểm tra `409 CANNOT_LOCK_SELF` và ghi `AuditLog` vào `update_user` khi thay đổi `is_active`, đồng thời bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_USERNAME` trong `create_user`.
- Rà soát thiết kế chuẩn xác trước nghiệm thu Sprint 1: đồng bộ chữ ký phương thức các router và cấu trúc schema `UserWithTempPassword`/`TempPassword` (gồm `temporary_password` và alias `temp_password`) khớp với đặc tả `USER_RBAC.md` (`v1.5`), `docs/openapi.yaml`, lược đồ CSDL và kết quả kiểm thử liên thông.
