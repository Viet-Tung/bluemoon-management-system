# Đặc tả cụm Căn hộ & Hộ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer, Database & API Contract Specialist

### Phạm vi tính năng
Cụm tính năng Căn hộ & Hộ (`US-01`, `US-02`, `US-03`) thuộc Sprint 1 (`13/10/2026 - 30/10/2026`), hiện thực hóa nguyên tắc tách biệt bất động sản vật lý (`apartments`) với hộ cư trú (`households`), cấp tài khoản Cư dân đại diện (`D-12`) và quản lý toàn bộ vòng đời Hộ, đổi chủ hộ, chuyển nhượng căn hộ và ngừng quản lý hộ trong giao dịch ACID.

- `US-01`: Khai báo, tìm kiếm, cập nhật căn hộ (`apartments` kèm `address` bắt buộc); khai báo Hộ mới (`households`), gán cư trú (`apartment_occupancies`), tạo chủ hộ (`residents`) và cấp tài khoản `RESIDENT` kèm mật khẩu tạm thời (`D-12`) trong một giao dịch ACID.
- `US-02`: Cập nhật thông tin liên hệ hộ (`PATCH /api/v1/households/{id}`), đổi chủ hộ nội bộ (`PUT /api/v1/households/{id}/head` — giữ nguyên công nợ & Số dư có, cập nhật đại diện tài khoản `RESIDENT`, nhắc rà soát quan hệ các nhân khẩu còn lại), và **chuyển nhượng căn hộ nguyên tử 1 bước** (`POST /api/v1/households/{id}/transfer`, `AC-02.3`, `AC-02.4` — đóng đồng bộ các thực thể liên kết kể cả `utility_subscriptions`).
- `US-03`: Ngừng quản lý Hộ không xóa dữ liệu (`POST /api/v1/households/{id}/deactivate`, `AC-03.1..03.3` kèm cảnh báo/xác nhận công nợ & Số dư có), đóng đồng bộ các thực thể liên kết kể cả gói cước tiện ích `utility_subscriptions` trong khi bảo toàn toàn bộ lịch sử thu phí & cư trú.

*(Các biên hoãn sang `v1.1` gồm hoàn trả Số dư có về `0`, chủ hộ `1` nhân khẩu rời/qua đời trực tiếp và gộp nợ `UtilityBill` được quản lý tập trung tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md) — `TD-01`, `TD-02`, `TD-04` để tránh siêu đặc tả trong tài liệu Sprint).*

### Kiến trúc áp dụng
- **Phân tách Căn hộ và Hộ (`T-01..T-03`)**: Bảng `apartments` lưu thuộc tính vật lý cố định (`code`, `address`, `floor`, `area_m2`, `status`); bảng `households` lưu hồ sơ Hộ độc lập; lịch sử cư trú theo giai đoạn lưu trong `apartment_occupancies` với khoảng nửa mở `[)` trên PostgreSQL cho phép chuyển nhượng trong cùng một ngày.
- **Tách bạch Vai trò `BQT` vs `ACCOUNTANT` (SoD & `NFR-011`)**: Mọi thao tác ghi (`POST`, `PATCH`, `PUT`, `deactivate`, `transfer`) chỉ thuộc thẩm quyền **`BQT`**; **`ACCOUNTANT`** chỉ có quyền xem (`GET /apartments*`, `GET /households*`, `GET /households/{id}/credit`) phục vụ tính phí (không truy cập CCCD/dữ liệu nhân khẩu cá nhân theo `NFR-011`); `TREASURER` xem Số dư có qua `GET /households/{id}/credit`; `ADMIN` và `RESIDENT` bị chặn `403 FORBIDDEN` tại cụm `/apartments`, `/households` (`RESIDENT` sử dụng `/portal/*`).
- **Chuyển nhượng nguyên tử 1 bước & Đóng gói liên đới**: Khi chuyển nhượng (`transfer`) hoặc ngừng quản lý hộ (`deactivate`), hệ thống thực hiện trọn vẹn trong một transaction ACID: đóng hồ sơ hộ cũ, nhân khẩu, tài khoản `RESIDENT`, xe (`vehicles`), **gói cước tiện ích (`utility_subscriptions`)**, miễn giảm (`fee_exemptions` $\rightarrow$ `REVOKED`) và đề nghị đang mở (`profile_change_requests` $\rightarrow$ `REJECTED`), bảo toàn toàn bộ lịch sử thu phí & cư trú.
- **No Hard Delete & Audit Trail**: Không xóa vật lý căn hộ hay Hộ; mọi thao tác biến động đều ghi `audit_logs`.

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, Pydantic, SQLAlchemy ORM (`Apartment`, `Household`, `ApartmentOccupancy`, `Resident`, `User`, `Vehicle`, `UtilitySubscription`, `FeeExemption`, `ProfileChangeRequest`, `AuditLog`).
- **Database**: PostgreSQL 15+ (`EXCLUDE USING gist (apartment_id WITH =, daterange(start_date, end_date, '[)') WITH &&)`, partial unique index `ux_occupancy_household_current`).
- **Frontend**: React, TypeScript, màn hình `/apartments` (`ApartmentsPage`) phân quyền theo `BQT` (đọc/ghi) và `ACCOUNTANT` (chỉ xem).

