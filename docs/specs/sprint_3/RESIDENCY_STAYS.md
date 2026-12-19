# Đặc tả cụm Biến động Cư trú

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Biến động Cư trú (`US-07`, `US-08`, `US-09`, `US-10`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), theo dõi lịch sử chuyển đến/chuyển đi/sinh/qua đời/trở về (`residency_events`), quản lý khai báo & gia hạn tạm trú có thời hạn (`temporary_residences`), tạm vắng (`temporary_absences`) và cảnh báo hồ sơ sắp hết hạn trong vòng `15` ngày hoặc đã quá hạn (`D-13`).

- `US-07`: Ghi nhận biến động nhân khẩu thường trú (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`) kèm ngày hiệu lực và lý do; cập nhật `residence_status` không xóa vật lý; hỗ trợ trẻ sơ sinh chưa có số định danh kèm lý do hợp lệ (`AC-07.3`, `D-08`) và chặn chuyển đi/qua đời trực tiếp đối với Chủ hộ (`AC-07.4`).
- `US-08`: Đăng ký & gia hạn tạm trú có thời hạn cho khách/người thuê gắn với căn hộ và hộ (cho phép để trống CCCD kèm `no_cccd_reason` với trẻ nhỏ, `D-08`), tự động sinh biến động `TAM_TRU`, kết thúc tạm trú sinh `CHUYEN_DI`; đăng ký, gia hạn & báo về tạm vắng cho nhân khẩu `THUONG_TRU` (chuyển `TAM_VANG` $\rightarrow$ báo về khôi phục `THUONG_TRU`, tự sinh `TRO_VE`); từ chối khoảng ngày không hợp lệ (`AC-08.2`) hoặc trùng thời hạn (`AC-08.5`).
- `US-09`: Tổng hợp danh sách tạm trú/tạm vắng đang `ACTIVE` sắp hết hạn trong vòng `15` ngày tới (`0 <= days_left <= 15`) và các hồ sơ đã quá hạn nhưng chưa gia hạn/báo về (`is_overdue = true`, kèm `days_overdue`, `AC-09.1`, `AC-09.2`) phục vụ hiển thị trên Trang chủ điều hành của `BQT` và màn hình Tạm trú/Tạm vắng.
- `US-10`: Xem lịch sử biến động cư trú theo thứ tự thời gian của cả hộ (`GET /households/{id}/events`, `AC-10.1`) và từng nhân khẩu (`GET /residents/{id}/events`), gồm loại biến động, ngày hiệu lực, lý do và người ghi nhận.

### Kiến trúc áp dụng
- **Append-Only Event Timeline & State Machine Guard**: Bảng `residency_events` lưu bất biến mọi biến động nhân khẩu và khách tạm trú. Endpoint `POST /residents/{id}/events` chỉ tiếp nhận 4 loại biến động thủ công (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`); các biến động `TAM_TRU`, `TAM_VANG`, `TRO_VE` do các endpoint tạm trú/tạm vắng tự động sinh. Ép máy trạng thái nghiêm ngặt: chặn hộ `INACTIVE`, chặn nhân khẩu `DA_QUA_DOI`, chặn `CHUYEN_DI`/`QUA_DOI` đối với Chủ hộ (`409 HEAD_CANNOT_LEAVE`), và tự đóng hồ sơ `TemporaryAbsence` đang `ACTIVE` khi nhân khẩu chuyển đi/qua đời.
- **Overlap & Concurrency Guard (`with_for_update`)**: Kiểm tra chồng lấn khoảng thời gian `[start_date, end_date]` giữa các hồ sơ `ACTIVE` cùng CCCD/nhân khẩu khi tạo mới hoặc gia hạn (`PATCH`), đồng thời khóa bi quan dòng mục tiêu bằng `.with_for_update()` (tách khỏi outer join) khi kết thúc tạm trú hoặc báo về tạm vắng.
- **Strict `BQT` Isolation (`Ma trận R4/R6`, `NFR-011`)**: Toàn bộ endpoints biến động cư trú (`/residents/{id}/events`, `/households/{id}/events`, `/temporary-stays*`, `/temporary-absences*`) chỉ cho phép vai trò **`BQT`**. Các vai trò `ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` đều bị từ chối `403 FORBIDDEN` kèm ghi nhận nhật ký bảo mật để bảo vệ dữ liệu cư trú cá nhân.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `with_for_update`), Pydantic (`ResidencyEventCreate`, `ResidencyEventPage`, `TemporaryStayCreate`, `TemporaryStayUpdate`, `TemporaryAbsenceCreate`, `TemporaryAbsenceUpdate`, `TemporaryAbsenceReturn`, `ExpiringStay`).
- **Database**: PostgreSQL 15+ (bảng `temporary_residences`, `temporary_absences`, `residency_events`, `residents`, `apartments`, `households`, `audit_logs`).
- **Frontend**: React, TypeScript, màn hình quản lý Tạm trú & Tạm vắng, phần mở rộng lịch sử/biến động trên màn hình Nhân khẩu, khối cảnh báo quá hạn/sắp hết hạn trên Trang chủ điều hành (`BQT`), giao tiếp qua `ApiClient`.

