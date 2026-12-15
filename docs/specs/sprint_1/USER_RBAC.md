# Đặc tả cụm Tài khoản Phân quyền

## Phiên bản hiện tại
v1.5

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Tài khoản Phân quyền (`US-28`, `US-29`, `US-30`, `US-31`) thuộc phạm vi Sprint 1 (`13/10/2026 - 30/10/2026` theo `Plan.pdf`; triển khai trên Git từ `03/11/2026` đến `27/11/2026` kèm cập nhật định tuyến tới `07/12/2026` và hệ thống hóa hồi cứu khớp mã nguồn hiện tại), cung cấp vòng đời danh tính người dùng hoàn chỉnh: xác thực phiên làm việc JWT, khóa tài khoản chống dò mật khẩu, quy trình bắt buộc đổi mật khẩu khi đăng nhập lần đầu, quản trị tài khoản nhân sự và kiểm soát phân quyền 4 vai trò chuẩn (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).

- `US-28`: Đăng nhập (`POST /api/v1/auth/login`), đăng xuất thu hồi token (`POST /api/v1/auth/logout`), lấy hồ sơ cá nhân (`GET /api/v1/auth/me`), khóa tạm tài khoản sau `5` lần sai mật khẩu, ngăn dò username và giữ phiên Frontend theo JWT thực tế.
- `US-29`: Đổi mật khẩu cá nhân (`POST /api/v1/auth/change-password`) với kiểm tra mật khẩu cũ và độ mạnh mật khẩu mới; cưỡng chế đổi mật khẩu khi `must_change_password = true` ở cả Backend middleware lẫn `AppShell` và `Header` Frontend.
- `US-30`: Quản trị danh sách tài khoản (`GET /api/v1/users`), tạo tài khoản nhân sự kèm mật khẩu tạm thời (`POST /api/v1/users`), xem và sửa thông tin (`GET/PATCH /api/v1/users/{userId:int}`), khóa/mở khóa (`lock`, `unlock`) và cấp lại mật khẩu (`reset-password`) kèm màn hình `/admin/users`.
- `US-31`: Truy xuất danh sách vai trò (`GET /api/v1/roles`) và thay đổi vai trò người dùng (`PUT /api/v1/users/{userId:int}/role`) với ràng buộc tách biệt nhân sự và cư dân, cấm tự đổi vai trò chính mình và ghi `audit_logs` khi thay đổi quyền.

### Kiến trúc áp dụng
- **Stateful Token Verification trên JWT Stateless**: Kết hợp chữ ký JWT `HS256` (`exp` 480 phút) với danh sách thu hồi trong bộ nhớ (`_REVOKED_TOKENS`) và truy vấn lại bản ghi `users` tại `get_current_user` để hiệu lực khóa tài khoản hoặc đổi vai trò (`AC-31.1`) được áp dụng tức thì ngay ở request tiếp theo.
- **Tách biệt nhóm vai trò Nhân sự và Cư dân**: Tạo người dùng qua `/api/v1/users` chỉ dành cho nhân sự (`ADMIN`, `ACCOUNTANT`, `TREASURER`) và cấm gắn `RESIDENT`; tài khoản `RESIDENT` được sinh tự động cùng hộ gia đình (`US-01`); thao tác đổi vai trò cấm chuyển chéo giữa nhân sự và cư dân.
- **Fail-Closed First-Login Gate**: Người dùng có `must_change_password = True` bị `require_roles` chặn khỏi toàn bộ endpoint nghiệp vụ với mã `403 PASSWORD_CHANGE_REQUIRED` (các endpoint `/auth/logout`, `/auth/me`, `/auth/change-password` dùng trực tiếp `get_current_user`); trên Frontend, `AppShell` không render `<Outlet />`, `ChangePasswordModal` khóa đóng modal và `Header` tắt tìm kiếm Omnibox cho tới khi đổi mật khẩu thành công.
- **Nhật ký kiểm toán và Tương thích ngược Schema**: Thao tác khóa/mở khóa, đặt lại mật khẩu và đổi vai trò đều ghi `audit_logs` (lưu ý `POST /api/v1/users` tạo nhân sự mới không ghi `AuditLog`); phản hồi cấp mật khẩu tạm (`UserWithTempPassword`, `TempPassword`) trả cả `temporary_password` và alias `temp_password`.

