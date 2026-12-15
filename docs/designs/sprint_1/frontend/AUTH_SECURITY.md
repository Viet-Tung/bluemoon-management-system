# Thiết kế Frontend cụm Xác thực Bảo mật

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUTH_SECURITY.md](../../../specs/sprint_1/AUTH_SECURITY.md) (`v1.5`)
- Thiết kế Backend tương ứng: [AUTH_SECURITY.md](../backend/AUTH_SECURITY.md) (`v1.5`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Xác thực Bảo mật ở tầng giao diện gồm bộ định tuyến phân quyền, khung ứng dụng, lớp giao tiếp HTTP tập trung và trang quản trị sao lưu CSDL:

```text
frontend/src/
├── App.tsx                             # ProtectedRoute, RoleRoute, định tuyến chuẩn theo vai trò
├── types/index.ts                      # RoleCode, User, BackupJob, Page, ApiErrorDetail
├── api/index.ts                        # ApiError, ApiClient (executeFetch, timeout 8000ms, 401 handler)
├── context/AuthContext.tsx             # Quản lý phiên JWT, hasRole, refreshUser, logout
├── components/layout/AppShell.tsx      # Bố cục chính, khóa <Outlet /> khi must_change_password = true
└── pages/admin/SystemBackupPage.tsx    # Màn hình /admin/backups (US-45, chỉ ADMIN)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Truy cap URL bat ky] --> B{ProtectedRoute co user}
    B -- Khong --> C[Chuyen huong login]
    B -- Co --> D{RoleRoute hasRole ADMIN}
    D -- Khong du quyen --> E[Chuyen huong dashboard]
    D -- La ADMIN --> F{must_change_password}
    F -- true --> G[Khoa Outlet va buoc ChangePasswordModal]
    F -- false --> H[Man hinh SystemBackupPage]
```

### Bố cục màn hình
- **Khung điều hướng (`AppShell`)**: Thanh `Sidebar` bên trái hiển thị các mục theo quyền của người dùng, thanh `Header` phía trên gồm tìm kiếm Omnibox và menu tài khoản, vùng nội dung chính hiển thị trang con qua `<Outlet />` (chỉ render khi người dùng đã đổi mật khẩu lần đầu).
- **Màn hình Sao lưu CSDL (`/admin/backups` — `SystemBackupPage`)**:
  - Khối tiêu đề mô tả chính sách sao lưu tự động và nút `Kích hoạt sao lưu ngay` kèm trạng thái đang xử lý (`backingUp`).
  - Khối hiển thị tổng số phiên sao lưu (`total` từ API) và bảng danh sách lịch sử với các cột thời gian yêu cầu, trạng thái badge (`SUCCEEDED`, `RUNNING`, `QUEUED`, `FAILED`), dung lượng (`size_bytes`), thời điểm hoàn tất (`finished_at`) và người yêu cầu.
  - Thanh điều hướng phân trang phía dưới (`PAGE_SIZE = 20`, tính `totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))`).

### Thành phần giao diện
- `ProtectedRoute`: Chờ `isLoading` của `AuthContext`; chuyển về `/login` nếu chưa xác thực.
- `RoleRoute`: Tiếp nhận prop `roles: RoleCode[]`; gọi `hasRole(...roles)` để lọc quyền truy cập ở tầng route (`/admin/backups` yêu cầu `['ADMIN']`).
- `ApiError` & `ApiClient` (`frontend/src/api/index.ts`): Lưu trữ token trong `localStorage` (`bluemoon_token`), tự gắn `Authorization: Bearer <token>`, hủy request sau `8000ms` (`15000ms` cho tải blob) và chuyển đổi ngoại lệ HTTP/mạng sang `ApiError` (`code`, `status`, `details`).
- `SystemBackupPage`: Nút `Kích hoạt sao lưu ngay` gọi `triggerBackup()`, bảng lịch sử dùng `Badge` phân tách 4 trạng thái công việc sao lưu, nút tải lại danh sách và chuyển trang.

### Quản lý trạng thái giao diện
- **`AuthContext`**: Trạng thái `user: User | null` và `isLoading: boolean`; tự động đăng ký `ApiClient.setOnUnauthorized` để reset `user = null` và xóa token khi nhận HTTP `401` ngoài `/auth/login`.
- **`SystemBackupPage`**: Trạng thái `jobs: BackupJob[]`, `total: number`, `page: number` (mặc định `1`, kích thước trang `PAGE_SIZE = 20`), `backingUp: boolean`, `loading: boolean`, `errorMessage: string | null`.

### Tích hợp API
- `ApiClient.getBackupJobs({ page, page_size: PAGE_SIZE })` $\rightarrow$ `GET /api/v1/system/backups`, cập nhật `jobs` từ `data.items` và `total` từ `data.total`.
- `ApiClient.triggerBackup()` $\rightarrow$ `POST /api/v1/system/backups` (`202 Accepted`), thông báo thành công và gọi lại danh sách làm mới bảng lịch sử.
- Khi hết phiên JWT (HTTP `401` ngoài `/auth/login`), `ApiClient.executeFetch` gọi `setToken(null)` và `onUnauthorized()` để đưa ứng dụng về trạng thái chưa đăng nhập.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có khung thành phần Frontend và lớp `ApiClient` cho bảo mật và sao lưu hệ thống.

#### Nội dung mới
Thiết lập hệ thống design tokens (`d0f71ca`), khởi tạo `SystemBackupPage` ban đầu ở `53bfd3f` (đọc mảng `BackupJob[]` kèm delay mô phỏng `setTimeout`), sau đó thay bằng `ApiClient` REST `/api/v1` thực tế và nối phân trang `page: 1, page_size: 50` (commits `c0632f1`, `92394d6`).

### v1.1

#### Nội dung cũ
Tuyến đường `/admin/backups` chưa được bao bọc bởi `RoleRoute` trên router chính `App.tsx`.

#### Nội dung mới
Bổ sung `RoleRoute` với `roles={['ADMIN']}` bao quanh `<SystemBackupPage />` tại commit `d81b49a`.

### v1.2

#### Nội dung cũ
- `SystemBackupPage` lấy cố định 50 bản ghi không có phân trang, hiển thị `jobs.length` làm tổng số và thiếu phân biệt đầy đủ badge trạng thái sao lưu.
- Luồng xử lý `401` trong `ApiClient` cần thống nhất khi hết hạn phiên.

#### Nội dung mới
Cập nhật callback `onUnauthorized` cho `ApiClient` (`8947263`), hoàn thiện badge trạng thái `QUEUED`/`RUNNING`/`SUCCEEDED`/`FAILED` (`5b5cbe7`), bổ sung phân trang `PAGE_SIZE = 20` kèm hiển thị đúng `total` trên `SystemBackupPage` (`8746ca4`, `8884b88`; `BUG_FE_US_45_BACKUP_PAGINATION_03`) và đồng bộ đặc tả `AUTH_SECURITY.md v1.5`.
