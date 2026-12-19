# Đặc tả cụm Tài khoản Phân quyền

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Tài khoản Phân quyền (`US-28`, `US-29`, `US-30`, `US-31`) thuộc phạm vi Sprint 1 (`13/10/2026 - 30/10/2026`), cung cấp vòng đời danh tính hoàn chỉnh: xác thực JWT, khóa tạm chống dò mật khẩu, bắt buộc đổi mật khẩu lần đầu, quản trị tài khoản nhân sự và kiểm soát phân quyền **5 vai trò độc lập** bảo đảm phân tách nhiệm vụ (SoD: `ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).

- `US-28`: Đăng nhập (`POST /api/v1/auth/login`), đăng xuất thu hồi phiên tức thì (`POST /api/v1/auth/logout`), lấy hồ sơ cá nhân (`GET /api/v1/auth/me`), khóa tạm sau `5` lần sai mật khẩu, thông báo lỗi thống nhất chống dò quét username.
- `US-29`: Đổi mật khẩu cá nhân (`POST /api/v1/auth/change-password`) với kiểm tra mật khẩu cũ, từ chối mật khẩu trùng mật khẩu cũ và ràng buộc độ mạnh; cưỡng chế đổi mật khẩu khi `must_change_password = true` ở cả Backend lẫn Frontend.
- `US-30`: Quản trị tài khoản nhân sự (`GET/POST /api/v1/users`, `GET/PATCH /api/v1/users/{userId}`, `lock`/`unlock`/`reset-password`) dành riêng cho vai trò `ADMIN`, hỗ trợ tạo/cấp lại mật khẩu tạm thời, khóa/mở khóa thu hồi phiên tức thì và ghi nhận `AuditLog`.
- `US-31`: Danh mục **5 vai trò chuẩn** (`GET /api/v1/roles`), điều chỉnh vai trò giữa **4 vai trò nhân sự** (`PUT /api/v1/users/{userId}/role`) với hiệu lực tức thì ở thao tác kế tiếp, chặn trộn nhóm nhân sự với `RESIDENT` (`D-12`), và bảo vệ menu/route giao diện đúng Ma trận phân quyền.

### Kiến trúc áp dụng
- **Stateful Token Verification trên JWT Stateless**: Kết hợp JWT `HS256` (`exp` `480` phút) với danh sách thu hồi phiên (blacklist khi `/auth/logout`, `/users/{userId}/lock` hoặc `PATCH is_active = false`) và đọc lại trạng thái `users` + `roles` từ CSDL ở mỗi request để khóa tài khoản hay đổi vai trò có hiệu lực tức thì mà không làm gián đoạn phiên hợp lệ khi đổi vai trò (`AC-30.2`, `AC-30.4`).
- **Tách biệt 4 Vai trò Nhân sự và Vai trò Cư dân (`D-12`)**: Cụm `/api/v1/users` chỉ tạo và điều chuyển giữa **4 vai trò nhân sự** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`); tài khoản `RESIDENT` được sinh tự động gắn với Hộ ở cụm Quản lý Căn hộ & Hộ (`US-01`); mọi thao tác gán chéo giữa nhân sự và `RESIDENT` bị từ chối (`409 ROLE_TYPE_MISMATCH`).
- **Fail-Closed First-Login Gate**: Tài khoản còn `must_change_password = true` bị chặn (`403 PASSWORD_CHANGE_REQUIRED`) ở mọi API nghiệp vụ ngoài cụm `/auth`; giao diện khóa khung điều hướng chính và thanh tìm kiếm cho tới khi đổi mật khẩu thành công.
- **Audit Trail Toàn diện**: Mọi hành vi tạo, sửa, khóa/mở khóa, cấp lại mật khẩu và đổi vai trò trên `/api/v1/users*` đều ghi bản ghi bất biến vào `audit_logs`.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy, PyJWT (`HS256`), `bcrypt`, `secrets` (sinh mật khẩu tạm ngẫu nhiên).
- **Database**: PostgreSQL 15+ (`roles` 5 bản ghi chuẩn, `users` với `ux_users_username` và `ux_users_household`, `audit_logs`).
- **Frontend**: React, TypeScript, `AuthContext`, `AppShell`, `LoginPage`, `ChangePasswordModal`, `UsersManagementPage`, `ApiClient`.