### Công nghệ áp dụng
- **Backend**: FastAPI (`routers/auth.py`, `routers/users.py`, `routers/roles.py`), Pydantic (`schemas/auth.py`, `schemas/user.py`), SQLAlchemy ORM (`Role`, `User`, `AuditLog`), PyJWT (`HS256`), `bcrypt`, `secrets` (sinh mật khẩu tạm thời an toàn).
- **Database**: Bảng `roles` (`code` duy nhất) và `users` (`ux_users_username` không phân biệt hoa thường trên `lower(username)`, khóa ngoại `role_id`, `ux_users_household` với `household_id`), bảng `audit_logs` lưu vết thao tác nhạy cảm.
- **Frontend**: `AuthContext.tsx`, `LoginPage.tsx`, `ChangePasswordModal.tsx`, `UsersManagementPage.tsx`, `AppShell.tsx`, `Header.tsx`, `ApiClient`.

### Danh sách User Story

#### US-28

##### Mô tả nhu cầu
Người dùng thuộc 4 vai trò cần đăng nhập an toàn vào hệ thống bằng tên đăng nhập và mật khẩu, giữ phiên đăng nhập ổn định qua làm mới trang, tự động khóa tạm khi bị dò sai mật khẩu nhiều lần và thu hồi token hợp lệ khi đăng xuất.

##### Tiêu chí nghiệm thu
- `POST /api/v1/auth/login` kiểm tra tên đăng nhập không phân biệt hoa thường/khoảng trắng đầu cuối theo chính sách chuẩn hóa và trả `LoginResponse` (`token`, `token_type: "Bearer"`, `expires_in`, `user`).
- Nhập sai mật khẩu tăng `failed_login_count`; đạt `MAX_FAILED_LOGIN_ATTEMPTS = 5` đặt `locked_until` tiến `ACCOUNT_LOCKOUT_MINUTES = 15` phút và trả HTTP `423 ACCOUNT_LOCKED`; sai thông tin khi chưa khóa hoặc sai username trả thống nhất HTTP `401 INVALID_CREDENTIALS` (không tiết lộ username có tồn tại hay số lần còn lại).
- Tài khoản bị quản trị khóa (`is_active = False`) trả HTTP `403 ACCOUNT_DISABLED`.
- `POST /api/v1/auth/logout` thu hồi token hiện tại vào blacklist và trả HTTP `204 No Content`; dùng lại token đó sẽ nhận `401 UNAUTHENTICATED`.
- Frontend không lưu dữ liệu người dùng giả lập làm nguồn xác thực mà khôi phục phiên qua `GET /api/v1/auth/me` khi khởi động `AuthContext`.

#### US-29

##### Mô tả nhu cầu
Người dùng được cấp mật khẩu tạm thời phải đổi mật khẩu mới ngay lần đăng nhập đầu tiên trước khi truy cập các chức năng nghiệp vụ, và mọi người dùng đều có thể tự đổi mật khẩu cá nhân sau đó.

