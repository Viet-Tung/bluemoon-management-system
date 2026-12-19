# Thiết kế Frontend cụm Xác thực Bảo mật

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [AUTH_SECURITY.md](../../../specs/sprint_1/AUTH_SECURITY.md) (`v2.0`)
- Thiết kế Backend tương ứng: [AUTH_SECURITY.md](../backend/AUTH_SECURITY.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Xác thực Bảo mật ở tầng giao diện gồm bộ định tuyến phân quyền 5 vai trò, khung ứng dụng, lớp giao tiếp HTTP tập trung và trang quản trị sao lưu/phục hồi:

```text
frontend/src/
├── App.tsx                             # ProtectedRoute, RoleRoute chuẩn Ma trận 5 vai trò
├── types/index.ts                      # RoleCode (5 vai trò), User, BackupJob, BackupPolicy, Page, ApiErrorDetail
├── api/index.ts                        # ApiError, ApiClient (Idempotency-Key, timeout, handler 401/403 tập trung)
├── context/AuthContext.tsx           # Quản lý phiên JWT, hasRole, refreshUser, logout
├── components/layout/AppShell.tsx    # Bố cục chính, khóa <Outlet /> khi must_change_password = true
└── pages/admin/SystemBackupPage.tsx  # Màn hình /admin/backups (chỉ ADMIN: Backup, Policy & Restore)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Truy cap URL bat ky] --> B{ProtectedRoute da dang nhap}
    B -- Khong --> C[Chuyen huong /login]
    B -- Co --> D{RoleRoute hasRole ADMIN}
    D -- Khong du quyen --> E[Chuyen huong theo vai tro mac dinh]
    D -- La ADMIN --> F{must_change_password}
    F -- true --> G[Khoa Outlet va buoc ChangePasswordModal]
    F -- false --> H[SystemBackupPage /admin/backups]
    H --> I[Xem / Sua BackupPolicy]
    H --> J[Kich hoat Backup thu cong]
    H --> K[Xac nhan Restore tu ban SUCCEEDED]
```

### Bố cục màn hình
- **Khung điều hướng (`AppShell`)**: Thanh `Sidebar` hiển thị đúng các mục được cấp quyền theo 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`); thanh `Header` kèm menu tài khoản; vùng nội dung `<Outlet />` chỉ mở khi `must_change_password = false`. Đáp ứng `NFR-006` (chạy ổn định trên Chrome/Edge mới nhất, cố gắng với Firefox/Safari, tương thích cơ bản trên máy tính bảng) và `NFR-007` (giao diện tiếng Việt rõ ràng, cỡ chữ và độ tương phản phù hợp người lớn tuổi).
- **Màn hình Sao lưu & Phục hồi (`/admin/backups` — `SystemBackupPage`)**:
  - **Khối Chính sách sao lưu tự động:** Hiển thị và cho phép cập nhật lịch chạy (`cron_schedule`, mặc định `02:00`), thời gian lưu giữ (`retention_days >= 30`), đích lưu trữ (`storage_target` không rỗng), công tắc bật/tắt tự động (`enabled`) và nút `Lưu chính sách`, kèm kiểm tra hợp lệ và báo lỗi cụ thể ngay tại từng trường (`NFR-007`).
  - **Khối Tác vụ & Lịch sử (`PAGE_SIZE = 20`):** Nút `Kích hoạt sao lưu ngay`, tự động polling tiến độ qua `GET /system/backups/{id}` cho tác vụ `202 Accepted` (`QUEUED`/`RUNNING` $\rightarrow$ `SUCCEEDED`/`FAILED` kèm `error_message`), bộ lọc theo trạng thái (`QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`), hiển thị tổng số `total` từ server, bảng lịch sử gồm loại tác vụ (`BACKUP`/`RESTORE`), nguồn kích hoạt (`MANUAL`/`SCHEDULED`), trạng thái badge, dung lượng, vị trí lưu trữ, thời điểm hết hạn (`expires_at`), nút xem chi tiết và nút `Phục hồi` cho bản sao `BACKUP` ở trạng thái `SUCCEEDED` (hiển thị rõ thông báo nếu server trả `409 BACKUP_NOT_SUCCEEDED` hoặc `RESTORE_IN_PROGRESS`).
  - **Hộp thoại Xác nhận Phục hồi & Thông báo cắt chuyển:** Hiển thị thông tin bản sao nguồn và lưu ý cơ chế phục hồi sang CSDL đích mới (`bluemoon_restored`) trước khi gửi lệnh; khi job `RESTORE` chuyển sang `SUCCEEDED`, hiển thị tên/vị trí CSDL đích (`storage_location`) cùng hướng dẫn quản trị kỹ thuật cập nhật `DATABASE_URL` và khởi động lại dịch vụ.

### Thành phần giao diện
- `ProtectedRoute`: Chờ khởi tạo phiên trong `AuthContext`; điều hướng về `/login` nếu chưa đăng nhập.
- `RoleRoute`: Nhận mảng `RoleCode[]` thuộc 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`); điều hướng về màn hình mặc định đúng thẩm quyền khi không đủ quyền (`/admin/users` cho `ADMIN`, `/dashboard` cho `BQT` và `ACCOUNTANT`, `/cashier` cho `TREASURER`, `/portal` cho `RESIDENT`).
- `ApiError` & `ApiClient`: Tự đính kèm `Authorization: Bearer <token>`, hỗ trợ header `Idempotency-Key` cho các thao tác thu tiền (`AC-46.2`), xử lý timeout đủ rộng cho các tác vụ nặng tới `10s` theo `NFR-005` ($\ge 15000\text{ms}$ cho JSON/báo cáo/tạo kỳ thu), ánh xạ phản hồi lỗi `Error` thành `ApiError` (phân biệt `403 ADMIN_LOCKED`, `PASSWORD_CHANGE_REQUIRED`, `FORBIDDEN`) và tự động gọi handler đăng xuất khi nhận `401` ngoài `/auth/login`.
- `SystemBackupPage`: Chỉ cho phép `['ADMIN']`; điều phối tác vụ cấu hình `BackupPolicy`, kích hoạt sao lưu, xem chi tiết job và phục hồi dữ liệu.