### Danh sách User Story

#### US-01

##### Mô tả nhu cầu
Ban quản trị (`BQT`) cần tạo và quản lý hồ sơ Căn hộ và Hộ tách biệt, đồng thời tự động cấp tài khoản Cổng cư dân đại diện cho mỗi Hộ để tập trung dữ liệu thay cho các tệp Excel rời rạc.

##### Tiêu chí nghiệm thu
- `AC-01.1`: Lưu tách biệt `apartments` và `households` (`T-01..T-03`, `D-06`); `POST /api/v1/apartments` (`BQT`) tạo căn hộ kèm `address` bắt buộc, `floor >= 0`, `area_m2 > 0`; `POST /api/v1/households` (`BQT`) tạo Hộ kèm chủ hộ (`is_head = True`, `relationship_to_head = "CHỦ HỘ"`), mở `apartment_occupancies`, tự động sinh tài khoản `RESIDENT` kèm mật khẩu tạm bắt buộc đổi ở lần đăng nhập đầu tiên (`D-12`) và trả `201 Created` (`HouseholdCreated` kèm `resident_account`).
- `AC-01.2`: Từ chối và thông báo lỗi khi Mã căn hộ đã tồn tại (`409 DUPLICATE_APARTMENT_CODE`, thông báo `"Căn hộ đã tồn tại"`); `PATCH /apartments/{id}` chặn vô hiệu hóa căn hộ đang có hộ cư trú (`409 APARTMENT_OCCUPIED`).
- `AC-01.3`: Bắt buộc nhập đủ các trường quy định (`code`, `address`, `floor`, `area_m2` ở Căn hộ; `household_code`, `apartment_id`, `contact_phone`, thông tin `head` gồm `full_name`, `date_of_birth`, `gender`, `permanent_address`, `cccd` hoặc `no_cccd_reason` theo `D-08` ở Hộ — bỏ trống/sai báo lỗi ngay tại trường bị thiếu trên UI và trả `400 VALIDATION_ERROR`). Kiểm tra căn hộ đang `ACTIVE` và chưa có hộ ở (`409 APARTMENT_OCCUPIED`), kiểm tra trùng `cccd` chủ hộ (`409 DUPLICATE_CCCD` trả kèm Mã căn hộ đang giữ trong `details` theo `AC-05.2`).

#### US-02

##### Mô tả nhu cầu
`BQT` cần cập nhật thông tin liên hệ hộ, đổi chủ hộ nội bộ trong khi giữ nguyên công nợ & Số dư có, hoặc thực hiện chuyển nhượng căn hộ sang hộ mới sau khi tất toán công nợ và Số dư có.