##### Tiêu chí nghiệm thu
- `POST /api/v1/auth/change-password` bắt buộc gửi `old_password` và `new_password`; kiểm tra `old_password` bằng `verify_password` (sai trả `400 WRONG_OLD_PASSWORD`).
- Mật khẩu mới kiểm tra qua `validate_password_strength`: tối thiểu 8 ký tự, chứa ít nhất 1 chữ hoa, 1 chữ thường và 1 chữ số (vi phạm trả `400 VALIDATION_ERROR`).
- Cập nhật thành công đặt `must_change_password = False`, `password_changed_at = now()`, mật khẩu mới được băm bằng `bcrypt` và trả `204 No Content`.
- Tài khoản còn `must_change_password = True` bị middleware chặn với `403 PASSWORD_CHANGE_REQUIRED` khi gọi các endpoint ngoài cụm `/auth`.
- Giao diện `ChangePasswordModal` khi `must_change_password = true` tắt nút đóng/nền modal (`preventClose`), hiển thị ô nhập mật khẩu cũ/tạm thời và gọi `refreshUser()` ngay khi thành công; `AppShell` không mount `<Outlet />` và `Header` vô hiệu hóa tìm kiếm Omnibox cho tới khi hoàn tất.

#### US-30

##### Mô tả nhu cầu
Quản trị viên (`ADMIN`) cần quản lý tài khoản nhân sự trong ban quản trị: tìm kiếm, lọc theo vai trò/trạng thái, tạo mới kèm mật khẩu tạm thời, cập nhật thông tin liên hệ, khóa/mở khóa và cấp lại mật khẩu khi nhân sự quên mật khẩu.

##### Tiêu chí nghiệm thu
- Toàn bộ endpoint `/api/v1/users*` chỉ cho phép vai trò `ADMIN`.
- `GET /api/v1/users` hỗ trợ phân trang (`page`, `page_size`) và lọc phía server theo `q` (tìm theo `username`, `full_name`), `role` (mã vai trò) và `is_active`.
- `POST /api/v1/users` kiểm tra định dạng `username` (tối thiểu 3 ký tự `[a-zA-Z0-9_.-]`), email, chặn trùng username (`409 DUPLICATE_USERNAME` kể cả khi gọi đồng thời qua bắt `IntegrityError`), chặn tạo tài khoản gắn vai trò `RESIDENT` (`400 VALIDATION_ERROR`), sinh mật khẩu tạm ngẫu nhiên bằng `generate_secure_temporary_password`, đặt `must_change_password = True` và trả `201 Created` (`UserWithTempPassword`).
- `PATCH /api/v1/users/{userId:int}` cập nhật thông tin; nếu `is_active = False` áp dụng cho chính tài khoản đang đăng nhập phải chặn bằng `409 CANNOT_LOCK_SELF`; thay đổi trạng thái kích hoạt ghi `AuditLog` (`LOCK_USER` / `UNLOCK_USER`).
- `POST /api/v1/users/{userId:int}/lock`, `/unlock` và `/reset-password` ghi đầy đủ `AuditLog` (`LOCK_USER`, `UNLOCK_USER`, `RESET_PASSWORD`), trong đó `/lock` cấm tự khóa chính mình (`409 CANNOT_LOCK_SELF`) và `/reset-password` trả `TempPassword` (`must_change_password = True`).

#### US-31

##### Mô tả nhu cầu
Quản trị viên (`ADMIN`) cần xem danh mục vai trò hệ thống và điều chỉnh vai trò công tác cho tài khoản nhân sự với hiệu lực phân quyền ngay lập tức và đầy đủ vết kiểm toán.

##### Tiêu chí nghiệm thu
- `GET /api/v1/roles` trả về danh sách vai trò chuẩn hệ thống (`RoleResponse[]`) cho vai trò `ADMIN`.
- `PUT /api/v1/users/{userId:int}/role` chặn quản trị viên tự thay đổi vai trò của chính mình (`409 CANNOT_CHANGE_OWN_ROLE`).
- Kiểm tra vai trò đích tồn tại (`400 VALIDATION_ERROR`), tài khoản đích tồn tại (`404 NOT_FOUND`), chặn gán `RESIDENT` cho tài khoản nhân sự và chặn gán vai trò nhân sự cho tài khoản đang thuộc nhóm `RESIDENT` (`400 VALIDATION_ERROR`).
- Thay đổi vai trò được ghi nhận vào `audit_logs` (`action = "CHANGE_ROLE"`) và có hiệu lực kiểm soát quyền tức thì ở các HTTP request tiếp theo của tài khoản đó.

