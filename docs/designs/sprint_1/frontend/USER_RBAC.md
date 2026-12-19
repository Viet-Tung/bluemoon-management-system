# Thiết kế Frontend cụm Tài khoản Phân quyền

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [USER_RBAC.md](../../../specs/sprint_1/USER_RBAC.md) (`v2.0`)
- Thiết kế Backend tương ứng: [USER_RBAC.md](../backend/USER_RBAC.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Tài khoản Phân quyền ở tầng giao diện gồm bối cảnh xác thực, khung điều hướng theo **5 vai trò** và các màn hình/hộp thoại quản trị phiên và tài khoản nhân sự:

```text
frontend/src/
├── App.tsx                                   # Định tuyến /login, /admin/users theo Ma trận 5 vai trò
├── types/index.ts                            # RoleCode (ADMIN | BQT | ACCOUNTANT | TREASURER | RESIDENT), User...
├── api/index.ts                              # login, logout, getMe, changePassword, getRoles, getUsers, users CRUD/lock/role
├── context/AuthContext.tsx                   # Phiên xác thực, hasRole, refreshUser, logout
├── components/layout/
│   ├── AppShell.tsx                          # Khóa <Outlet /> và cưỡng chế ChangePasswordModal khi must_change_password
│   ├── Header.tsx                            # Khóa Omnibox khi must_change_password; phân quyền tìm kiếm theo US-23
│   └── Sidebar.tsx                           # Menu điều hướng lọc chuẩn theo 5 vai trò (SoD)
└── pages/
    ├── auth/
    │   ├── LoginPage.tsx                     # Đăng nhập + thông báo 401/403/423
    │   └── ChangePasswordModal.tsx           # Đổi mật khẩu (khóa đóng khi lần đầu đăng nhập)
    └── admin/UsersManagementPage.tsx         # Quản trị 4 vai trò nhân sự (chỉ ADMIN)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart TD
    A[LoginPage /login] --> B[POST /api/v1/auth/login thanh cong]
    B --> C{must_change_password}
    C -- true --> D[AppShell khoa Outlet va bat ChangePasswordModal]
    D --> E[POST /auth/change-password + GET /auth/me]
    E --> F[Dieu huong mac dinh theo 5 vai tro]
    C -- false --> F
    F --> G1[ADMIN -> /admin/users]
    F --> G2[BQT / ACCOUNTANT -> /dashboard]
    F --> G3[TREASURER -> /cashier]
    F --> G4[RESIDENT -> /portal]
    F --> I[Header Menu -> Mo ChangePasswordModal hoac Dang xuat]
```

### Bố cục màn hình
- **Trang Đăng nhập (`/login` — `LoginPage`)**: Biểu mẫu nhập `username`, `password`, hiển thị thông báo lỗi thống nhất cho `401 INVALID_CREDENTIALS` (`"Tên đăng nhập hoặc mật khẩu không đúng"`, không nêu mục nào sai), `403 ADMIN_LOCKED` (tài khoản bị `ADMIN` khóa), `423 ACCOUNT_LOCKED` (khóa tạm 15 phút); không hiển thị nút đăng nhập mẫu. Sau đăng nhập hợp lệ điều hướng về trang mặc định theo vai trò (`/admin/users`, `/dashboard`, `/cashier`, `/portal`).
- **Hộp thoại Đổi mật khẩu (`ChangePasswordModal`)**: 3 trường nhập (mật khẩu hiện tại, mật khẩu mới, xác nhận), hiển thị yêu cầu độ mạnh mật khẩu (`>= 8` ký tự gồm cả chữ và số, không trùng mật khẩu cũ — xử lý lỗi `400 WRONG_OLD_PASSWORD`, `400 SAME_AS_OLD_PASSWORD`, `400 VALIDATION_ERROR`); ẩn nút đóng và chặn nhấn ra ngoài khi là lần đăng nhập đầu (`must_change_password = true`), nhưng vẫn cung cấp nút Đăng xuất trên giao diện khóa.
- **Thanh điều hướng (`Sidebar` & `Header`)**:
  - `Sidebar` chỉ hiển thị mục thuộc thẩm quyền vai trò hiện tại trong **5 vai trò** (`ADMIN`: Tài khoản & Phân quyền, Nhật ký hoạt động, Sao lưu dữ liệu; `BQT`: Trang chủ điều hành, Căn hộ/Hộ/Nhân khẩu, Biến động & Công an, Phương tiện, Đề nghị cư dân, Duyệt miễn giảm, Công nợ/Báo cáo, Tham khảo khoản thu/kỳ thu/quỹ; `ACCOUNTANT`: Trang chủ tài chính, Khoản thu/Đơn giá/Miễn giảm, Kỳ thu & Thu hộ/Đối soát, Quầy chuyển khoản & Hủy giao dịch, Quỹ & Quyết toán, Công nợ/Báo cáo, Tham khảo hộ/xe; `TREASURER`: Quầy thu ngân, Tra cứu nhanh hộ nộp tiền, Ghi nhận thu hộ/Quỹ tại quầy; `RESIDENT`: Cổng thông tin cư dân `/portal` — hồ sơ hộ, đề nghị chỉnh sửa, công nợ, biên lai, tiện ích & quỹ).
  - `Header` bật thanh tìm kiếm Omnibox riêng cho `BQT` và `ACCOUNTANT` sau khi đã hoàn tất đổi mật khẩu lần đầu (`US-23`); menu người dùng cung cấp thao tác Đổi mật khẩu và nút Đăng xuất (`AC-28.5`: gọi `POST /auth/logout`, xóa token cục bộ và đưa về `/login`).
- **Trang Quản trị Tài khoản (`/admin/users` — `UsersManagementPage`)**:
  - Chỉ `ADMIN` truy cập; gồm thanh tìm kiếm, bộ lọc theo đủ **5 vai trò** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) và trạng thái kích hoạt (`PAGE_SIZE = 20`).
  - Bảng tài khoản gồm Tên đăng nhập, Họ tên, Email/SĐT, Vai trò, Đăng nhập gần nhất, Trạng thái và nhóm thao tác (Sửa, Đổi vai trò, Cấp lại mật khẩu tạm, Khóa/Mở khóa) — vô hiệu hóa thao tác tự khóa hoặc tự đổi vai trò chính mình, và **ẩn/chặn nút Đổi vai trò đối với tài khoản `RESIDENT`** (`AC-30.5`).
  - Modal Tạo mới và Modal Đổi vai trò chỉ cho chọn trong **4 vai trò nhân sự** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, loại bỏ `RESIDENT`); modal hiển thị mật khẩu tạm một lần sau tạo mới/cấp lại mật khẩu.

