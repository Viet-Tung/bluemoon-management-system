# Thiết kế Backend cụm Tài khoản Phân quyền

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [USER_RBAC.md](../../../specs/sprint_1/USER_RBAC.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)
- Lược đồ cơ sở dữ liệu chuẩn: [01_schema.sql](../../../../database/01_schema.sql)

### Kiến trúc gói
Cụm Tài khoản Phân quyền gồm 3 router gắn trên `/api/v1` kết nối qua lớp `core/security.py`, `core/rbac_middleware.py` và `models/user.py`:

```text
backend/app/
├── models/
│   └── user.py                 # Role (5 vai trò), User, AuditLog
├── schemas/
│   ├── auth.py                 # TokenPayload, Role, User, LoginRequest, LoginResponse, ChangePasswordRequest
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
        +get_me(current_user) User
        +change_password(req, current_user, db) Response
    }
    class RolesRouter {
        +list_roles(db, current_user) List~Role~
    }
    class UsersRouter {
        +list_users(page, page_size, q, role, is_active, db, current_user) UserPage
        +create_user(req, request, db, current_user) UserWithTempPassword
        +get_user(userId, db, current_user) User
        +update_user(userId, req, request, db, current_user) User
        +set_user_role(userId, req, request, db, current_user) User
        +lock_user(userId, request, db, current_user) User
        +unlock_user(userId, request, db, current_user) User
        +reset_user_password(userId, request, db, current_user) TempPassword
    }
    User "*" --> "1" Role : role_id
    AuthRouter --> User
    RolesRouter --> Role
    UsersRouter --> User
    UsersRouter --> Role
```