### Đặc tả Use Case

#### UC-28

##### Tác nhân
Người dùng (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`).

##### Luồng xử lý chính
1. Người dùng nhập `username` và `password` trên `/login` (`LoginPage`).
2. `AuthContext.login` gọi `POST /api/v1/auth/login` và lưu JWT token trả về qua `ApiClient.setToken`.
3. Backend đối chiếu tài khoản, kiểm tra `locked_until` và `is_active`, xác minh băm `bcrypt`; nếu hợp lệ sẽ reset `failed_login_count = 0`, `locked_until = None`, cập nhật `last_login_at`, phát hành token `HS256` và trả `LoginResponse`.
4. `AuthContext` lưu thông tin `user`; nếu `must_change_password = false` điều hướng tới `/dashboard`, ngược lại giữ trạng thái chờ đổi mật khẩu tại `AppShell`.
5. Khi người dùng bấm Đăng xuất, Frontend gọi `POST /api/v1/auth/logout`, Backend đưa JWT token vào tập thu hồi và trả `204`, Frontend xóa token và điều hướng về `/login`.

##### Ngoại lệ
- Sai tài khoản hoặc sai mật khẩu $\rightarrow$ tăng `failed_login_count` (nếu có tài khoản), đạt 5 lần thì khóa 15 phút và trả `423 ACCOUNT_LOCKED`; chưa đạt ngưỡng hoặc tài khoản không tồn tại trả đồng nhất `401 INVALID_CREDENTIALS`.
- Tài khoản đang `is_active = False` $\rightarrow$ trả `403 ACCOUNT_DISABLED`.

#### UC-29

##### Tác nhân
Người dùng đã đăng nhập (`must_change_password = True` hoặc `False`).

##### Luồng xử lý chính
1. Nếu `user.must_change_password = true`, `AppShell` hiển thị cưỡng chế `ChangePasswordModal` (ẩn toàn bộ nội dung `<Outlet />` và tắt tìm kiếm trên `Header`); hoặc người dùng tự mở modal đổi mật khẩu từ menu cá nhân.
2. Người dùng nhập mật khẩu hiện tại (hoặc mật khẩu tạm thời được cấp), mật khẩu mới và xác nhận mật khẩu mới.
3. Frontend kiểm tra khớp xác nhận và quy tắc độ mạnh sơ bộ, rồi gửi `POST /api/v1/auth/change-password`.
4. Backend xác minh `old_password`, kiểm tra `validate_password_strength(new_password)`, cập nhật `password_hash`, `must_change_password = False`, `password_changed_at = now()`, commit CSDL và trả `204`.
5. Frontend gọi `await refreshUser()` qua `GET /api/v1/auth/me` để gỡ trạng thái khóa lần đầu trên `AuthContext` và mở khóa toàn bộ giao diện theo vai trò.

##### Ngoại lệ
- Mật khẩu cũ không đúng $\rightarrow$ Backend trả `400 WRONG_OLD_PASSWORD`.
- Mật khẩu mới không đủ 8 ký tự hoặc thiếu chữ hoa/thường/số $\rightarrow$ trả `400 VALIDATION_ERROR`.

#### UC-30

##### Tác nhân
Quản trị viên (`ADMIN`).

##### Luồng xử lý chính
1. Quản trị viên mở `/admin/users` (`UsersManagementPage`), chọn bộ lọc vai trò, trạng thái hoặc nhập từ khóa tìm kiếm (debounce `300ms`).
2. Trang gọi `GET /api/v1/users` (`PAGE_SIZE = 20`) và `GET /api/v1/roles` nạp danh sách vai trò.
3. Khi tạo mới tài khoản nhân sự, quản trị viên điền `username`, `full_name`, `email`, `phone`, `role_id` (`ADMIN`, `ACCOUNTANT`, `TREASURER`); Backend sinh `temporary_password`, trả `201 Created`, modal hiển thị mật khẩu tạm một lần để bàn giao cho nhân sự.
4. Quản trị viên có thể mở modal Sửa thông tin (`PATCH /api/v1/users/{userId:int}`), Khóa/Mở khóa (`POST /users/{userId:int}/lock` hoặc `unlock`) hoặc Đặt lại mật khẩu (`POST /users/{userId:int}/reset-password` hiển thị mật khẩu tạm mới).

##### Ngoại lệ
- Trùng tên đăng nhập $\rightarrow$ trả `409 DUPLICATE_USERNAME`.
- Chọn vai trò `RESIDENT` khi tạo tài khoản ở `/api/v1/users` $\rightarrow$ trả `400 VALIDATION_ERROR`.
- Thao tác khóa lên chính tài khoản đang đăng nhập $\rightarrow$ UI chặn cảnh báo sớm; API trả `409 CANNOT_LOCK_SELF`.
- Tham số `{userId}` không phải số nguyên hoặc không tồn tại $\rightarrow$ trả `404` / `USER_NOT_FOUND`.

#### UC-31

##### Tác nhân
Quản trị viên (`ADMIN`).

##### Luồng xử lý chính
1. Tại bảng tài khoản trong `UsersManagementPage`, quản trị viên chọn thao tác Đổi vai trò trên một tài khoản nhân sự khác mình.
2. Modal hiển thị các vai trò hợp lệ lấy từ `GET /api/v1/roles`; quản trị viên chọn `role_id` mới và xác nhận.
3. Frontend gửi `PUT /api/v1/users/{userId:int}/role`.
4. Backend kiểm tra không tự đổi quyền chính mình, xác minh hợp lệ vai trò mới (không trộn nhân sự và cư dân), cập nhật `role_id`, ghi `AuditLog (action = "CHANGE_ROLE", old_value, new_value)`, commit CSDL và trả về `UserResponse`.

##### Ngoại lệ
- Tự đổi vai trò của chính mình $\rightarrow$ trả `409 CANNOT_CHANGE_OWN_ROLE`.
- Cố gắng đổi tài khoản nhân sự sang `RESIDENT` hoặc tài khoản `RESIDENT` sang nhân sự $\rightarrow$ trả `400 VALIDATION_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Mo man hinh Login] --> B[Nhap username va password]
    B --> C[POST api v1 auth login]
    C --> D{Xac thuc thanh cong}
    D -- Sai mat khau hoac username --> E{Dat 5 lan sai lien tiep}
    E -- Co --> F[Khoa 15 phut tra 423 ACCOUNT_LOCKED]
    E -- Chua hoac user ao --> G[Tra 401 INVALID_CREDENTIALS]
    D -- Tai khoan bi khoa --> H[Tra 403 ACCOUNT_DISABLED]
    D -- Hop le --> I[Luu JWT Token va UserContext]
    I --> J{must_change_password la true}
    J -- Co --> K[AppShell chan Outlet va khoa Omnibox]
    K --> L[Bat buoc submit ChangePasswordModal]
    L --> M[POST api v1 auth change-password]
    M --> N[refreshUser cap nhat must_change_password false]
    N --> O[Truy cap Dashboard theo RoleRoute]
    J -- Khong --> O