### Danh sách User Story

#### US-28

##### Mô tả nhu cầu
Người dùng thuộc **5 vai trò** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) cần đăng nhập và đăng xuất an toàn, vào đúng giao diện thẩm quyền, được bảo vệ trước tấn công dò mật khẩu và chấm dứt phiên ngay lập tức khi đăng xuất.

##### Tiêu chí nghiệm thu
- `AC-28.1`: Đăng nhập đúng tài khoản qua `POST /api/v1/auth/login` trả `LoginResponse` (`token`, `token_type: "Bearer"`, `expires_in`, `user`) và điều hướng vào màn hình mặc định phù hợp với vai trò (`ADMIN` $\rightarrow$ `/admin/users`, `BQT` & `ACCOUNTANT` $\rightarrow$ `/dashboard`, `TREASURER` $\rightarrow$ `/cashier`, `RESIDENT` $\rightarrow$ `/portal`).
- `AC-28.2`: Nhập sai tên đăng nhập hoặc mật khẩu trả thống nhất `401 INVALID_CREDENTIALS` (thông báo `"Tên đăng nhập hoặc mật khẩu không đúng"`, không tiết lộ mục nào sai hay số lần thử còn lại).
- `AC-28.3`: Nhập sai mật khẩu `5` lần liên tiếp khóa tạm tài khoản `15` phút (`locked_until`, trả `423 ACCOUNT_LOCKED`, `D-13`).
- `AC-28.4`: Tài khoản bị `ADMIN` khóa (`is_active = False`) bị từ chối với `403 ADMIN_LOCKED`.
- `AC-28.5`: `POST /api/v1/auth/logout` thu hồi token hiện tại ngay lập tức và trả `204 No Content`; sử dụng lại token đó nhận `401 UNAUTHENTICATED`.
- Frontend khôi phục phiên qua `GET /api/v1/auth/me` khi khởi động/tải lại trang.

#### US-29

##### Mô tả nhu cầu
Người dùng được cấp mật khẩu tạm thời phải đổi mật khẩu ngay lần đăng nhập đầu tiên trước khi thao tác nghiệp vụ, và mọi người dùng có thể tự đổi mật khẩu cá nhân an toàn.

##### Tiêu chí nghiệm thu
- `AC-29.1`: Mật khẩu mới tối thiểu `8` ký tự gồm cả chữ và số (ít nhất 1 chữ cái và 1 chữ số, `^(?=.*[A-Za-z])(?=.*\d).{8,}$`, `D-13`); vi phạm trả `400 VALIDATION_ERROR`.
- `AC-29.2`: `POST /api/v1/auth/change-password` kiểm tra khớp `old_password` (sai trả `400 WRONG_OLD_PASSWORD`), gỡ cờ `must_change_password = False`, cập nhật `password_changed_at` và trả `204 No Content`. *(Kết hợp cổng lần đầu của `AC-30.1`: tài khoản còn `must_change_password = True` bị chặn `403 PASSWORD_CHANGE_REQUIRED` trên API ngoài `/auth` và khóa modal đổi mật khẩu trên UI cho tới khi hoàn tất).*
- `AC-29.3`: Từ chối mật khẩu mới trùng với mật khẩu hiện tại (`400 SAME_AS_OLD_PASSWORD`).

#### US-30

##### Mô tả nhu cầu
Quản trị kỹ thuật (`ADMIN`) cần tạo, cập nhật, khóa, mở khóa, cấp lại mật khẩu và thay đổi vai trò trong **4 vai trò nhân sự** với hiệu lực tức thì và đầy đủ nhật ký kiểm toán.