### Danh sách User Story

#### US-07

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần ghi nhận các biến động chuyển đến, sinh mới, chuyển đi và qua đời của nhân khẩu thường trú kèm ngày hiệu lực và lý do để theo dõi lịch sử cư dân chính xác theo thời gian mà không xóa vật lý dữ liệu cũ.

##### Tiêu chí nghiệm thu
- `AC-07.1`: Hộ đang `ACTIVE`, `BQT` ghi nhận biến động `CHUYEN_DEN` kèm `effective_date`, `reason` và thông tin bắt buộc $\rightarrow$ nhân khẩu có trạng thái `THUONG_TRU`, lưu `ResidencyEvent` và `AuditLog (CREATE_RESIDENCY_EVENT)`.
- `AC-07.2`: Nhân khẩu trong hộ không phải Chủ hộ phát sinh `CHUYEN_DI` hoặc `QUA_DOI` $\rightarrow$ cập nhật `residence_status`, `status_effective_date`, `status_reason`, không còn tính vào số nhân khẩu hiện tại từ ngày hiệu lực nhưng giữ nguyên lịch sử trong DB.
- `AC-07.3`: Hộ đang `ACTIVE` ghi nhận trẻ sơ sinh (`SINH`) chưa có số định danh kèm `effective_date` và lý do chưa cấp số định danh $\rightarrow$ trẻ mang trạng thái `THUONG_TRU` và lưu `ResidencyEvent`.
- `AC-07.4`: Nhân khẩu đang giữ vai trò Chủ hộ phát sinh `CHUYEN_DI` hoặc `QUA_DOI` trực tiếp $\rightarrow$ hệ thống từ chối `409 HEAD_CANNOT_LEAVE` và yêu cầu đổi chủ hộ trước. Chặn nhân khẩu `DA_QUA_DOI` hoặc hộ không hợp lệ bằng `409 INVALID_RESIDENT_STATUS`.

#### US-08

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần quản lý riêng hồ sơ tạm trú theo căn hộ cho khách/người thuê và hồ sơ tạm vắng kèm báo về cho nhân khẩu thường trú theo thời hạn cụ thể, phục vụ nắm thực tế cư trú và khai báo công an.