```

### Dữ liệu xử lý
- **`roles`**: `id` (`SmallInteger`), `code` (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), `name`, `description`.
- **`users`**: `id`, `username` (`String(100)`, unique case-insensitive `ux_users_username`), `password_hash`, `full_name`, `email`, `phone`, `role_id` (FK `roles.id`), `household_id` (index, unique với non-null qua `ux_users_household`), `is_active`, `must_change_password`, `failed_login_count`, `locked_until`, `last_login_at`, `password_changed_at`, `created_at`, `updated_at`.

### Hợp đồng API
Tuân thủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml) và [docs/API_CONTRACT.md](../../API_CONTRACT.md):
- `POST /api/v1/auth/login` (Công khai): Body `LoginRequest` $\rightarrow$ `200 OK` `LoginResponse`; lỗi `401 INVALID_CREDENTIALS`, `403 ACCOUNT_DISABLED`, `423 ACCOUNT_LOCKED`.
- `POST /api/v1/auth/logout` (Mọi vai trò đã đăng nhập qua `get_current_user`, hoạt động ngay cả khi `must_change_password = True`): Thu hồi token $\rightarrow$ `204 No Content`.
- `GET /api/v1/auth/me` (Mọi vai trò đã đăng nhập qua `get_current_user`): Trả `200 OK` `UserResponse`.
- `POST /api/v1/auth/change-password` (Mọi vai trò đã đăng nhập qua `get_current_user`): Body `ChangePasswordRequest` $\rightarrow$ `204 No Content`; lỗi `400 WRONG_OLD_PASSWORD`, `400 VALIDATION_ERROR`.
- `GET /api/v1/roles` (`ADMIN`): Trả `200 OK` `List[RoleResponse]`.
- `GET /api/v1/users` (`ADMIN`): Query `page`, `page_size`, `q`, `role`, `is_active` $\rightarrow$ `200 OK` `UserPage`.
- `POST /api/v1/users` (`ADMIN`): Body `UserCreate` $\rightarrow$ `201 Created` `UserWithTempPassword` (chứa `temporary_password` và alias `temp_password`); lỗi `409 DUPLICATE_USERNAME`, `400 VALIDATION_ERROR`.
- `GET /api/v1/users/{userId:int}` (`ADMIN`): Trả `200 OK` `UserResponse`; lỗi `404 USER_NOT_FOUND`.
- `PATCH /api/v1/users/{userId:int}` (`ADMIN`): Body `UserUpdate` $\rightarrow$ `200 OK` `UserResponse`; lỗi `404 USER_NOT_FOUND`, `409 CANNOT_LOCK_SELF`.
- `PUT /api/v1/users/{userId:int}/role` (`ADMIN`): Body `UserRoleUpdate` $\rightarrow$ `200 OK` `UserResponse`; lỗi `409 CANNOT_CHANGE_OWN_ROLE`, `404 NOT_FOUND`, `400 VALIDATION_ERROR`.
- `POST /api/v1/users/{userId:int}/lock`, `/unlock`, `/reset-password` (`ADMIN`): Trả `200 OK` `UserResponse` (hoặc `TempPassword` với `temporary_password` và alias `temp_password`); lỗi `404 USER_NOT_FOUND`, `409 CANNOT_LOCK_SELF` (với `/lock`).

**Ghi chú độ lệch Hợp đồng API (`docs/openapi.yaml` / `docs/API_CONTRACT.md`)**:
- `PATCH /api/v1/users/{userId}`: Mã nguồn (`schemas/user.py` `UserUpdate` và `routers/users.py`) nhận thêm `is_active`, chặn tự khóa `409 CANNOT_LOCK_SELF` và ghi `AuditLog` để khắc phục `BUG_BE_US_30_SELF_LOCK_PATCH_03`, trong khi `docs/openapi.yaml` chưa bổ sung `is_active` và mã `409 CANNOT_LOCK_SELF` cho endpoint này.
- Mã lỗi `404`: `users.py` trả `USER_NOT_FOUND` tại `get_user`, `update_user`, `lock_user`, `unlock_user`, `reset_user_password` và trả `NOT_FOUND` tại `set_user_role`, trong khi `docs/openapi.yaml` và `docs/API_CONTRACT.md` chuẩn hóa chung mã `NOT_FOUND`.

### Thiết kế giao diện
- **Trang Đăng nhập (`/login` — `LoginPage.tsx`)**: Form nhập `username`, `password`, hiển thị lỗi phản hồi từ API (`401`, `403`, `423`), không còn nút chọn nhanh tài khoản demo.
- **Hộp thoại Đổi mật khẩu (`ChangePasswordModal.tsx`)**: Tái sử dụng cả cho lần đăng nhập đầu (`preventClose={true}`) và người dùng tự đổi mật khẩu trên thanh `Header`, yêu cầu mật khẩu hiện tại/tạm thời và gọi `refreshUser()` sau khi thành công.
- **Khung điều hướng (`AppShell.tsx`, `Header.tsx`, `Sidebar.tsx`)**: Chặn render `<Outlet />` và vô hiệu hóa tìm kiếm Omnibox (`canSearch = !user?.must_change_password && ...`) khi người dùng còn `must_change_password = true`; `App.tsx` lọc route bằng `RoleRoute`.
- **Trang Quản trị Tài khoản (`/admin/users` — `UsersManagementPage.tsx`)**: Quyền `['ADMIN']`, thanh tìm kiếm debounce `300ms`, bộ lọc `role` và `is_active`, phân trang `PAGE_SIZE = 20`, các modal Tạo tài khoản + Hiển thị mật khẩu tạm (`UserWithTempPassword` / `TempPassword`), Sửa thông tin và Đổi vai trò, cùng thao tác Khóa/Mở khóa và Đặt lại mật khẩu bảo vệ tài khoản đang đăng nhập (`isSelf`).

### Tiêu chuẩn hoàn thành
- 100% tiêu chí `AC-28.x`, `AC-29.x`, `AC-30.x`, `AC-31.x` vượt qua kiểm thử tại `test_us28_auth.py`, `test_us29_change_password.py`, `test_us30_users.py`, `test_us31_role_management.py` và `test_advanced_testing_sprint1.py`.
- Không cho phép tự khóa hoặc tự đổi vai trò chính mình; mọi hành động quản trị nhạy cảm đều có bản ghi `audit_logs`.
- Frontend vượt qua `npx tsc --noEmit` và tuân thủ luồng JWT/RBAC thật với Backend.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả và thiết kế triển khai cho phân hệ Đăng nhập, Đổi mật khẩu, Quản lý tài khoản và Vai trò (`US-28`, `US-29`, `US-30`, `US-31`).

#### Nội dung mới
- Thiết lập đặc tả và cấu trúc Backend đồng bộ cho 4 User Story `US-28`, `US-29`, `US-30`, `US-31` (`routers/auth.py`, `routers/users.py`, `routers/roles.py`, `schemas/auth.py`, `schemas/user.py`).
- Định nghĩa các luồng xác thực JWT, khóa tạm sau 5 lần đăng nhập sai, đổi mật khẩu cá nhân đáp ứng độ mạnh mật khẩu, quản trị tài khoản nhân sự kèm mật khẩu tạm thời và phân quyền 4 vai trò chuẩn (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) có ghi vết `AuditLog`.

### v1.1

#### Nội dung cũ
- Middleware RBAC chưa chặn tài khoản còn `must_change_password = True` khi gọi các endpoint quản trị.
- Đường dẫn `/api/v1/users/{userId}` chưa gắn bộ chuyển đổi kiểu `:int`.

#### Nội dung mới
- Xử lý `BUG_BE_US_31_PASSWORD_GUARD_01`: cưỡng chế trả `403 PASSWORD_CHANGE_REQUIRED` trong `core/rbac_middleware.py` đối với các endpoint nghiệp vụ ngoài cụm `/auth`.
- Xử lý `BUG_BE_US_30_INT_PATH_02`: gắn path converter `{userId:int}` cho các route quản trị tài khoản trên `routers/users.py`.

### v1.2

#### Nội dung cũ
- Giao diện xác thực và quản trị tài khoản mới dừng ở bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu, chưa khôi phục phiên qua máy chủ khi tải lại trang và chưa gắn đầy đủ luồng API `/auth`, `/users`, `/roles`.

#### Nội dung mới
- Khởi tạo `LoginPage`, `ChangePasswordModal` và `UsersManagementPage` từ bản phác thảo giao diện cục bộ dùng dữ liệu mẫu ban đầu chuyển sang kết nối API Backend thực tế thông qua `ApiClient`.
- Xử lý `BUG_FE_US_28_AUTH_SESSION_01`: chuẩn hóa luồng `AuthContext` khôi phục phiên người dùng qua `GET /api/v1/auth/me` và thống nhất phạm vi thành phần giao diện thuộc Sprint 1.

### v1.3

#### Nội dung cũ
- `POST /api/v1/auth/login` trả thông điệp kèm số lần thử còn lại cho username tồn tại (`"Bạn còn X lần thử"`), gây nguy cơ dò quét danh sách tài khoản.
- Modal đổi mật khẩu lần đầu cho phép đóng tự do, ẩn ô nhập mật khẩu cũ và thiếu `refreshUser()`; tuyến `/admin/users` thiếu lớp `RoleRoute`.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_ENUMERATION_02`: thống nhất thông điệp `401 INVALID_CREDENTIALS` tại `POST /api/v1/auth/login` để ngăn dò quét username.
- Xử lý `BUG_FE_US_29_FIRST_LOGIN_03` và `BUG_FE_US_01_RBAC_DECIMAL_04`: khóa nút đóng modal (`preventClose`) khi đăng nhập lần đầu, hiển thị ô mật khẩu cũ/tạm thời, bổ sung `refreshUser()` và bảo vệ `/admin/users` bằng `RoleRoute(['ADMIN'])`.