### Quản lý trạng thái giao diện
- **`AuthContext`**: Trạng thái người dùng hiện hành (`User` kèm `RoleCode`), trạng thái đang tải phiên khởi tạo và hàm đồng bộ lại thông tin phiên.
- **`SystemBackupPage`**: Dữ liệu chính sách sao lưu hiện hành, danh sách/trang lịch sử `BackupJob`, tổng bản ghi từ server, bộ lọc trạng thái, bản ghi đang xem chi tiết/chờ xác nhận phục hồi và trạng thái đang gửi lệnh.

### Tích hợp API
- `ApiClient.getBackupPolicy()` $\rightarrow$ `GET /api/v1/system/backup-policy`.
- `ApiClient.updateBackupPolicy(payload)` $\rightarrow$ `PATCH /api/v1/system/backup-policy`.
- `ApiClient.getBackupJobs({ page, page_size: PAGE_SIZE, status })` $\rightarrow$ `GET /api/v1/system/backups`.
- `ApiClient.getBackupJob(id)` $\rightarrow$ `GET /api/v1/system/backups/{id}`.
- `ApiClient.triggerBackup()` $\rightarrow$ `POST /api/v1/system/backups` (`202 Accepted`).
- `ApiClient.restoreBackup(id)` $\rightarrow$ `POST /api/v1/system/backups/{id}/restore` (`202 Accepted`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Khung định tuyến `App.tsx`, `ApiClient` và trang `/admin/backups` phiên bản 4 vai trò chỉ hỗ trợ tạo/xem danh sách sao lưu thủ công. | Cập nhật `ProtectedRoute`, `RoleRoute`, xử lý `401`, phân trang `PAGE_SIZE = 20` và badge trạng thái trên `SystemBackupPage`. | Khởi tạo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Giao diện mới chỉ theo 4 vai trò (`ADMIN` kiêm `BQT`), `SystemBackupPage` chưa có biểu mẫu cấu hình `backup-policy`, xem chi tiết từng job và thao tác `restore`; mô tả còn chứa tên biến nội bộ. | Đồng bộ theo chuẩn 4 SSOT (`CR-FE-01`): mở rộng `RoleCode` **5 vai trò** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) với fallback điều hướng đúng cho từng vai trò, nâng timeout `ApiClient` đáp ứng `NFR-005` + hỗ trợ `Idempotency-Key`, mở rộng `SystemBackupPage` quản lý `BackupPolicy`, polling chi tiết job (`backups/{id}`) và luồng xác nhận `restore`, phủ `NFR-006`/`NFR-007` và gỡ tên biến/hàm nội bộ. | `CR-FE-01`, `NFR-005`, `NFR-006`, `NFR-007` |