##### Tiêu chí nghiệm thu
- `AC-08.1`: Căn hộ và hộ đang `ACTIVE` có khách/người thuê tạm trú $\rightarrow$ đăng ký hồ sơ `temporary_residences` tách biệt gắn với `apartment_id` và `household_id` gồm họ tên, ngày sinh, giới tính, nơi thường trú, số định danh/CCCD hoặc `no_cccd_reason` đối với trẻ nhỏ (`D-08`), khoảng `start_date..end_date`; tự động sinh `ResidencyEvent (TAM_TRU)` và ghi `AuditLog`.
- `AC-08.2`: Khi đăng ký hoặc gia hạn tạm trú/tạm vắng mà ngày kết thúc nhỏ hơn ngày bắt đầu (hoặc tạm trú có `end_date <= start_date` theo ràng buộc bảng) $\rightarrow$ hệ thống từ chối `400 VALIDATION_ERROR` và không lưu hồ sơ.
- `AC-08.3`: Nhân khẩu `THUONG_TRU` tại hộ `ACTIVE` $\rightarrow$ đăng ký tạm vắng kèm `destination`, `reason`, `start_date..end_date` $\rightarrow$ nhân khẩu chuyển `TAM_VANG`, sinh `ResidencyEvent (TAM_VANG)`. Nhân khẩu không ở trạng thái `THUONG_TRU` trả `409 RESIDENT_NOT_PERMANENT`.
- `AC-08.4`: Nhân khẩu đang `TAM_VANG` được ghi nhận báo về (`POST /temporary-absences/{id}/return`) hoặc kết thúc tạm trú (`POST /temporary-stays/{id}/end`) $\rightarrow$ tạm vắng chuyển `RETURNED` và nhân khẩu khôi phục `THUONG_TRU` + sinh `ResidencyEvent (TRO_VE)`; tạm trú chuyển `ENDED` + sinh `ResidencyEvent (CHUYEN_DI)`.
- `AC-08.5`: Nhân khẩu hoặc số CCCD đã có hồ sơ tạm trú/tạm vắng đang `ACTIVE` chồng lấn khoảng thời gian $\rightarrow$ từ chối tạo/gia hạn với `409 STAY_PERIOD_OVERLAP` hoặc `409 ABSENCE_PERIOD_OVERLAP`.

#### US-09

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần nhận cảnh báo các hồ sơ tạm trú và tạm vắng sắp hết hạn trong vòng `15` ngày (`D-13`) hoặc đã quá hạn trên Trang chủ điều hành và màn hình nghiệp vụ để nhắc cư dân gia hạn hoặc làm thủ tục tiếp theo kịp thời.

##### Tiêu chí nghiệm thu
- `AC-09.1`: Có hồ sơ tạm trú/tạm vắng `ACTIVE` còn hạn trong vòng `15` ngày tới (`0 <= days_left <= 15`) $\rightarrow$ `GET /api/v1/temporary-stays/expiring` và Trang chủ điều hành `BQT` liệt kê đầy đủ kèm `days_left`.
- `AC-09.2`: Có hồ sơ tạm trú/tạm vắng `ACTIVE` đã quá hạn (`days_left < 0`) chưa gia hạn (`PATCH`) hoặc kết thúc/báo về $\rightarrow$ đánh dấu nổi bật `is_overdue = true` kèm số ngày quá hạn (`days_overdue`).

#### US-10

##### Mô tả nhu cầu
Ban Quản Trị (`BQT`) cần xem lịch sử biến động cư trú của cả hộ và từng nhân khẩu theo thứ tự thời gian để giải trình với cơ quan chức năng khi có yêu cầu.

##### Tiêu chí nghiệm thu
- `AC-10.1`: Mở mục `Lịch sử biến động` trên hồ sơ hộ (`GET /households/{id}/events`) hoặc hồ sơ nhân khẩu (`GET /residents/{id}/events`) $\rightarrow$ hiển thị danh sách phân trang theo thứ tự thời gian gồm loại biến động (`event_type`), ngày hiệu lực (`effective_date`), lý do (`reason`) và tên người ghi nhận (`created_by_name`).

### Đặc tả Use Case