##### Tiêu chí nghiệm thu
- `AC-02.1`: `PATCH /api/v1/households/{id}` (`BQT`) cập nhật `contact_phone`, `contact_email`, `note` và ghi `AuditLog (UPDATE_HOUSEHOLD)`.
- `AC-02.2`: `PUT /api/v1/households/{id}/head` (`BQT`) cho phép đổi chủ hộ nội bộ khi hộ đang `ACTIVE` có $\ge 2$ nhân khẩu hoạt động thuộc hộ (`'THUONG_TRU'` hoặc `'TAM_VANG'` theo ràng buộc `ux_residents_one_head`, loại trừ đã rời/`is_deleted`; vi phạm trả `409 INVALID_HEAD_CANDIDATE`, `HOUSEHOLD_INACTIVE`); **không** chặn vì công nợ (`BỎ DEBT_NOT_SETTLED`), giữ nguyên công nợ & Số dư có (`D-06`), hỗ trợ `member_relationship_updates` và nhắc rà soát quan hệ các nhân khẩu còn lại, cập nhật thông tin người đại diện tài khoản `RESIDENT` (`D-12`) và ghi `AuditLog (CHANGE_HEAD)`.
- `AC-02.3`: Chuyển nhượng căn hộ 1 bước (`POST /api/v1/households/{id}/transfer`, `BQT`) đóng toàn bộ dữ liệu hoạt động của hộ cũ (hộ, nhân khẩu, tài khoản `RESIDENT`, xe, `utility_subscriptions`, hồ sơ `temporary_residences`/`temporary_absences` đang `ACTIVE` $\rightarrow$ `ENDED`, miễn giảm `REVOKED`, đề nghị đang mở `REJECTED`), giữ nguyên Mã căn hộ, diện tích và lịch sử thu phí của căn hộ, đồng thời tạo Hộ mới kèm chủ hộ và tài khoản `RESIDENT` mới (`200 OK HouseholdCreated`).
- `AC-02.4`: Chặn chuyển nhượng (`409 DEBT_NOT_SETTLED`, `D-06`) nếu hộ nguồn còn công nợ phí bắt buộc chưa tất toán (`> 0`) hoặc còn Số dư có (`credit_balance > 0`), yêu cầu tất toán trước khi chuyển nhượng.

#### US-03

##### Mô tả nhu cầu
`BQT` cần ngừng quản lý một Hộ mà không xóa vật lý dữ liệu khi căn hộ không còn thuộc diện thu phí, bảo toàn lịch sử đóng phí và cư trú của căn hộ.

