# Sprint 1 Backlog

## Phiên bản hiện tại
v1.1

## Nội dung

### Phân đoạn Sprint
- **Giai đoạn theo kế hoạch tổng thể**: Sprint 1 (`13/10/2026 - 30/10/2026`, `2,5 tuần`) theo đúng phân bổ 4 Sprint trong [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).
- **Quy mô cam kết**: `12 User Story – 40 Story Points` (`US-44`, `US-45`, `US-46`, `US-28`, `US-29`, `US-30`, `US-31`, `US-01`, `US-02`, `US-03`, `US-12`, `US-13`).
- **Quy trình thực thi lai Waterfall–Agile**: Trong Sprint 1 thực hiện đầy đủ các pha Đặc tả tính năng, Thiết kế chi tiết Backend/Frontend tách biệt, Lập trình, Kiểm thử/Báo cáo lỗi (6 đợt khắc phục) và Cập nhật tài liệu trước khi chuyển sang Sprint 2.

### Mục tiêu Sprint
Xây dựng hoàn chỉnh hạ tầng bảo mật nền tảng, khung REST API `/api/v1` chuẩn hóa kèm giao dịch CSDL ACID, cơ chế sao lưu dữ liệu, phân hệ định danh & phân quyền 4 vai trò (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`), phân hệ quản lý căn hộ/hộ gia đình/chuyển nhượng và danh mục khoản thu bắt buộc làm nền tảng cho các phân hệ nghiệp vụ Sprint 2–4.

### Cổng nghiệm thu
- Hoàn thành 100% tiêu chí nghiệm thu của 12 User Story thuộc 4 cụm tính năng trong Sprint 1 (`AUTH_SECURITY`, `USER_RBAC`, `APARTMENTS_HOUSEHOLDS`, `FEE_CATALOG`).
- Bộ kiểm thử tự động Backend Sprint 1 (`12` suite: `1.187` ca) và kiểm tra lệch hợp đồng OpenAPI (`test_contract_drift.py`: `2` ca) chạy trên SQLite `:memory:` đạt tỷ lệ pass 100%; kiểm tra đặc thù PostgreSQL (`pg_dump`, `INET`, `EXCLUDE USING gist '[)'`, `IDENTITY`) đã nghiệm thu trên PostgreSQL 16 (`compose.yaml`).
- Kiểm tra kiểu tĩnh TypeScript Frontend (`npx tsc --noEmit`) trả mã thoát `0` và `oxlint` (`npm run lint`) đạt `0` lỗi (`43 warnings`).
- Khắc phục xong toàn bộ lỗi phát hiện qua 6 đợt kiểm thử (`BUG_SPRINT_1_ROUND_1..6`); không sử dụng xóa cứng dữ liệu nghiệp vụ và đảm bảo `audit_logs` bất biến.

### Danh sách hạng mục

#### S1-TSK-01

##### User Story liên quan
`US-44`, `US-46`

##### Vai trò thực hiện
Backend Developer, Database Specialist

##### Đầu ra cần đạt
Thiết lập khung ứng dụng FastAPI (`/api/v1`), chuẩn hóa schema lỗi `Error`/`ErrorDetail` và phân trang `PageMeta`, vòng đời session CSDL ACID (`get_db`, `get_db_context`), tự động nạp `.env`, cấu hình `compose.yaml` (`postgres:16` do Database Specialist phụ trách) và hạ tầng bảo mật `bcrypt`, JWT `HS256`, `require_roles`, `check_household_access` (chống IDOR trả `404`), `audit_logs` bất biến kiểu `INET` cùng `sanitize_ip_address` và danh sách thu hồi JWT.

##### Trạng thái thực hiện
Hoàn thành (các commit `30739fb`, `a20c32e`, `9c99cb3`, `5fd8b3c`, `5a9ce51`).

#### S1-TSK-02

##### User Story liên quan
`US-45`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện endpoints `POST /api/v1/system/backups` (`202 Accepted`), `GET /api/v1/system/backups`, service chạy nền `BackgroundTasks` gọi `pg_dump` xuất tệp `.dump` và màn hình `/admin/backups` (`SystemBackupPage.tsx`) phân trang `PAGE_SIZE = 20` hiển thị đúng `total` và badge 4 trạng thái.

##### Trạng thái thực hiện
Hoàn thành (các commit `82f34f9`, `0486ac6`, `5fd8b3c`, `53bfd3f`, `c0632f1`, `5b5cbe7`, `8746ca4`, `8884b88`).

#### S1-TSK-03

##### User Story liên quan
`US-28`, `US-29`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API `/api/v1/auth/{login, logout, me, change-password}` (khóa `5` lần sai `15` phút trả `423 ACCOUNT_LOCKED`, thống nhất lỗi `401 INVALID_CREDENTIALS` chống dò quét username, thu hồi token khi `logout`, kiểm tra độ mạnh mật khẩu `8` ký tự); hoàn thiện `AuthContext`, `LoginPage`, `ChangePasswordModal` (`preventClose`, gọi `refreshUser()`), chặn `<Outlet />` trên `AppShell` và vô hiệu hóa tìm kiếm Omnibox trên `Header` khi `must_change_password = true`.

##### Trạng thái thực hiện
Hoàn thành (các commit `1a8a958`, `820b371`, `eac402f`, `c0632f1`, `d3f8025`, `3e1d878`, `d81b49a`, `5a9ce51`, `5b5cbe7`, `d8388a6`).

#### S1-TSK-04

##### User Story liên quan
`US-30`, `US-31`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API `/api/v1/roles` và `/api/v1/users*` (converter `:int`, cấp mật khẩu tạm thời, cấm tạo `RESIDENT` trực tiếp, cấm tự khóa/tự đổi vai trò chính mình, hiệu lực đổi quyền tức thì trên CSDL, chặn người dùng chưa đổi mật khẩu bằng `403 PASSWORD_CHANGE_REQUIRED`, ghi `AuditLog`) và màn hình `/admin/users` (`UsersManagementPage.tsx`, lọc `q`, `role`, `is_active`, phân trang `PAGE_SIZE = 20`) được bảo vệ bởi `RoleRoute`.

##### Trạng thái thực hiện
Hoàn thành (các commit `62974de`, `e2d7272`, `ee293e2`, `a20c32e`, `c0632f1`, `92394d6`, `d81b49a`, `5a9ce51`, `8746ca4`, `0971acd`, `2ce5c37`).

#### S1-TSK-05

##### User Story liên quan
`US-01`, `US-02`, `US-03`

##### Vai trò thực hiện
Backend Developer, Frontend Developer, Database Specialist

##### Đầu ra cần đạt
Hoàn thiện API `/api/v1/apartments*` và `/api/v1/households*` tách biệt `apartments` với `households`, sinh tài khoản `RESIDENT` khi tạo hộ (không gán cứng `Role(id=4)`), kiểm tra công nợ đúng trạng thái `PARTIAL` trước khi đổi chủ hộ/ngừng hộ/chuyển nhượng, cập nhật exclusion constraint `daterange(start_date, end_date, '[)')` hỗ trợ chuyển nhượng cùng ngày, bắt `IntegrityError` trả `409`, và hoàn thiện `/apartments` (`ApartmentsPage.tsx`) với số thập phân `area_m2`, lọc tầng cho `ACCOUNTANT`, bóc tách tiền tố Omnibox và reset form.

##### Trạng thái thực hiện
Hoàn thành (các commit `b88bfc0`, `2a63338`, `109e76e`, `469561d`, `60239d4`, `0d63ef0`, `d81b49a`, `f88ab52`, `908061d`, `8746ca4`, `704945d`, `40cc6e5`).

#### S1-TSK-06

##### User Story liên quan
`US-12`, `US-13`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API `/api/v1/fee-types*` (converter `:int`, ngừng áp dụng `INACTIVE` không xóa cứng, kiểm tra tồn tại `provider_id`, bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_FEE_CODE`, hỗ trợ gỡ liên kết `provider_id: null` qua `model_fields_set` đồng bộ `openapi.yaml` `nullable: true`) và màn hình `/fee-catalog` (`FeeCatalogPage.tsx`, `PAGE_SIZE = 50`, chỉ hiển thị `activeProviders`, reset form tạo mới).