#### Role & User
##### Thuộc tính
- `Role`: `id` (`SmallInteger`), `code` (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `name`, `description`.
- `User`: `id`, `username` (unique case-insensitive `ux_users_username`), `password_hash`, `full_name`, `email`, `phone`, `role_id` (FK `roles.id`), `household_id` (unique non-null `ux_users_household`), `is_active`, `must_change_password`, `failed_login_count`, `locked_until`, `last_login_at`, `password_changed_at`.
##### Phương thức
- Nạp kèm `Role` (`lazy="joined"`) phục vụ kiểm tra RBAC tức thì theo từng request trong `get_current_user` và tuần tự hóa trả về `User`.

#### AuthRouter
##### Thuộc tính
- Prefix `/api/v1/auth` (`public` với `/login`; `Depends(get_current_user)` cho `/logout`, `/me`, `/change-password`).
##### Phương thức
- `login`: xác minh mật khẩu `bcrypt`, tăng `failed_login_count` hoặc khóa 15 phút khi đạt 5 lần (`423 ACCOUNT_LOCKED`), trả thống nhất `401 INVALID_CREDENTIALS` nếu sai (không tiết lộ tên đăng nhập hay mật khẩu sai), từ chối `403 ADMIN_LOCKED` nếu `is_active = False`, phát hành JWT `HS256` kèm `iat`/`exp` (không thêm cột ngoài schema `01_schema.sql`; hỗ trợ thu hồi theo token hoặc `revoked_before[user_id]`).
- `logout`: thu hồi token hiện tại vào revocation store (`core/security.py`), trả `204`.
- `get_me`: trả `User` hiện tại.
- `change_password`: kiểm tra `old_password` (`400 WRONG_OLD_PASSWORD`), từ chối trùng mật khẩu cũ (`400 SAME_AS_OLD_PASSWORD`), kiểm tra `validate_password_strength` tối thiểu `8` ký tự gồm chữ và số (`^(?=.*[A-Za-z])(?=.*\d).{8,}$`), cập nhật hash, đặt `must_change_password = False` và `password_changed_at = now()`.

#### RolesRouter & UsersRouter
##### Thuộc tính
- Prefix `/api/v1/roles` và `/api/v1/users`, giới hạn `require_roles("ADMIN")`.
- Hằng số nghiệp vụ `STAFF_ROLE_CODES = {"ADMIN", "BQT", "ACCOUNTANT", "TREASURER"}`.
##### Phương thức
- `list_roles`: trả đủ 5 vai trò chuẩn từ bảng `roles` sắp xếp theo `id`.
- `list_users`: phân trang `UserPage` có lọc `q`, `role`, `is_active`.
- `create_user`: kiểm tra `role_id` tồn tại trên bảng `roles` (`400 VALIDATION_ERROR`) và thuộc `STAFF_ROLE_CODES` (nếu `RESIDENT` $\rightarrow$ `409 ROLE_TYPE_MISMATCH`), kiểm tra trùng `username` (`409 DUPLICATE_USERNAME`) và `email` (`409 DUPLICATE_EMAIL`), sinh mật khẩu tạm bằng `core/security.generate_secure_temporary_password`, đặt `must_change_password = True`, ghi `AuditLog (CREATE_USER)` (tuyệt đối không lưu `temporary_password` hay `password_hash` vào `audit_logs` theo `AC-44.1`) và trả `UserWithTempPassword` (`User` + `temporary_password`).
- `get_user`, `update_user`: trả `404 NOT_FOUND` nếu không tồn tại; `update_user` kiểm tra `CANNOT_LOCK_SELF` và thu hồi ngay các phiên đang hoạt động nếu `is_active = False` (`AC-30.2`), kiểm tra `DUPLICATE_EMAIL`, ghi `AuditLog` (`UPDATE_USER` / `LOCK_USER` / `UNLOCK_USER`).
- `set_user_role`: chặn `409 CANNOT_CHANGE_OWN_ROLE`, chặn trộn nhóm `STAFF_ROLE_CODES` với `RESIDENT` (`409 ROLE_TYPE_MISMATCH`), cập nhật `role_id` và ghi `AuditLog (CHANGE_ROLE)`; không thu hồi JWT hợp lệ để tránh ngắt phiên, hiệu lực phân quyền mới áp dụng ngay ở thao tác kế tiếp qua việc `get_current_user` đọc lại `User` + `Role` trực tiếp từ CSDL (`AC-30.4`).
- `lock_user`, `unlock_user`, `reset_user_password`: trả `404 NOT_FOUND` khi thiếu user; `lock_user` chặn `409 CANNOT_LOCK_SELF`, đặt `is_active = False` và thu hồi ngay các phiên đang hoạt động của user đó (`AC-30.2`); `unlock_user` và `reset_user_password` đặt lại `failed_login_count = 0`, `locked_until = None`; `reset_user_password` cấp `TempPassword` (`temporary_password`) kèm `must_change_password = True`; toàn bộ ghi `AuditLog` (`LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`).

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as ADMIN Client
    participant U as UsersRouter
    participant M as RBACMiddleware
    participant DB as PostgreSQL

    C->>U: PUT /api/v1/users/{userId}/role (role_id)
    U->>M: require_roles("ADMIN")
    U->>U: Kiem tra userId != current_user.id (409 CANNOT_CHANGE_OWN_ROLE)
    U->>DB: Truy van User + Role dich
    U->>U: Kiem tra khong tron STAFF_ROLE_CODES voi RESIDENT (409 ROLE_TYPE_MISMATCH)
    U->>DB: UPDATE users SET role_id = new_role_id + INSERT audit_logs (CHANGE_ROLE)
    U->>DB: COMMIT
    U-->>C: 200 OK User

    Note over C,DB: Request ke tiep tu user vua bi doi vai tro hoac bi lock
    C->>M: Request kem Bearer JWT cu
    M->>DB: Kiem tra revocation + doc lai User (is_active, role.code)
    M-->>C: Doi role -> 200/403 FORBIDDEN ngay lap tuc; Bi lock -> 401 UNAUTHENTICATED (login lai -> 403 ADMIN_LOCKED)
```

### Thiết kế cơ sở dữ liệu

#### Sơ đồ thực thể

```mermaid
erDiagram
    roles ||--o{ users : "phan quyen"
    households ||--o| users : "tai khoan cu dan"
    users ||--o{ audit_logs : "ghi vet"
    roles {
        smallint id PK
        text code UK
        text name
        text description
    }
    users {
        bigint id PK
        text username UK
        text password_hash
        text full_name
        text email
        text phone
        smallint role_id FK
        bigint household_id FK
        boolean is_active
        boolean must_change_password
        smallint failed_login_count
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz password_changed_at
    }
```

#### Danh sách bảng
- **`roles`**: lưu 5 vai trò cố định (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).
- **`users`**: khóa duy nhất `ux_users_username` trên `lower(username)`, `ux_users_household` trên `household_id WHERE household_id IS NOT NULL`, `role_id` tham chiếu `roles.id`.
- **`audit_logs`**: lưu vết `CREATE_USER`, `UPDATE_USER`, `LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`, `CHANGE_ROLE`, `ACCESS_DENIED`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-28` / `AC-28.1` | `AuthRouter.login`, `LoginRequest`, `LoginResponse` | Xác thực `POST /api/v1/auth/login`, phát hành JWT `HS256` kèm `user` và vai trò |
| `US-28` / `AC-28.2` | `AuthRouter.login` | Trả thống nhất `401 INVALID_CREDENTIALS` khi sai tên đăng nhập hoặc mật khẩu |
| `US-28` / `AC-28.3` | `AuthRouter.login`, `User` (`failed_login_count`, `locked_until`) | Tăng bộ đếm và khóa tạm 15 phút (`423 ACCOUNT_LOCKED`) sau `5` lần sai liên tiếp |
| `US-28` / `AC-28.4` | `AuthRouter.login`, `User` (`is_active`) | Từ chối `403 ADMIN_LOCKED` nếu tài khoản bị `ADMIN` khóa |
| `US-28` / `AC-28.5` | `AuthRouter.logout`, `AuthRouter.get_me`, `core/security.py` | Thu hồi token hiện tại vào revocation store (`204 No Content`); `get_me` trả hồ sơ `User` |
| `US-29` / `AC-29.1` | `AuthRouter.change_password`, `ChangePasswordRequest` | Gọi `validate_password_strength` (`>= 8` ký tự gồm chữ và số), lỗi trả `400 VALIDATION_ERROR` |
| `US-29` / `AC-29.2` | `AuthRouter.change_password`, `User` (`must_change_password`, `password_changed_at`) | Kiểm tra `old_password` (`400 WRONG_OLD_PASSWORD`), gỡ `must_change_password = False` và trả `204` |
| `US-29` / `AC-29.3` | `AuthRouter.change_password` | Từ chối mật khẩu mới trùng mật khẩu cũ (`400 SAME_AS_OLD_PASSWORD`) |
| `US-30` / `AC-30.1` | `UsersRouter.create_user`, `UserCreate`, `UserWithTempPassword`, `AuditLog` | Tạo nhân sự trong `STAFF_ROLE_CODES`, kiểm trùng `username`/`email`, sinh mật khẩu tạm, ghi `AuditLog (CREATE_USER)` không lộ mật khẩu |
| `US-30` / `AC-30.2` | `UsersRouter.lock_user`, `UsersRouter.update_user`, `AuditLog` | Chặn `409 CANNOT_LOCK_SELF`, đặt `is_active = False`, thu hồi phiên tức thì và ghi `AuditLog (LOCK_USER)` |
| `US-30` / `AC-30.3` | `UsersRouter.unlock_user`, `UsersRouter.reset_user_password`, `TempPassword`, `AuditLog` | Đặt lại `failed_login_count = 0`, `locked_until = None`; `reset_user_password` cấp `temporary_password` và ghi `AuditLog` |
| `US-30` / `AC-30.4` | `UsersRouter.set_user_role`, `UserRoleUpdate`, `get_current_user`, `AuditLog` | Chặn `409 CANNOT_CHANGE_OWN_ROLE`, ghi `AuditLog (CHANGE_ROLE)`; quyền mới có hiệu lực ngay request kế tiếp mà không ngắt phiên |
| `US-30` / `AC-30.5` | `UsersRouter.create_user`, `UsersRouter.set_user_role`, `STAFF_ROLE_CODES` | Chặn trộn nhóm `STAFF_ROLE_CODES` với `RESIDENT` (`409 ROLE_TYPE_MISMATCH`) |
| `US-31` / `AC-31.1` | `RolesRouter.list_roles`, `Role`, `require_roles` | `GET /api/v1/roles` trả đủ 5 vai trò chuẩn; `require_roles` chặn `403 FORBIDDEN` kèm `AuditLog (ACCESS_DENIED)` |
| `US-31` / `AC-31.2` | `Role` (`ACCOUNTANT`), `require_roles` | Áp dụng mã vai trò `ACCOUNTANT` tách khỏi `BQT` cho kiểm soát quyền truy cập ở tầng middleware |
| `US-31` / `AC-31.3` | `Role` (`ACCOUNTANT`, `ADMIN`, `BQT`, `TREASURER`), `require_roles` | Hỗ trợ phân tách 5 vai trò độc lập để router tài chính giới hạn thao tác hủy cho `ACCOUNTANT` |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC mặc định | Thiết kế cụm Auth/Users/Roles theo 4 vai trò (`ADMIN` kiêm `BQT`) | Khởi tạo theo mô hình 4 vai trò | `CR-DB-01` |
| Cổng đổi mật khẩu | Chưa chặn API ngoài `/auth` khi `must_change_password` | Cập nhật guard `must_change_password` | `US-29` |
| Path param `{userId:int}` | Chưa ép kiểu nguyên cho path param | Cập nhật `{userId:int}` trên `users.py` | `CR-BE-01` |
| Chống dò tài khoản & logout | Chưa đồng bộ chống dò quét và thu hồi token | Chống dò username tại `/login` và blacklist token tại `/logout` | `US-28` |
| `UserUpdate.is_active` | Lệch giữa code và `openapi.yaml` | Kiểm tra tự khóa khi gọi `PATCH /users/{userId}` | `US-30` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC 5 vai trò | Gộp `ADMIN` và `BQT` (4 vai trò) | Mở rộng 5 vai trò với `STAFF_ROLE_CODES = {ADMIN, BQT, ACCOUNTANT, TREASURER}` | `CR-DB-01`, `CR-BE-01` |
| Mã lỗi xác thực | Chưa chuẩn hóa `ADMIN_LOCKED`, `SAME_AS_OLD_PASSWORD` | Chuẩn hóa `403 ADMIN_LOCKED`, `400 SAME_AS_OLD_PASSWORD` | `CR-BE-01` |
| Chính sách mật khẩu | Chưa nêu rõ ràng buộc chữ và số | Quy định tối thiểu `8` ký tự gồm chữ và số | `CR-BE-01`, `AC-29.1` |
| Mã lỗi `404` | Ghi `USER_NOT_FOUND` | Chuẩn hóa về `NOT_FOUND` | `CR-BE-01` |
| `ROLE_TYPE_MISMATCH` | Thiếu chặn gán chéo nhóm nhân sự và `RESIDENT` | Chặn `409 ROLE_TYPE_MISMATCH` ở `create_user` và `set_user_role` | `CR-BE-01`, `AC-30.5` |
| `DUPLICATE_EMAIL` | Thiếu kiểm tra trùng email | Bổ sung `409 DUPLICATE_EMAIL` ở `create_user` và `update_user` | `CR-BE-01`, `AC-30.1` |
| `AuditLog (CREATE_USER)` | Bỏ trống ghi vết khi tạo tài khoản | Ghi `AuditLog (CREATE_USER)` không lưu mật khẩu tạm | `CR-BE-01`, `AC-30.1`, `AC-44.1` |
| Mở khóa / reset | Chưa nêu đặt lại bộ đếm khóa tạm | `unlock_user` và `reset_user_password` đặt lại `failed_login_count`, `locked_until` | `CR-BE-01`, `AC-30.3` |
| Thu hồi phiên | Chưa thu hồi phiên khi khóa tài khoản | Thu hồi phiên khi `lock` / `PATCH is_active=false`; giữ phiên khi `CHANGE_ROLE` | `CR-BE-01`, `AC-30.2`, `AC-30.4` |
| `temporary_password` | Dùng alias `temp_password` | Thống nhất `core/security.generate_secure_temporary_password` và `temporary_password` | `CR-BE-01` |