##### Tiêu chí nghiệm thu
- `AC-03.1`: `POST /api/v1/households/{id}/deactivate` (`BQT`, bắt buộc `reason`, áp dụng khi căn hộ không còn thuộc diện thu phí — có thể kết hợp ngừng căn hộ qua `PATCH /apartments/{id}` sau khi ngừng hộ) chuyển trạng thái Hộ sang `INACTIVE`, loại khỏi kỳ thu mới, đóng `apartment_occupancies`, khóa tài khoản `RESIDENT`, ngừng nhân khẩu, phương tiện, `utility_subscriptions`, hồ sơ `temporary_residences`/`temporary_absences` đang `ACTIVE` $\rightarrow$ `ENDED`, miễn giảm (`REVOKED`) và đề nghị đang mở (`REJECTED`); giữ nguyên toàn bộ lịch sử hóa đơn/biên lai/cư trú và ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`. Trả `409 ALREADY_INACTIVE` nếu hộ đã ngừng quản lý trước đó.
- `AC-03.2`: Nếu hộ còn công nợ phí bắt buộc (`confirm_with_debt = false`) hoặc còn Số dư có (`confirm_with_balance = false`), trả `409 DEBT_CONFIRMATION_REQUIRED` kèm số tiền công nợ và Số dư có còn lại trong `details` để cảnh báo và yêu cầu xác nhận trước khi quyết định.
- `AC-03.3`: Khi xác nhận tiếp tục (`confirm_with_debt = true` / `confirm_with_balance = true` tùy trường hợp), hệ thống chuyển Hộ sang `INACTIVE` và bảo toàn số dư công nợ lịch sử để đối chiếu.

### Đặc tả Use Case

#### UC-01

##### Tác nhân
Ban quản trị (`BQT`), Kế toán (`ACCOUNTANT` — chỉ xem).

##### Luồng xử lý chính
1. Người dùng truy cập màn hình Quản lý Căn hộ & Hộ (`/apartments`).
2. `BQT` chọn thêm/cập nhật căn hộ (`code`, `address`, `floor`, `area_m2`, `status`) hoặc khai báo Hộ mới (`household_code`, `apartment_id`, `occupancy_start_date`, liên hệ, thông tin chủ hộ kèm `permanent_address` và `cccd` hoặc `no_cccd_reason`).
3. Hệ thống kiểm tra hợp lệ dữ liệu đầu vào, trạng thái hoạt động & tình trạng trống của căn hộ, trùng Mã căn hộ/mã hộ/CCCD; lưu đồng bộ `Household`, `ApartmentOccupancy`, `Resident` chủ hộ và tài khoản `User (RESIDENT)` kèm mật khẩu tạm thời; ghi `AuditLog`.
4. Trả `201 Created` `HouseholdCreated` kèm `resident_account` để `BQT` bàn giao thông tin đăng nhập cho Hộ.

##### Ngoại lệ
- Thiếu trường bắt buộc (`address`, `permanent_address`, diện tích `<= 0`, tầng `< 0`...) hoặc gán căn hộ đang ở trạng thái `INACTIVE` $\rightarrow$ `400 VALIDATION_ERROR` kèm thông báo theo trường.
- Trùng Mã căn hộ $\rightarrow$ `409 DUPLICATE_APARTMENT_CODE`; vô hiệu hóa căn hộ đang có người ở hoặc gán căn hộ đang có hộ ở $\rightarrow$ `409 APARTMENT_OCCUPIED`.
- Trùng mã hộ $\rightarrow$ `409 DUPLICATE_HOUSEHOLD_CODE`; trùng CCCD chủ hộ $\rightarrow$ `409 DUPLICATE_CCCD` (kèm Mã căn hộ đang giữ trong `details`).

#### UC-02

##### Tác nhân
Ban quản trị (`BQT`).

##### Luồng xử lý chính
1. Tại danh sách Hộ, `BQT` chọn Sửa liên hệ (`PATCH /households/{id}`), Đổi chủ hộ (`PUT /households/{id}/head`) hoặc Chuyển nhượng căn hộ 1 bước (`POST /households/{id}/transfer`).
2. Khi Đổi chủ hộ: chọn ứng viên thuộc hộ ($\ge 2$ nhân khẩu hợp lệ), nhập ngày hiệu lực `effective_date`, lý do và bảng cập nhật quan hệ các nhân khẩu còn lại (`member_relationship_updates` nếu thay đổi). Backend xác minh hộ `ACTIVE`, giữ nguyên công nợ & Số dư có, cập nhật thông tin đại diện tài khoản `RESIDENT`, ghi `AuditLog (CHANGE_HEAD)` và nhắc rà soát quan hệ nhân khẩu.
3. Khi Chuyển nhượng căn hộ 1 bước: `BQT` nhập `effective_date`, `reason` (tùy chọn) và thông tin hộ mới (`new_household`: `household_code`, `contact_phone`, `head`...). Backend khóa dữ liệu hộ nguồn, kiểm tra có căn hộ hiện tại, công nợ bắt buộc $= 0$ và `credit_balance = 0`, kiểm tra `effective_date >= current_occupancy.start_date`; trong 1 transaction ACID đóng toàn bộ thực thể hoạt động của hộ cũ (gồm `utility_subscriptions`), mở Hộ mới + chủ hộ + occupancy mới + tài khoản `RESIDENT` mới, ghi `AuditLog (TRANSFER_APARTMENT)` và trả `HouseholdCreated`.

##### Ngoại lệ
- Hộ đã `INACTIVE` $\rightarrow$ `409 HOUSEHOLD_INACTIVE`; chưa gắn căn hộ khi chuyển nhượng $\rightarrow$ `409 HOUSEHOLD_HAS_NO_APARTMENT`.
- Hộ chỉ có 1 nhân khẩu hoặc ứng viên không thuộc hộ / đã rời / đã xóa mềm $\rightarrow$ `409 INVALID_HEAD_CANDIDATE`.
- Chuyển nhượng khi còn công nợ phí bắt buộc hoặc Số dư có $> 0$ $\rightarrow$ `409 DEBT_NOT_SETTLED`.
- Trùng mã hộ mới hoặc trùng CCCD chủ hộ mới $\rightarrow$ `409 DUPLICATE_HOUSEHOLD_CODE` / `DUPLICATE_CCCD`.
- `effective_date < current_occupancy.start_date` $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-03

##### Tác nhân
Ban quản trị (`BQT`).

##### Luồng xử lý chính
1. Khi căn hộ không còn thuộc diện thu phí, `BQT` chọn **Ngừng quản lý hộ (`POST /households/{id}/deactivate`)** và nhập `reason` bắt buộc (kèm cờ xác nhận nếu có cảnh báo).
2. Backend kiểm tra số dư công nợ và Số dư có; nếu còn số dư mà chưa xác nhận thì trả `409 DEBT_CONFIRMATION_REQUIRED` kèm số tiền công nợ và Số dư có trong `details` để cảnh báo; khi xác nhận đủ sẽ chuyển hộ sang `INACTIVE`, đóng occupancy và các thực thể liên kết (nhân khẩu, tài khoản `RESIDENT`, phương tiện, `utility_subscriptions`, miễn giảm `REVOKED`, đề nghị `REJECTED`), ghi `AuditLog (DEACTIVATE_HOUSEHOLD)`.

##### Ngoại lệ
- Hộ đã ở trạng thái `INACTIVE` $\rightarrow$ `409 ALREADY_INACTIVE`.
- Thiếu `reason` $\rightarrow$ `400 VALIDATION_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[BQT chon Chuyen nhuong can ho 1 buoc] --> B[POST api v1 households id transfer]
    B --> C{Ho nguon ACTIVE va dang o can ho}
    C -- Khong --> D[409 HOUSEHOLD_INACTIVE / HOUSEHOLD_HAS_NO_APARTMENT]
    C -- Co --> E{No phi bat buoc = 0 va Credit = 0}
    E -- Khong --> F[409 DEBT_NOT_SETTLED]
    E -- Co --> G{effective_date >= start_date va ho moi hop le}
    G -- Khong --> H[400 VALIDATION_ERROR / 409 DUPLICATE]
    G -- Co --> I[Dong ho cu + cu dan + tai khoan + xe + utility_subscriptions + mien giam + de nghi]
    I --> J[Tao ho moi + chu ho + occupancy moi + tai khoan RESIDENT moi]
    J --> K[Ghi AuditLog TRANSFER_APARTMENT va tra HouseholdCreated]