##### Tiêu chí nghiệm thu
- `AC-30.1`: `POST /api/v1/users` (`ADMIN`) tạo tài khoản nhân sự (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`) kèm mật khẩu tạm ngẫu nhiên (`must_change_password = True`, `D-11`), chặn trùng `username` (`409 DUPLICATE_USERNAME`), trùng `email` (`409 DUPLICATE_EMAIL`), ghi `AuditLog (CREATE_USER)` và trả `201 Created` (`UserWithTempPassword`).
- `AC-30.2`: `POST /api/v1/users/{userId}/lock` (cấm tự khóa `409 CANNOT_LOCK_SELF`) và `PATCH /api/v1/users/{userId}` (`is_active = false`) chấm dứt hiệu lực đăng nhập tức thì, thu hồi các phiên đang mở, giữ nguyên toàn bộ dữ liệu lịch sử và ghi `AuditLog (LOCK_USER)`.
- `AC-30.3`: `POST /api/v1/users/{userId}/unlock` khôi phục quyền đăng nhập tức thì (đặt lại `failed_login_count = 0`, `locked_until = None`) kèm `AuditLog (UNLOCK_USER)`. Ngoài ra, thao tác mở rộng `POST /api/v1/users/{userId}/reset-password` cấp lại `TempPassword` (`must_change_password = True`) và ghi `AuditLog (RESET_PASSWORD)`.
- `AC-30.4`: `PUT /api/v1/users/{userId}/role` thay đổi vai trò trong 4 vai trò nhân sự, cấm tự đổi vai trò chính mình (`409 CANNOT_CHANGE_OWN_ROLE`), có hiệu lực phân quyền ngay thao tác kế tiếp và ghi `AuditLog (CHANGE_ROLE)`.
- `AC-30.5`: Cấm gán vai trò `RESIDENT` cho nhân sự khi tạo mới hoặc đổi vai trò, và cấm đổi tài khoản `RESIDENT` sang vai trò nhân sự (`409 ROLE_TYPE_MISMATCH`, `D-12`).

#### US-31

##### Mô tả nhu cầu
Quản trị kỹ thuật (`ADMIN`) và hệ thống cần thiết lập kiểm soát truy cập theo đúng **5 vai trò độc lập** (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) ở cả tầng giao diện lẫn tầng API.

##### Tiêu chí nghiệm thu
- `AC-31.1`: `GET /api/v1/roles` (`ADMIN`) trả đủ 5 vai trò chuẩn; giao diện chỉ hiển thị menu và thao tác trong thẩm quyền vai trò theo Ma trận phân quyền; mọi nỗ lực truy cập API trái thẩm quyền trả `403 FORBIDDEN` kèm ghi `AuditLog (ACCESS_DENIED)` (`NFR-002`).
- `AC-31.2`: `ACCOUNTANT` có đầy đủ thẩm quyền truy cập và thực hiện chức năng tạo kỳ thu (cùng các chức năng tài chính/thu phí được phân quyền theo Ma trận phân quyền; bị chặn ở dữ liệu CCCD và nghiệp vụ cư trú nhạy cảm theo `NFR-011`).
- `AC-31.3`: `ACCOUNTANT` có thẩm quyền hủy giao dịch thu tiền sai và phiếu đóng góp quỹ tự nguyện sai; `ADMIN`, `BQT` và `TREASURER` bị chặn `403 FORBIDDEN` trên các endpoint hủy.

##### Ma trận phân quyền chuẩn 5 vai trò (`US-31`, `NFR-002`)
| Nhóm chức năng | `ADMIN` | `BQT` | `ACCOUNTANT` | `TREASURER` | `RESIDENT` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Đăng nhập, đăng xuất & Đổi mật khẩu (`US-28, US-29`) | Có | Có | Có | Có | Có |
| Tài khoản nhân sự, phân quyền 5 vai trò, Nhật ký, Sao lưu/Phục hồi (`US-30..32, US-45`) | Có | Không | Không | Không | Không |
| Hồ sơ căn hộ, hộ, nhân khẩu, Import Excel (`US-01..06, US-33`) | Không | Có | Chỉ xem phục vụ tính phí (không CCCD) | Không | Xem của hộ mình |
| Biến động, tạm trú/tạm vắng, cảnh báo, lịch sử, Báo cáo Công an (`US-07..11, US-33`) | Không | Có | Không | Không | Xem của hộ mình |
| Duyệt đề nghị sửa/bổ sung thông tin cư dân (`US-34`) | Không | Duyệt / Từ chối | Không | Không | Gửi & xem của hộ mình |
| Danh mục khoản thu, đơn giá, chu kỳ (`US-12..15`) | Không | Chỉ xem | Có | Không | Không |
| Chính sách miễn giảm phí (`US-16`) | Không | Duyệt / Thu hồi / Xem | Lập đề xuất / Xem | Không | Không |
| Tạo & đóng kỳ thu, tính phí, in giấy báo (`US-17, US-35, US-37, US-47`) | Không | Chỉ xem | Có | Không | Xem giấy báo hộ mình |
| Quản lý phương tiện theo hộ (`US-36, US-33`) | Không | Có | Chỉ xem | Không | Xem của hộ mình |
| Biểu giá, chỉ số tiện ích & đối soát nhà cung cấp (`US-38, US-39, US-35`) | Không | Chỉ xem báo cáo | Có | Không | Xem chỉ số hộ mình |
| Tra cứu nhanh quầy thu tiền (`US-18`) | Không | Không | Có khi nhập CK | Có | Không |
| Tìm kiếm tổng hợp Omnibox (`US-23`, `NFR-011`) | Không | Đầy đủ (tên, CCCD, mã căn hộ, khoản thu) | Mã căn hộ, tên chủ hộ, tên khoản thu (không CCCD) | Không | Không |
| Ghi nhận nộp tiền, in/tải biên lai (`US-19, US-20, US-35, US-39`) | Không | Không | Ghi CK, xem & in | Thu quầy & in | Xem & tải hộ mình |
| Hủy giao dịch thu tiền sai (`US-22`) | Không | Không | Có | Không | Không |
| Đợt vận động quỹ & quyết toán (`US-40, US-42`) | Không | Chỉ xem tổng hợp | Có | Chỉ xem đợt mở | Xem đợt mở & tổng hợp công khai |
| Đóng góp quỹ tự nguyện & hủy phiếu sai (`US-41`) | Không | Không | Ghi CK, xem, in & hủy | Thu quầy & in (không hủy) | Xem & tải phiếu hộ mình |
| Công nợ, báo cáo tổng thu & xuất Excel/PDF (`US-21, US-24..26, US-35`) | Không | Có | Có | Không | Xem công nợ hộ mình |
| Thống kê cơ cấu nhân khẩu (`US-27`) | Không | Có | Không | Không | Không |
| Trang chủ điều hành (`US-43, US-09`) | Không | Chỉ số tài chính + cảnh báo cư trú | Chỉ số tài chính | Không | Không |

### Đặc tả Use Case

#### UC-28

##### Tác nhân
Người dùng thuộc 5 vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).

##### Luồng xử lý chính
1. Người dùng nhập `username` và `password` trên màn hình Đăng nhập.
2. Client gọi `POST /api/v1/auth/login`.
3. Backend xác minh trạng thái hoạt động, ngưỡng khóa tạm và băm `bcrypt`; nếu hợp lệ sẽ đặt lại `failed_login_count = 0`, cập nhật `last_login_at`, phát hành JWT `HS256` và trả `LoginResponse`.
4. Client lưu token, kiểm tra `must_change_password`: nếu `true` buộc mở hộp thoại đổi mật khẩu; nếu `false` chuyển vào màn hình mặc định theo vai trò (`/admin/users` cho `ADMIN`, `/dashboard` cho `BQT` và `ACCOUNTANT`, `/cashier` cho `TREASURER`, `/portal` cho `RESIDENT`).
5. Khi đăng xuất, client gọi `POST /api/v1/auth/logout`, Backend đưa token vào danh sách thu hồi, client xóa token cục bộ và quay về `/login`.

##### Ngoại lệ
- Sai thông tin xác thực $\rightarrow$ `401 INVALID_CREDENTIALS` (đạt 5 lần liên tiếp $\rightarrow$ `423 ACCOUNT_LOCKED` trong 15 phút).
- Tài khoản bị khóa bởi quản trị $\rightarrow$ `403 ADMIN_LOCKED`.

#### UC-29

##### Tác nhân
Người dùng đã đăng nhập (`must_change_password = True` hoặc `False`).

##### Luồng xử lý chính
1. Nếu `must_change_password = True`, hệ thống khóa vùng nội dung chính và hiển thị bắt buộc hộp thoại đổi mật khẩu; hoặc người dùng chủ động mở từ menu cá nhân.
2. Người dùng nhập mật khẩu hiện tại/tạm thời, mật khẩu mới và xác nhận.
3. Client gửi `POST /api/v1/auth/change-password`.
4. Backend kiểm tra `old_password`, từ chối trùng mật khẩu cũ, kiểm tra độ mạnh mật khẩu mới, cập nhật `password_hash`, đặt `must_change_password = False`, `password_changed_at = now()`, commit và trả `204`.
5. Client đồng bộ lại hồ sơ qua `GET /api/v1/auth/me` và mở khóa giao diện.

##### Ngoại lệ
- Sai mật khẩu cũ $\rightarrow$ `400 WRONG_OLD_PASSWORD`.
- Mật khẩu mới không đạt chuẩn tối thiểu `8` ký tự chữ và số $\rightarrow$ `400 VALIDATION_ERROR`.
- Mật khẩu mới trùng mật khẩu cũ $\rightarrow$ `400 SAME_AS_OLD_PASSWORD`.

#### UC-30 & UC-31

##### Tác nhân
Quản trị kỹ thuật (`ADMIN`).

##### Luồng xử lý chính
1. `ADMIN` mở trang Quản trị Tài khoản (`/admin/users`), tải danh sách phân trang (`GET /api/v1/users`) kèm bộ lọc `q`, `role`, `is_active` và danh mục 5 vai trò (`GET /api/v1/roles`).
2. Để tạo nhân sự mới: chọn một trong 4 vai trò nhân sự (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`), gửi `POST /api/v1/users` $\rightarrow$ hệ thống tạo user, ghi `AuditLog (CREATE_USER)` và trả `UserWithTempPassword` hiển thị một lần cho `ADMIN` bàn giao.
3. Để cập nhật/khóa/mở khóa/cấp lại mật khẩu: gửi `PATCH /api/v1/users/{userId}`, `POST /lock`, `/unlock` hoặc `/reset-password` $\rightarrow$ ghi `AuditLog` và thu hồi phiên ngay nếu khóa.
4. Để đổi vai trò: chọn vai trò nhân sự mới cho tài khoản khác mình và gửi `PUT /api/v1/users/{userId}/role` $\rightarrow$ kiểm tra hợp lệ nhóm vai trò, cập nhật `role_id` (quyền mới có hiệu lực ngay ở request kế tiếp qua truy vấn DB của middleware) và ghi `AuditLog (CHANGE_ROLE)`.