### v1.4

#### Nội dung cũ
- Token sau `POST /api/v1/auth/logout` vẫn sử dụng tiếp được do chưa có cơ chế thu hồi.
- `PATCH /api/v1/users/{userId:int}` cho phép `ADMIN` gửi `is_active: false` tự khóa chính mình và `create_user` chưa bắt `IntegrityError` khi tạo trùng đồng thời.

#### Nội dung mới
- Xử lý `BUG_BE_US_28_TOKEN_REVOKE_01`: bổ sung danh sách thu hồi JWT trong `core/security.py` để vô hiệu hóa token ngay sau khi đăng xuất.
- Xử lý `BUG_BE_US_30_SELF_LOCK_PATCH_03`: chặn `409 CANNOT_LOCK_SELF` ngay trong `PATCH /api/v1/users/{userId:int}`, bổ sung `AuditLog` khi khóa/mở khóa qua `PATCH` và bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_USERNAME` trong `create_user`.

### v1.5

#### Nội dung cũ
- `AppShell` vẫn mount `<Outlet />` và `Header` vẫn bật tìm kiếm nhanh Omnibox khi `must_change_password = true`, làm phát sinh lỗi `403`.
- Màn hình `UsersManagementPage` thiếu bộ lọc tìm kiếm theo vai trò và trạng thái kích hoạt ở phía server.

#### Nội dung mới
- Nâng cấp bộ lọc `q`, `role`, `is_active` phía server và phân trang `PAGE_SIZE = 20` trên `UsersManagementPage`.
- Xử lý `BUG_FE_US_29_BACKGROUND_QUERIES_01`: chặn render `<Outlet />` trong `AppShell` và vô hiệu hóa tìm kiếm nhanh Omnibox trên `Header` khi `must_change_password = true`.
- Mở rộng định tuyến `App.tsx` / `Sidebar.tsx` cho đầy đủ các vai trò (đồng bộ qua Sprint 3), kèm rà soát đối chiếu đặc tả với `docs/openapi.yaml`, CSDL và kết quả kiểm thử liên thông trước nghiệm thu Sprint 1.