```

### Dữ liệu xử lý
- **`apartments`**: `id`, `code` (unique), `address` (`NOT NULL`), `floor` ($\ge 0$), `area_m2` ($> 0$), `status` (`ACTIVE`, `INACTIVE`), `note`, `created_at`, `updated_at`.
- **`households`**: `id`, `household_code` (unique), `status` (`ACTIVE`, `INACTIVE`), `contact_phone`, `contact_email`, `note`, `created_at`, `updated_at`.
- **`apartment_occupancies`**: `id`, `apartment_id`, `household_id`, `start_date`, `end_date` (`NULL` nếu đang ở), `end_reason`, GIST `[)`.
- **Thực thể đóng đồng bộ khi `transfer` / `deactivate`**: `residents`, `users` (`RESIDENT`), `vehicles`, `utility_subscriptions`, `temporary_residences`, `temporary_absences`, `fee_exemptions`, `profile_change_requests`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [docs/openapi.yaml](../../openapi.yaml):
- `GET /api/v1/apartments` (`BQT`, `ACCOUNTANT`): `200 OK` `ApartmentPage`.
- `POST /api/v1/apartments` (`BQT`): `ApartmentCreate` (`address` bắt buộc) $\rightarrow$ `201 Created` `Apartment`; `409 DUPLICATE_APARTMENT_CODE`.
- `GET /api/v1/apartments/{id}` (`BQT`, `ACCOUNTANT`): `200 OK` `Apartment`; `404`.
- `PATCH /api/v1/apartments/{id}` (`BQT`): `ApartmentUpdate` $\rightarrow$ `200 OK` `Apartment`; `409 APARTMENT_OCCUPIED`.
- `GET /api/v1/households` (`BQT`, `ACCOUNTANT`): `200 OK` `HouseholdPage`.
- `POST /api/v1/households` (`BQT`): `HouseholdCreate` $\rightarrow$ `201 Created` `HouseholdCreated`; `409 DUPLICATE_HOUSEHOLD_CODE`, `APARTMENT_OCCUPIED`, `DUPLICATE_CCCD`.
- `GET /api/v1/households/{id}` (`BQT`, `ACCOUNTANT`): `200 OK` `Household`.
- `PATCH /api/v1/households/{id}` (`BQT`): `HouseholdUpdate` $\rightarrow$ `200 OK` `Household`.
- `POST /api/v1/households/{id}/deactivate` (`BQT`): `HouseholdDeactivate` (`reason`, `confirm_with_debt`, `confirm_with_balance`) $\rightarrow$ `200 OK` `Household`; `409 DEBT_CONFIRMATION_REQUIRED`, `ALREADY_INACTIVE`.
- `POST /api/v1/households/{id}/transfer` (`BQT`): `HouseholdTransferRequest` (`new_household`, `effective_date`, `reason`) $\rightarrow$ `200 OK` `HouseholdCreated`; `409 DEBT_NOT_SETTLED`, `HOUSEHOLD_HAS_NO_APARTMENT`, `HOUSEHOLD_INACTIVE`, `DUPLICATE_HOUSEHOLD_CODE`, `DUPLICATE_CCCD`.
- `PUT /api/v1/households/{id}/head` (`BQT`): `HouseholdChangeHead` (`new_head_resident_id`, `effective_date`, `reason`, `member_relationship_updates`) $\rightarrow$ `200 OK` `Household`; `409 INVALID_HEAD_CANDIDATE`, `HOUSEHOLD_INACTIVE`.
- `GET /api/v1/households/{id}/credit` (`BQT`, `ACCOUNTANT`, `TREASURER`): `200 OK` `HouseholdCredit`.

### Thiết kế giao diện
- **Trang Quản lý Căn hộ & Hộ (`/apartments` — `ApartmentsPage`)**: Phân quyền `BQT` (đọc/ghi) và `ACCOUNTANT` (chỉ xem — ẩn toàn bộ nút tạo/sửa/đổi chủ hộ/chuyển nhượng/ngừng hộ; tuân thủ `NFR-011` không hiển thị dữ liệu CCCD/nhân khẩu nhạy cảm).
- **Tab Căn hộ**: Lọc theo tầng, trạng thái, tìm Mã căn hộ (`PAGE_SIZE = 20`), form tạo/sửa bắt buộc `address`, giữ `code` chỉ đọc khi sửa, nhập `area_m2` hỗ trợ số thập phân và hiển thị thông báo `"Căn hộ đã tồn tại"` khi trùng Mã căn hộ.
- **Tab Hộ**: Tìm kiếm, lọc trạng thái (`PAGE_SIZE = 20`), modal Tạo hộ nhập đủ thông tin chủ hộ (`D-08`) kèm báo lỗi theo từng trường thiếu và hiển thị tài khoản Cư dân cấp tự động một lần; modal Đổi chủ hộ kèm bảng cập nhật quan hệ các nhân khẩu còn lại và thông báo nhắc `BQT` rà soát quan hệ; modal **Chuyển nhượng 1 bước** nhập trực tiếp thông tin hộ mới & chủ hộ mới và hiển thị tài khoản cấp mới; modal **Ngừng quản lý hộ** hiển thị hộp thoại xác nhận khi có cảnh báo `DEBT_CONFIRMATION_REQUIRED` (công nợ hoặc Số dư có).

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-01.1..01.3`, `AC-02.1..02.4`, `AC-03.1..03.3` qua kiểm thử tự động và kiểm thử tích hợp PostgreSQL 15+ (cho GIST `[)`).
- Đảm bảo không hard delete, `ACCOUNTANT` bị chặn `403` mọi thao tác ghi và `ADMIN`, `TREASURER` (trừ `GET /households/{id}/credit`), `RESIDENT` bị chặn `403` trên cụm `/apartments`, `/households`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0..v1.4

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Mô hình dữ liệu | Chưa có đặc tả cụm Căn hộ & Hộ (`US-01`, `US-02`, `US-03`) | Tách biệt `apartments` và `households` qua `apartment_occupancies` | `US-01`, `US-02`, `US-03` |
| Ràng buộc GIST | Chưa có ràng buộc khoảng thời gian cư trú | Dùng khoảng nửa mở `[)` hỗ trợ chuyển nhượng cùng ngày | `US-02` |
| Quyền mặc định | Gán thao tác căn hộ/hộ cho `ADMIN` | Khởi tạo đặc tả ban đầu theo quyền `ADMIN` | `US-01`, `US-02`, `US-03` |
| `apartments.address` | Chưa có trường địa chỉ bắt buộc | Khởi tạo chưa kèm `address` | `US-01` |
| `PUT /head` | Chặn `DEBT_NOT_SETTLED` khi đổi chủ hộ | Khởi tạo hành vi chặn nợ khi đổi chủ hộ | `US-02` |
| `POST /transfer` | Nhận `new_household_id` của hộ tạo sẵn | Khởi tạo luồng chuyển nhượng 2 bước | `US-02` |
| `POST /deactivate` | Chặn cứng công nợ bằng `DEBT_NOT_SETTLED` | Khởi tạo hành vi chặn cứng công nợ | `US-03` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC ghi dữ liệu | Gán quyền ghi cho `ADMIN` | Chuyển thẩm quyền ghi sang `BQT`; chặn `ADMIN`, `TREASURER`, `RESIDENT` | `CR-DB-01`, `CR-BE-01`, `CR-FE-01` |
| RBAC `ACCOUNTANT` | Chưa quy định rõ giới hạn PII | Chỉ xem phục vụ tính phí, ẩn CCCD/dữ liệu cá nhân | `NFR-011` |
| `GET /credit` | Chưa mở quyền xem cho `BQT` | Mở quyền `GET /households/{id}/credit` cho `BQT`, `ACCOUNTANT`, `TREASURER` | `CR-BE-01` |
| Thuật ngữ | Dùng chưa thống nhất giữa các bản nháp | Đồng bộ `Hộ`, `Nhân khẩu`, `Mã căn hộ` | `T-01..T-05` |
| Đánh số AC & US | Nhãn `AC-01.1..01.2` và chuyển nhượng đặt lệch nhóm | Sắp lại nhãn AC; đưa chuyển nhượng 1 bước về `US-02`/`UC-02`, `US-03` chỉ còn ngừng hộ | `AC-01.1..01.2`, `CR-BE-01` |
| `apartments.address` | Thiếu cột `address` trên căn hộ | Bổ sung `address` bắt buộc trên `apartments` và form tạo/sửa | `CR-DB-01`, `CR-FE-01` |
| `PUT /head` (nợ) | Chặn `DEBT_NOT_SETTLED` khi đổi chủ hộ | Bỏ chặn `DEBT_NOT_SETTLED`; giữ nguyên công nợ & Số dư có | `CR-BE-01` |
| `PUT /head` (quan hệ) | Chưa có cập nhật quan hệ nhân khẩu còn lại | Thêm `member_relationship_updates`, nhắc rà soát quan hệ, cập nhật đại diện `RESIDENT` | `CR-BE-01`, `CR-FE-01` |
| `POST /transfer` | Chuyển nhượng 2 bước qua `new_household_id` | Giao dịch nguyên tử 1 bước tạo hộ mới, trả `HouseholdCreated` | `CR-BE-01`, `CR-FE-01` |
| `POST /deactivate` | Chặn cứng bằng `DEBT_NOT_SETTLED` | Dùng `DEBT_CONFIRMATION_REQUIRED` kèm `confirm_with_debt` và `confirm_with_balance` | `CR-BE-01`, `CR-FE-01` |
| Đóng thực thể liên đới | Chưa đóng `utility_subscriptions`, miễn giảm, đề nghị | Đóng `utility_subscriptions`, `fee_exemptions` (`REVOKED`), `profile_change_requests` (`REJECTED`) | `CR-DB-01`, `CR-BE-01` |
| Nợ kỹ thuật | Chưa tách biên nghiệp vụ hoãn sau Sprint 4 | Ghi nhận 3 biên hoãn sang `v1.1` tại `docs/TECHNICAL_DEBT.md` | `TD-01`, `TD-02`, `TD-04` |