### Thành phần giao diện
- `AuthContext`: Quản lý trạng thái người dùng đang đăng nhập, hàm kiểm tra quyền `hasRole(...roles)`, hàm tải lại hồ sơ `refreshUser()` và `logout()`.
- `LoginPage`: Điều phối form đăng nhập và trạng thái khóa tạm `423`.
- `ChangePasswordModal`: Dùng chung cho cưỡng chế lần đầu (`preventClose = true`) và đổi mật khẩu chủ động.
- `Sidebar` & `Header`: Tuân thủ Ma trận phân quyền 5 vai trò (`ADMIN` tách khỏi nghiệp vụ cư dân/tài chính; `Omnibox` giới hạn theo `US-23`).
- `UsersManagementPage`: Bao bọc bởi `RoleRoute(['ADMIN'])`; hiển thị bảng và các modal quản trị tài khoản nhân sự.

### Quản lý trạng thái giao diện
- **Ngữ cảnh xác thực**: thông tin `User` (kèm `role.code` trong 5 vai trò) và trạng thái khởi tạo phiên.
- **Màn hình Đăng nhập & Đổi mật khẩu**: dữ liệu form, cờ chờ phản hồi, thông báo lỗi/trạng thái khóa.
- **Màn hình Quản trị Tài khoản**: danh sách phân trang `PAGE_SIZE = 20`, tổng số bản ghi, bộ lọc từ khóa/vai trò/trạng thái, danh mục vai trò hợp lệ, đối tượng đang chỉnh sửa/đổi vai trò và kết quả mật khẩu tạm hiển thị một lần.

### Tích hợp API
- `ApiClient.login`, `logout`, `getMe`, `changePassword` $\rightarrow$ `/api/v1/auth/*`.
- `ApiClient.getRoles()` $\rightarrow$ `GET /api/v1/roles`.
- `ApiClient.getUsers`, `createUser`, `getUser`, `updateUser`, `setUserRole`, `lockUser`, `unlockUser`, `resetUserPassword` $\rightarrow$ `/api/v1/users*` (đọc `temporary_password` từ phản hồi `UserWithTempPassword` / `TempPassword`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Giao diện đăng nhập, đổi mật khẩu và quản trị người dùng theo cấu trúc 4 vai trò (`ADMIN` kiêm `BQT`), dùng biến state nội bộ trong mô tả thiết kế và cho phép `TREASURER`/`ADMIN` dùng Omnibox trên `Header`. | Cập nhật khôi phục phiên qua `/auth/me`, khóa modal đổi mật khẩu lần đầu, lọc `UsersManagementPage` phía server và khóa Omnibox khi chưa đổi mật khẩu. | Khởi tạo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Thiết kế Frontend mới chỉ bám 4 vai trò (`ADMIN` thấy cả menu cư dân/tài chính), chọn `temporary_password` kèm alias cũ và phân quyền thanh tìm kiếm `Header` chưa khớp `US-23`. | Đồng bộ chuẩn 4 SSOT (`CR-FE-01`): mở rộng `RoleCode` **5 vai trò** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), bổ sung định tuyến mặc định đủ 5 vai trò, luồng đăng xuất `AC-28.5`, thông báo `401 INVALID_CREDENTIALS`/`403 ADMIN_LOCKED`/`400 SAME_AS_OLD_PASSWORD`, quy tắc mật khẩu `>= 8` ký tự chữ và số, chi tiết menu `Sidebar` 5 vai trò, bộ lọc đủ 5 vai trò & chặn đổi vai trò cho `RESIDENT` trong `UsersManagementPage`, giới hạn hiển thị Omnibox theo `US-23` (`BQT`, `ACCOUNTANT`) và bỏ tên biến state nội bộ khỏi tài liệu thiết kế. | `US-23`, `CR-FE-01`, `AC-28.5` |