##### Trạng thái thực hiện
Hoàn thành (các commit `cfeabdc`, `bd07a37`, `a20c32e`, `2902803`, `0e583a4`, `e9be116`, `67dd10f`, `1f5b297`, `1b5328e`, `3b951db`, `ad9f935`).

#### S1-TSK-07

##### User Story liên quan
`US-44`, `US-45`, `US-46`, `US-28`, `US-29`, `US-30`, `US-31`, `US-01`, `US-02`, `US-03`, `US-12`, `US-13`

##### Vai trò thực hiện
QA Agent, Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Xây dựng 12 bộ kiểm thử Backend (`1.187` ca kiểm thử cho Sprint 1), kiểm tra hợp đồng OpenAPI (`test_contract_drift.py`), kiểm tra kiểu tĩnh (`npx tsc --noEmit`) và lint (`oxlint`) Frontend, lập báo cáo 6 đợt lỗi (`BUG_SPRINT_1_ROUND_1..6.md`) và tổng hợp báo cáo kiểm thử `TEST_SPRINT_1.md`.

##### Trạng thái thực hiện
Hoàn thành (các commit `0b09565` cùng toàn bộ test trong các commit US và 6 đợt sửa lỗi).

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có Sprint 1 Backlog theo mẫu chuẩn tách riêng từng Sprint.

#### Nội dung mới
Khởi tạo Sprint 1 Backlog bám sát 100% danh sách `12 US – 40 SP` của Sprint 1 (`13/10/2026 - 30/10/2026`) từ [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).

### v1.1

#### Nội dung cũ
Các hạng mục công việc chưa phản ánh đầy đủ vết sửa lỗi qua 6 đợt tích hợp PostgreSQL, Frontend và cập nhật liên cụm Sprint 2–3 trên `fee_types` / `App.tsx`.

#### Nội dung mới
Cập nhật trạng thái hoàn thành thực tế cho toàn bộ `S1-TSK-01..S1-TSK-07` kèm liên kết tới 6 đợt báo cáo lỗi và kết quả nghiệm thu cuối cùng.