#### UC-07

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. Tại màn hình chi tiết hộ/nhân khẩu, `BQT` mở mục biến động cư trú của nhân khẩu chưa xóa mềm (`GET /residents/{id}/events`).
2. `BQT` chọn loại biến động (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`), ngày hiệu lực và lý do, nhấn `Lưu biến động`.
3. Backend kiểm tra quyền `BQT`, trạng thái hộ `ACTIVE`, máy trạng thái hợp lệ, đóng các `TemporaryAbsence` đang `ACTIVE` (nếu nhân khẩu chuyển đi/qua đời), cập nhật `residence_status`, tạo `ResidencyEvent`, ghi `AuditLog` và trả `201 Created`.

##### Ngoại lệ
- Chủ hộ phát sinh `CHUYEN_DI`/`QUA_DOI` $\rightarrow$ `409 HEAD_CANNOT_LEAVE`.
- Nhân khẩu `DA_QUA_DOI` hoặc trạng thái không hợp lệ $\rightarrow$ `409 INVALID_RESIDENT_STATUS`.
- Vai trò khác `BQT` (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) $\rightarrow$ `403 FORBIDDEN`.

#### UC-08

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. Mở mục `Tạm trú & Tạm vắng`, tab `Danh sách Tạm trú`, bấm `Đăng ký tạm trú`, nhập hộ, căn hộ, thông tin khách, CCCD (hoặc lý do chưa cấp với trẻ nhỏ), nơi thường trú và thời hạn `start_date..end_date`.
2. Backend kiểm tra hộ và căn hộ khớp quyền cư trú hiện tại, kiểm tra trùng khoảng thời gian CCCD đang hiệu lực, lưu `TemporaryResidence (ACTIVE)`, tạo `ResidencyEvent (TAM_TRU)`, ghi `AuditLog`, trả `201 Created`.
3. `BQT` có thể gia hạn thời hạn tạm trú qua `PATCH /temporary-stays/{id}` hoặc kết thúc qua `POST /temporary-stays/{id}/end` (`ENDED`).

##### Ngoại lệ
- Thời hạn không hợp lệ (`end_date < start_date` / `<= start_date`) hoặc thiếu cả CCCD lẫn `no_cccd_reason` $\rightarrow$ `400 VALIDATION_ERROR`.
- Trùng khoảng thời gian tạm trú đang hiệu lực $\rightarrow$ `409 STAY_PERIOD_OVERLAP`.
- Đã kết thúc trước đó $\rightarrow$ `409 ALREADY_ENDED`.

#### UC-09

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. Khi `BQT` mở Trang chủ điều hành hoặc tab `Cảnh báo hết hạn` tại màn hình Tạm trú & Tạm vắng, giao diện gọi `GET /api/v1/temporary-stays/expiring`.
2. Backend tổng hợp các hồ sơ `TemporaryResidence` và `TemporaryAbsence` đang `ACTIVE` có `end_date <= today + 15 days`, trả mảng `ExpiringStay` gồm `is_overdue`, `days_left`, `days_overdue`, sắp xếp ưu tiên hồ sơ đã quá hạn lên trước.

##### Ngoại lệ
- Tài khoản không phải `BQT` $\rightarrow$ `403 FORBIDDEN`.

#### UC-10

##### Tác nhân
Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. Trên tab `Danh sách Tạm vắng`, `BQT` chọn nhân khẩu đang `THUONG_TRU`, nhập nơi đến, lý do, thời hạn `start_date..end_date` $\rightarrow$ `POST /temporary-absences`. Có thể gia hạn qua `PATCH /temporary-absences/{id}`.
2. Khi nhân khẩu quay về, `BQT` nhập `returned_date` $\rightarrow$ `POST /temporary-absences/{id}/return` (`RETURNED`, khôi phục `THUONG_TRU`, sinh `ResidencyEvent (TRO_VE)`).
3. `BQT` xem lịch sử biến động toàn hộ qua `GET /households/{id}/events` (`AC-10.1`) hoặc từng nhân khẩu qua `GET /residents/{id}/events`.

##### Ngoại lệ
- Nhân khẩu không ở trạng thái `THUONG_TRU` $\rightarrow$ `409 RESIDENT_NOT_PERMANENT`.
- Trùng khoảng thời gian tạm vắng đang hiệu lực $\rightarrow$ `409 ABSENCE_PERIOD_OVERLAP`; đã xử lý trước đó $\rightarrow$ `409 ALREADY_ENDED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[BQT chon thao tac cu tru] --> B{Phan loai nghiep vu}
    B -- Bien dong nhan khau --> C[POST residents id events check head & status]
    B -- Tam tru / Gia han --> D[POST/PATCH temporary-stays check overlap & dates]
    B -- Tam vang / Gia han --> E[POST/PATCH temporary-absences check THUONG_TRU & overlap]
    B -- Bao ve --> F[POST temporary-absences id return lock FOR UPDATE]
    B -- Lich su ho --> H[GET households id events]
    C --> G[Cap nhat Resident + ResidencyEvent + AuditLog ACID]
    D --> G
    E --> G
    F --> G
```

### Dữ liệu xử lý
- **`temporary_residences`**: `id`, `household_id`, `apartment_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `no_cccd_reason`, `phone`, `permanent_address`, `start_date`, `end_date`, `status` (`ACTIVE` | `EXPIRED` | `ENDED`), `note`, `created_by`.
- **`temporary_absences`**: `id`, `resident_id`, `start_date`, `end_date`, `destination`, `reason`, `status` (`ACTIVE` | `EXPIRED` | `ENDED` | `RETURNED`), `returned_date`, `created_by`.
- **`residency_events`**: `id`, `resident_id`, `temporary_residence_id`, `event_type` (`CHUYEN_DEN` | `CHUYEN_DI` | `SINH` | `QUA_DOI` | `TAM_TRU` | `TAM_VANG` | `TRO_VE`), `effective_date`, `reason`, `created_by`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/residents/{id}/events`, `POST /api/v1/residents/{id}/events`, `GET /api/v1/households/{id}/events`: **`BQT`**.
- `GET /api/v1/temporary-stays`, `POST /api/v1/temporary-stays`, `GET /api/v1/temporary-stays/expiring`, `PATCH /api/v1/temporary-stays/{id}`, `POST /api/v1/temporary-stays/{id}/end`: **`BQT`**.
- `GET /api/v1/temporary-absences`, `POST /api/v1/temporary-absences`, `PATCH /api/v1/temporary-absences/{id}`, `POST /api/v1/temporary-absences/{id}/return`: **`BQT`**.

### Thiết kế giao diện
- **Màn hình Tạm trú & Tạm vắng (`/temporary-stays`)**: Dành riêng `BQT`, gồm 3 tab (`Cảnh báo hết hạn & quá hạn`, `Danh sách Tạm trú`, `Danh sách Tạm vắng`) hỗ trợ đăng ký, gia hạn thời hạn, kết thúc tạm trú và báo về tạm vắng.
- **Lịch sử biến động trên hồ sơ hộ & nhân khẩu**: Cho phép `BQT` xem dòng thời gian toàn hộ (`GET /households/{id}/events`) và từng nhân khẩu (`GET /residents/{id}/events`), đồng thời ghi nhận 4 loại biến động thường trú cho nhân khẩu chưa xóa mềm.
- **Khối cảnh báo trên Trang chủ điều hành (`BQT`)**: Hiển thị số lượng và danh sách tạm trú/tạm vắng sắp hết hạn (`<= 15` ngày) và đã quá hạn (`is_overdue`, `days_overdue`).

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-07.1..07.4`, `AC-08.1..08.5`, `AC-09.1..09.2`, `AC-10.1` và `Ma trận R4/R6` qua unit tests và integration tests PostgreSQL 15+ (khóa dòng, kiểm tra trùng thời hạn, phân quyền `BQT` và chặn `ADMIN`/`ACCOUNTANT`).

### Sơ đồ trạng thái nghiệp vụ (`temporary_residences` & `temporary_absences`)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST /temporary-stays (BQT)
    ACTIVE --> EXPIRED: quá end_date
    ACTIVE --> ENDED: POST /temporary-stays/{id}/end (BQT)
    EXPIRED --> ENDED: POST /temporary-stays/{id}/end (BQT)
    ENDED --> [*]
```

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST /temporary-absences (BQT)
    ACTIVE --> EXPIRED: quá end_date
    ACTIVE --> RETURNED: POST /temporary-absences/{id}/return (BQT)
    EXPIRED --> RETURNED: POST /temporary-absences/{id}/return (BQT)
    ACTIVE --> ENDED: kết thúc hồ sơ
    RETURNED --> [*]
    ENDED --> [*]
```

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Cụm `US-07`..`US-10` | Chưa có đặc tả biến động nhân khẩu, tạm trú, tạm vắng, cảnh báo | Khởi tạo đặc tả `US-07`, `US-08`, `US-09`, `US-10` và `models/residency.py` | `US-07`, `US-08`, `US-09`, `US-10` |
| Giao diện cư trú | Chưa có màn hình quản lý tạm trú và tạm vắng | Xác định `TemporaryStaysPage.tsx` và modal biến động trên `ResidentsPage.tsx` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt trạng thái `create_residency_event` | Thiếu kiểm tra hộ `ACTIVE`, `DA_QUA_DOI`, Chủ hộ và `date_of_birth` | Bổ sung đủ chốt bảo vệ trạng thái trên `routers/residents.py` | `BUG_BE_US_07_RESIDENCY_GUARDS_01` |
| Kiểm tra hộ khác cư trú | Thiếu kiểm tra occupancy khác hộ trong `create_temporary_stay` | Chặn đăng ký tạm trú vào căn hộ đang có hộ khác ở | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |
| Khóa dòng `.with_for_update()` | Gọi `.with_for_update()` chung `joinedload` gây lỗi outer join | Tách khóa dòng độc lập trong `end_temporary_stay`, `return_temporary_absence` | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |
| Ngày hiệu lực `effective_date` | Chưa chuẩn hóa ngày kết thúc tạm trú so với `start_date` | Chuẩn hóa `effective_date = max(date.today(), stay.start_date)` | `BUG_BE_US_08_STAY_LOCK_CONFLICT_02` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nút biến động (`is_deleted = true`) | Hiển thị nút mở modal biến động cho nhân khẩu đã xóa mềm | Bổ sung điều kiện `!r.is_deleted` trên `ResidentsPage.tsx` | `BUG_FE_US_07_RESIDENT_EVENTS_BTN_03` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu `openapi.yaml` & kiểm thử | Chưa chốt cuối kỳ về máy trạng thái và khóa PostgreSQL | Chốt tài liệu khớp `docs/openapi.yaml`, `database/01_schema.sql`, `test_us07_11_residency_stays.py` | `US-07`, `US-10` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC `BQT` | Giao `ADMIN` (và `ACCOUNTANT` đọc `/residents/{id}/events`) | Chuyển toàn bộ sang `BQT`; chặn `ADMIN`/`ACCOUNTANT` bằng `403` | `NFR-011` |
| `POST /residents/{id}/events` | Cho phép gửi trực tiếp loại `TRO_VE` | Chỉ nhận 4 loại `CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI` | Đồng bộ SSOT |
| Mã lỗi chuẩn `snake_case` | Dùng `CANNOT_DELETE_HEAD`, `INVALID_STATE_TRANSITION`, `ACTIVE_ABSENCE_EXISTS` | Đổi sang `HEAD_CANNOT_LEAVE`, `INVALID_RESIDENT_STATUS`, `RESIDENT_NOT_PERMANENT` | Đồng bộ SSOT |
| Chống trùng thời hạn | Chưa chuẩn hóa mã lỗi chồng lấn khoảng thời gian | Bổ sung `STAY_PERIOD_OVERLAP`, `ABSENCE_PERIOD_OVERLAP` | `AC-08.5` |
| `no_cccd_reason` | Bắt buộc nhập `cccd` ở mọi hồ sơ tạm trú | Cho phép trống `cccd` kèm `no_cccd_reason` cho trẻ nhỏ | `D-08` |
| `PATCH` gia hạn tạm trú/tạm vắng | Chưa mô tả endpoint sửa/gia hạn | Bổ sung `PATCH /temporary-stays/{id}` và `PATCH /temporary-absences/{id}` | Đồng bộ SSOT |
| `GET /households/{id}/events` | Chưa có API xem lịch sử biến động cả hộ | Bổ sung `GET /households/{id}/events` | `AC-10.1` |
| `is_overdue` / `days_overdue` | Thiếu cờ và số ngày quá hạn trên `ExpiringStay` | Bổ sung `is_overdue`, `days_overdue` | `AC-09.2` |
| Nội dung code-first & thuật ngữ cũ | Còn `hộ gia đình`, mốc git, tên file test | Đã gỡ chi tiết code-first và chuẩn hóa thuật ngữ SSOT | Đồng bộ SSOT |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `stateDiagram-v2` (`temporary_residences`) | Chỉ có `flowchart` luồng nghiệp vụ | Bổ sung sơ đồ `ACTIVE → EXPIRED → ENDED` | `01_schema.sql`, `US-08` |
| `stateDiagram-v2` (`temporary_absences`) | Chưa có sơ đồ trạng thái tạm vắng | Bổ sung sơ đồ `ACTIVE / EXPIRED → RETURNED / ENDED` | `01_schema.sql`, `US-08` |
