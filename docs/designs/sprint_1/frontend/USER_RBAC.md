# Thiết kế Frontend cụm Tài khoản Phân quyền

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [USER_RBAC.md](../../../specs/sprint_1/USER_RBAC.md) (`v1.5`)
- Thiết kế Backend tương ứng: [USER_RBAC.md](../backend/USER_RBAC.md) (`v1.5`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Tài khoản Phân quyền trên Frontend gồm bối cảnh xác thực, khung điều hướng theo quyền và các trang/hộp thoại quản trị phiên và người dùng:

```text
frontend/src/
├── App.tsx                                   # Định tuyến /login, /admin/users qua ProtectedRoute & RoleRoute
├── context/AuthContext.tsx                   # State user, role, login, logout, refreshUser, hasRole
├── components/layout/
│   ├── AppShell.tsx                          # Khóa <Outlet /> và ép bật ChangePasswordModal nếu must_change_password
│   ├── Header.tsx                            # Vô hiệu hóa Omnibox khi must_change_password; nút mở đổi mật khẩu
│   └── Sidebar.tsx                           # Lọc menu điều hướng theo RoleCode
└── pages/
    ├── auth/
    │   ├── LoginPage.tsx                     # Đăng nhập tài khoản + cảnh báo 423 ACCOUNT_LOCKED
    │   └── ChangePasswordModal.tsx           # Đổi mật khẩu (preventClose khi lần đầu đăng nhập)
    └── admin/UsersManagementPage.tsx         # Quản lý nhân sự, phân trang, lọc, khóa, reset mật khẩu, đổi vai trò
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[LoginPage /login] --> B[POST /auth/login thanh cong]
    B --> C{must_change_password}
    C -- true --> D[AppShell an Outlet + ChangePasswordModal preventClose]
    D --> E[POST /auth/change-password + refreshUser]
    E --> F[Dashboard /dashboard]
    C -- false --> F
    F --> G[Header Menu -> Mo ChangePasswordModal tu do]
    F --> H{Role ADMIN trong Sidebar}
    H -- Co --> I[UsersManagementPage /admin/users]
```

### Bố cục màn hình
- **Trang Đăng nhập (`LoginPage`)**: Khung thẻ trung tâm gồm tiêu đề hệ thống BlueMoon, ô nhập `username`, `password`, vùng cảnh báo lỗi `errorMessage` (hiển thị nổi bật khi `isLocked = true` ứng với HTTP `423`), nút `Đăng nhập`; đã loại bỏ hoàn toàn khối đăng nhập demo.
- **Hộp thoại Đổi mật khẩu (`ChangePasswordModal`)**: 3 trường nhập (`oldPassword`, `newPassword`, `confirmPassword`), thông báo chính sách mật khẩu tối thiểu 8 ký tự gồm chữ hoa, chữ thường, chữ số; ẩn nút đóng và chặn click nền ngoài khi `preventClose = true`.
- **Trang Quản trị Tài khoản (`/admin/users` — `UsersManagementPage`)**:
  - Tiêu đề trang kèm nút `Tạo tài khoản`.
  - Thanh bộ lọc gồm ô tìm kiếm từ khóa (debounce `300ms`), bộ lọc vai trò (`roleFilter`) và bộ lọc trạng thái kích hoạt (`activeFilter`).
  - Bảng danh sách người dùng (`PAGE_SIZE = 20`) gồm `7` cột (`Tên đăng nhập`, `Họ và tên`, `Email / SĐT`, `Vai trò`, `Đăng nhập gần nhất`, `Trạng thái`, `Thao tác`; không hiển thị cột `must_change_password`), kèm các icon button thao tác mang nhãn `title` là `Chỉnh sửa thông tin tài khoản`, `Gán vai trò`, `Cấp lại mật khẩu tạm`, `Khóa tài khoản`/`Mở khóa tài khoản` với kiểm soát chặn tự khóa/tự đổi quyền chính mình (`isSelf`).
  - Các modal phụ trợ: Tạo tài khoản (`createOpen`), Sửa thông tin (`editOpen`), Hiển thị mật khẩu tạm một lần (`tempPasswordResult`) và Đổi vai trò (`changeRoleOpen`).

### Thành phần giao diện
- `LoginPage`: Form đăng nhập điều khiển bởi `useAuth().login(username, password)`.
- `ChangePasswordModal`: Nhận props điều khiển mở/đóng và `preventClose` (khi lần đầu đăng nhập từ `AppShell` truyền `isFirstLogin`), xử lý gọi `ApiClient.changePassword` và đồng bộ `refreshUser()`.
- `Header` & `Sidebar`: `Header` tính `canSearch = !user?.must_change_password && hasRole('ADMIN', 'ACCOUNTANT', 'TREASURER')`; `Sidebar` ẩn các mục ngoài thẩm quyền `RoleCode` của người dùng.
- `UsersManagementPage`: Bao bọc bởi `RoleRoute` với `roles={['ADMIN']}`, hiển thị mật khẩu tạm (`UserWithTempPassword` / `TempPassword`) cho Admin sao chép ngay sau khi tạo mới hoặc đặt lại mật khẩu.

### Quản lý trạng thái giao diện
- **`AuthContext`**: `user: User | null`, `isLoading: boolean`; hàm `refreshUser()` gọi `GET /api/v1/auth/me` khi khởi động nếu có token và sau khi đổi mật khẩu; `logout()` gọi `POST /api/v1/auth/logout` rồi xóa token.
- **`LoginPage`**: `username`, `password`, `submitting`, `errorMessage`, `isLocked`.
- **`ChangePasswordModal`**: `oldPassword`, `newPassword`, `confirmPassword`, `loading`.
- **`UsersManagementPage`**: `users`, `total`, `page` (`PAGE_SIZE = 20`), `roles`, `searchKw`, `debouncedSearch`, `roleFilter`, `activeFilter`, cùng state cho modal tạo (`newUsername`, `newFullName`, `newEmail`, `newPhone`, `newRoleId`), sửa (`editTarget`, `editFullName`, `editEmail`, `editPhone`), đổi vai trò (`targetUser`, `selectedRoleId`) và `tempPasswordResult`.

### Tích hợp API
- `ApiClient.login(username, password)` $\rightarrow$ `POST /api/v1/auth/login`.
- `ApiClient.getMe()` $\rightarrow$ `GET /api/v1/auth/me`; `ApiClient.logout()` $\rightarrow$ `POST /api/v1/auth/logout`; `ApiClient.changePassword(old_password, new_password)` $\rightarrow$ `POST /api/v1/auth/change-password`.
- `ApiClient.getRoles()` $\rightarrow$ `GET /api/v1/roles`.
- `ApiClient.getUsers({ page, page_size: PAGE_SIZE, q, role, is_active })` $\rightarrow$ `GET /api/v1/users`.
- `ApiClient.createUser`, `updateUser`, `setUserRole`, `lockUser`, `unlockUser`, `resetUserPassword` tương ứng tới cụm endpoints `/api/v1/users*`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Giao diện xác thực và quản trị người dùng mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa khôi phục phiên qua máy chủ khi tải lại trang và chưa gắn đầy đủ luồng API `/auth`, `/users`, `/roles`.

#### Nội dung mới
- Khởi tạo các màn hình `LoginPage`, `ChangePasswordModal` và `UsersManagementPage` từ bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu chuyển sang kết nối REST API thực tế qua `ApiClient`.
- Xử lý `BUG_FE_US_28_AUTH_SESSION_01`: chuẩn hóa luồng khôi phục phiên `AuthContext` qua `GET /api/v1/auth/me` và thống nhất phạm vi thành phần giao diện thuộc Sprint 1.

### v1.1

#### Nội dung cũ
- `ChangePasswordModal` cho phép đóng modal khi bắt buộc đổi mật khẩu lần đầu, ẩn ô nhập mật khẩu tạm thời và không gọi `refreshUser()` sau khi thành công.
- Tuyến `/admin/users` thiếu lớp bảo vệ `RoleRoute`.

#### Nội dung mới
- Xử lý `BUG_FE_US_29_FIRST_LOGIN_03`: bật `preventClose` cho lần đăng nhập đầu, yêu cầu nhập `oldPassword` và gọi `refreshUser()` sau khi đổi mật khẩu thành công.
- Xử lý `BUG_FE_US_01_RBAC_DECIMAL_04`: gắn `RoleRoute(['ADMIN'])` bảo vệ tuyến `/admin/users` trong `App.tsx`.

### v1.2

#### Nội dung cũ
- Khi `must_change_password = true`, `AppShell` vẫn mount `<Outlet />` và `Header` vẫn mở ô tìm kiếm Omnibox gây ra loạt HTTP `403 PASSWORD_CHANGE_REQUIRED`.
- `UsersManagementPage` thiếu bộ lọc theo `role` và `is_active` phía server.

#### Nội dung mới
- Bổ sung bộ lọc `roleFilter`, `activeFilter` phía server và thanh tìm kiếm debounce (`300ms`) trên `UsersManagementPage`.
- Xử lý `BUG_FE_US_29_BACKGROUND_QUERIES_01`: chặn render `<Outlet />` trong `AppShell` và vô hiệu hóa `canSearch` trên `Header` khi `must_change_password = true`.
- Cập nhật cấu hình định tuyến RBAC qua các vai trò (đồng bộ đến Sprint 3), kèm rà soát đối chiếu thiết kế Frontend với đặc tả `USER_RBAC.md` (`v1.5`), `docs/openapi.yaml` và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