##### Ngoại lệ
- Trùng `username` $\rightarrow$ `409 DUPLICATE_USERNAME`; trùng `email` $\rightarrow$ `409 DUPLICATE_EMAIL`.
- Tự khóa chính mình $\rightarrow$ `409 CANNOT_LOCK_SELF`; tự đổi vai trò chính mình $\rightarrow$ `409 CANNOT_CHANGE_OWN_ROLE`.
- Trộn giữa 4 vai trò nhân sự và `RESIDENT` $\rightarrow$ `409 ROLE_TYPE_MISMATCH`.
- Không tìm thấy user $\rightarrow$ `404 NOT_FOUND`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Mo man hinh Login] --> B[Nhap username va password]
    B --> C[POST api v1 auth login]
    C --> D{Xac thuc hop le}
    D -- Sai 5 lan --> E[Khoa 15 phut 423 ACCOUNT_LOCKED]
    D -- Sai chua khoa hoac user ao --> F[401 INVALID_CREDENTIALS]
    D -- Tai khoan bi khoa --> G[403 ADMIN_LOCKED]
    D -- Hop le --> H[Luu JWT Token va thong tin User]
    H --> I{must_change_password la true}
    I -- Co --> J[Khoa giao dien chinh va bat buoc doi mat khau]
    J --> K[POST api v1 auth change-password]
    K --> L[GET api v1 auth me va dieu huong mac dinh theo 5 Role]
    I -- Khong --> L
```

### Dữ liệu xử lý
- **`roles`**: `id`, `code` (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `name`, `description`.
- **`users`**: `id`, `username` (`ux_users_username` không phân biệt hoa thường), `password_hash`, `full_name`, `email`, `phone`, `role_id` (FK `roles.id`), `household_id` (`ux_users_household` khi non-null), `is_active`, `must_change_password`, `failed_login_count`, `locked_until`, `last_login_at`, `password_changed_at`, `created_at`, `updated_at`.
- **`audit_logs`**: `CREATE_USER`, `UPDATE_USER`, `LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`, `CHANGE_ROLE`, `ACCESS_DENIED`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml):
- `POST /api/v1/auth/login` (`public`): `LoginRequest` $\rightarrow$ `200 OK` `LoginResponse`; `400`, `401`, `403`, `423`.
- `POST /api/v1/auth/logout` (`all` via token): `204 No Content`.
- `GET /api/v1/auth/me` (`all` via token): `200 OK` `User`.
- `POST /api/v1/auth/change-password` (`all` via token): `ChangePasswordRequest` $\rightarrow$ `204 No Content`; `400 WRONG_OLD_PASSWORD`, `SAME_AS_OLD_PASSWORD`, `VALIDATION_ERROR`.
- `GET /api/v1/roles` (`ADMIN`): `200 OK` `Role[]` (5 vai trò).
- `GET /api/v1/users` (`ADMIN`): Query `page`, `page_size`, `q`, `role`, `is_active` $\rightarrow$ `200 OK` `UserPage`.
- `POST /api/v1/users` (`ADMIN`): `UserCreate` $\rightarrow$ `201 Created` `UserWithTempPassword` (trả `User` + `temporary_password`); `409 DUPLICATE_USERNAME`, `DUPLICATE_EMAIL`, `ROLE_TYPE_MISMATCH`.
- `GET /api/v1/users/{userId}` (`ADMIN`): `200 OK` `User`; `404 NOT_FOUND`.
- `PATCH /api/v1/users/{userId}` (`ADMIN`): `UserUpdate` (`full_name`, `email`, `phone`, `is_active`) $\rightarrow$ `200 OK` `User`; `404 NOT_FOUND`, `409 DUPLICATE_EMAIL`, `CANNOT_LOCK_SELF`.
- `PUT /api/v1/users/{userId}/role` (`ADMIN`): `UserRoleUpdate` $\rightarrow$ `200 OK` `User`; `404 NOT_FOUND`, `409 CANNOT_CHANGE_OWN_ROLE`, `ROLE_TYPE_MISMATCH`.
- `POST /api/v1/users/{userId}/lock` (`ADMIN`): `200 OK` `User`; `404 NOT_FOUND`, `409 CANNOT_LOCK_SELF`.
- `POST /api/v1/users/{userId}/unlock` (`ADMIN`): `200 OK` `User`; `404 NOT_FOUND`.
- `POST /api/v1/users/{userId}/reset-password` (`ADMIN`): `200 OK` `TempPassword` (`temporary_password`); `404 NOT_FOUND`.

### Thiết kế giao diện
- **Trang Đăng nhập (`/login`)**: Nhập `username`, `password`, điều hướng mặc định theo 5 vai trò khi thành công (`/admin/users` cho `ADMIN`, `/dashboard` cho `BQT` & `ACCOUNTANT`, `/cashier` cho `TREASURER`, `/portal` cho `RESIDENT`), hiển thị thông báo lỗi chuẩn hóa cho `401 INVALID_CREDENTIALS` / `403 ADMIN_LOCKED` / `423 ACCOUNT_LOCKED` (không chứa nút đăng nhập mẫu).
- **Hộp thoại Đổi mật khẩu**: Hỗ trợ chế độ cưỡng chế không cho đóng khi `must_change_password = true`, đồng thời khóa khung điều hướng và thanh tìm kiếm cho tới khi hoàn tất (cho phép đăng xuất ra `/login`).
- **Khung điều hướng (`Sidebar`, `Header`, `RoleRoute`)**: Lọc toàn bộ mục menu và tuyến đường theo **5 vai trò chuẩn** (`ADMIN` chỉ thấy cụm Quản trị hệ thống; thanh tìm kiếm Omnibox `Header` chỉ hiển thị cho `BQT` và `ACCOUNTANT` theo `US-23` khi đã đổi mật khẩu lần đầu; nút Đăng xuất gọi `POST /auth/logout` và chuyển `/login`).
- **Trang Quản trị Tài khoản (`/admin/users`)**: Chỉ `ADMIN` truy cập; tìm kiếm, lọc theo vai trò/trạng thái (`PAGE_SIZE = 20`), tạo mới chỉ chọn 4 vai trò nhân sự và hiển thị mật khẩu tạm một lần, sửa thông tin, đổi vai trò (trong 4 vai trò nhân sự, ẩn/chặn với `RESIDENT` và chính mình), khóa/mở khóa và đặt lại mật khẩu.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-28.1..28.5`, `AC-29.1..29.3`, `AC-30.1..30.5`, `AC-31.1..31.3` qua unit/integration tests trên `pytest` và kiểm thử đối chiếu [openapi.yaml](../../openapi.yaml).
- Không có lỗi TypeScript/lint trên Frontend; không còn sai lệch vai trò giữa API, DB và giao diện.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.5

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình vai trò | Chưa có đặc tả cụm Tài khoản Phân quyền | Khởi tạo theo mô hình 4 vai trò (`ADMIN` kiêm `BQT`) | `US-28..31` |
| Xác thực & phiên | Chưa quy định khóa tạm và thu hồi phiên | Thêm khóa 5 lần sai, thu hồi token `/logout`, chặn tự khóa | `US-28`, `US-29`, `US-30` |
| `UserUpdate.is_active` | Lệch giữa code và tài liệu | Chưa đồng bộ hoàn chỉnh với `docs/openapi.yaml` | `US-30` |
| Mã lỗi & alias mật khẩu | Ghi `404 USER_NOT_FOUND` và alias `temp_password` | Còn độ lệch tên mã lỗi và trường mật khẩu tạm | `US-30` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình 5 vai trò | Gộp 4 vai trò (`ADMIN` kiêm `BQT`) | Tách 5 vai trò độc lập; `ADMIN` quản trị 4 vai trò nhân sự | `CR-DB-01`, `CR-BE-01`, `CR-FE-01` |
| Ma trận phân quyền | Chưa có bảng ma trận đầy đủ | Bổ sung bảng Ma trận phân quyền 5 vai trò (`US-31`, `NFR-002`) | `US-31`, `NFR-002` |
| Đánh số AC | Chưa đồng bộ toàn bộ nhóm `AC-28..31` | Sắp lại đúng số hiệu `AC-28.1..31.3` | `CR-BE-01` |
| Mã lỗi xác thực | Thiếu `ADMIN_LOCKED`, `SAME_AS_OLD_PASSWORD` | Bổ sung `403 ADMIN_LOCKED`, `400 SAME_AS_OLD_PASSWORD` | `CR-BE-01`, `CR-FE-01` |
| Chính sách mật khẩu | Chưa nêu rõ ràng buộc chữ và số | Tối thiểu `8` ký tự gồm cả chữ và số | `CR-BE-01`, `D-13` |
| Điều hướng mặc định | Chưa phủ đủ 5 vai trò | Định tuyến mặc định cho cả `ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` | `CR-FE-01` |
| Mã lỗi `404` | Ghi `USER_NOT_FOUND` | Chuẩn hóa về `NOT_FOUND` theo `docs/openapi.yaml` | `CR-BE-01` |
| `ROLE_TYPE_MISMATCH` | Chưa chặn trộn nhóm nhân sự và `RESIDENT` | Chặn gán chéo bằng `409 ROLE_TYPE_MISMATCH` | `CR-BE-01`, `D-12` |
| `DUPLICATE_EMAIL` | Chưa có mã lỗi trùng email | Bổ sung `409 DUPLICATE_EMAIL` khi tạo/sửa tài khoản | `CR-BE-01` |
| `temporary_password` | Còn dùng alias `temp_password` | Thống nhất tên trường `temporary_password` | `CR-BE-01`, `CR-FE-01` |
| `AuditLog (CREATE_USER)` | Bỏ trống ghi vết khi tạo tài khoản | Ghi `AuditLog (CREATE_USER)` không lộ mật khẩu | `CR-BE-01`, `AC-30.1` |
| Thu hồi phiên | Chưa thu hồi khi `lock`; chưa tách khỏi đổi vai trò | Thu hồi phiên khi `lock`; giữ phiên khi đổi vai trò (đọc DB mỗi request) | `CR-BE-01`, `AC-30.2`, `AC-30.4` |
| Omnibox `Header` | Quyền hiển thị chưa khớp `US-23` | Giới hạn hiển thị Omnibox cho `BQT` và `ACCOUNTANT` | `CR-FE-01`, `US-23` |
