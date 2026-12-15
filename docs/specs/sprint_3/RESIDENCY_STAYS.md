# Đặc tả cụm Biến động Cư trú

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Biến động Cư trú (`US-07`, `US-08`, `US-09`, `US-10`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng giao diện trên Git ngày `07/12/2026`, triển khai Backend và hoàn thiện tích hợp ngày `12/12/2026`), theo dõi lịch sử chuyển đến/chuyển đi/khai sinh/qua đời/trở về (`residency_events`), quản lý khai báo tạm trú có thời hạn (`temporary_residences`), tạm vắng (`temporary_absences`) và cảnh báo hồ sơ sắp hết hạn trong vòng `15` ngày.

- `US-07`: Ghi nhận biến động nhân khẩu (`CHUYEN_DEN`, `CHUYEN_DI`, `SINH`, `QUA_DOI`, `TRO_VE`) kèm ngày hiệu lực và lý do, cập nhật trạng thái `residence_status` không xóa vật lý bản ghi.
- `US-08`: Đăng ký tạm trú có thời hạn (`end_date > start_date`) lưu CCCD và địa chỉ thường trú, tự động sinh biến động `TAM_TRU`, và kết thúc hiệu lực tạm trú (`ENDED`) sinh `CHUYEN_DI`.
- `US-09`: Tổng hợp danh sách tạm trú/tạm vắng đang `ACTIVE` còn hạn $\le 15$ ngày (`(end_date - today).days <= 15`, bao gồm cả quá hạn `days_left < 0`).
- `US-10`: Đăng ký tạm vắng có thời hạn cho nhân khẩu thường trú (cập nhật sang `TAM_VANG`, sinh biến động `TAM_VANG`) và ghi nhận báo về (`RETURNED`, khôi phục `THUONG_TRU`, sinh `TRO_VE`).

### Kiến trúc áp dụng
- **Append-Only Event Timeline & State Machine Guard**: Bảng `residency_events` lưu dấu vết mọi biến động của nhân khẩu và khách tạm trú; endpoint `POST /residents/{id}/events` ép máy trạng thái nghiêm ngặt (chặn hộ `INACTIVE`, chặn nhân khẩu `DA_QUA_DOI`, chỉ cho `TRO_VE` từ `TAM_VANG`/`DA_CHUYEN_DI`, chặn `CHUYEN_DI`/`QUA_DOI` đối với Chủ hộ đang hoạt động) và tự đóng bản ghi `TemporaryAbsence` đang `ACTIVE`.
- **Single-Row Pessimistic Locking (`with_for_update`)**: Thao tác kết thúc tạm trú và báo về tạm vắng khóa riêng lẻ dòng mục tiêu qua `.with_for_update()` (không kèm `LEFT OUTER JOIN`) để an toàn đồng thời trên PostgreSQL 16.
- **Role-Restricted Residency Desk**: Toàn bộ `/temporary-stays*` và `/temporary-absences*` giới hạn chỉ `ADMIN` (theo `openapi.yaml`); `GET /residents/{id}/events` mở cho `ADMIN` và `ACCOUNTANT`, còn tạo biến động `POST /residents/{id}/events` chỉ dành cho `ADMIN`.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `joinedload`, `with_for_update`), Pydantic 2.14.2 (`ResidencyEventCreate`, `TemporaryStayCreate`, `TemporaryAbsenceCreate`, `TemporaryAbsenceReturn`, `ExpiringStay`).
- **Database**: PostgreSQL 16 (bảng `temporary_residences`, `temporary_absences`, `residency_events`, `residents`, `apartments`, `households`, `audit_logs`); SQLite `:memory:` trong `pytest`.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `TemporaryStaysPage.tsx`, `ResidentsPage.tsx` (modal biến động nhân khẩu), `ApiClient`.

### Danh sách User Story

#### US-07

##### Mô tả nhu cầu
Ban Quản Trị (`ADMIN`) cần ghi nhận các biến động chuyển đến, chuyển đi, mới sinh, qua đời hoặc trở về của nhân khẩu kèm ngày hiệu lực và lý do để kiểm soát đúng thực trạng dân cư mà không xóa vật lý hồ sơ cũ.

##### Tiêu chí nghiệm thu
- `AC-07.1`: Cập nhật `residents.residence_status`, `status_effective_date`, `status_reason`, lưu bản ghi `ResidencyEvent` và `AuditLog (CREATE_RESIDENCY_EVENT)`; không xóa vật lý.
- Chặn `CHUYEN_DI`/`QUA_DOI` nếu nhân khẩu đang là Chủ hộ (`409 CANNOT_DELETE_HEAD`), chặn chỉnh tiếp nhân khẩu `DA_QUA_DOI` hoặc chuyển `TRO_VE` sai trạng thái (`409 INVALID_STATE_TRANSITION`), chặn hộ `INACTIVE` (`409 HOUSEHOLD_INACTIVE`) và chặn `effective_date < date_of_birth` (`400 VALIDATION_ERROR`).

#### US-08

##### Mô tả nhu cầu
Ban Quản Trị cần đăng ký tạm trú có thời hạn cho người thuê/khách dài ngày gắn với căn hộ và hộ gia đình, đồng thời có thể kết thúc tạm trú khi khách rời đi.

##### Tiêu chí nghiệm thu
- `AC-08.1`: Bắt buộc `end_date > start_date`, có `cccd` (`9–12` chữ số) và `permanent_address`; kiểm tra hộ `ACTIVE` đang cư trú tại đúng `apartment_id` (chặn nếu căn hộ đang có hộ khác ở `end_date IS NULL`); tự sinh `ResidencyEvent (TAM_TRU)` và ghi `AuditLog (CREATE_TEMPORARY_STAY)`.
- Kết thúc tạm trú qua `POST /temporary-stays/{id}/end` chuyển `status = 'ENDED'`, sinh `ResidencyEvent (CHUYEN_DI)` với `effective_date = max(today, start_date)` và chặn thao tác lặp (`409 ALREADY_ENDED`).

#### US-09

##### Mô tả nhu cầu
Ban Quản Trị cần hệ thống tự động lọc và xếp hạng cảnh báo các hồ sơ tạm trú hoặc tạm vắng sắp hết hạn trong `15` ngày tới (kể cả đã quá hạn) để nhắc cư dân gia hạn kịp thời.

##### Tiêu chí nghiệm thu
- `AC-09.1`: Endpoint `GET /api/v1/temporary-stays/expiring` quét cả `TemporaryResidence` và `TemporaryAbsence` (trừ nhân khẩu đã xóa mềm) đang `ACTIVE` có `end_date <= today + 15 days`, tính `days_left = (end_date - today).days` và sắp tăng dần theo `days_left`. Giao diện đánh dấu cảnh báo màu đỏ (`danger`) với `days_left <= 7` (gồm quá hạn/hôm nay) và màu vàng (`warning`) với `8 <= days_left <= 15`.

#### US-10

##### Mô tả nhu cầu
Ban Quản Trị cần khai báo tạm vắng có thời hạn cho nhân khẩu thường trú đi học/công tác xa và ghi nhận ngày cư dân báo về để khôi phục trạng thái thường trú.

##### Tiêu chí nghiệm thu
- `AC-10.1`: Tạo tạm vắng chỉ áp dụng cho nhân khẩu chưa bị xóa mềm, không ở trạng thái `DA_CHUYEN_DI`/`DA_QUA_DOI` trong hộ `ACTIVE`, không có tạm vắng `ACTIVE` khác (`409 ACTIVE_ABSENCE_EXISTS`) và `start_date >= date_of_birth`; cập nhật nhân khẩu sang `TAM_VANG`, sinh `ResidencyEvent (TAM_VANG)` và `AuditLog (CREATE_TEMPORARY_ABSENCE)`.
- Báo về qua `POST /temporary-absences/{id}/return` (`returned_date >= start_date`) chuyển trạng thái tạm vắng thành `RETURNED`, khôi phục nhân khẩu sang `THUONG_TRU`, sinh `ResidencyEvent (TRO_VE)` và `AuditLog (RETURN_TEMPORARY_ABSENCE)`.

### Đặc tả Use Case

#### UC-07

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`, chỉ xem).

##### Luồng xử lý chính
1. Tại `/residents`, nhân sự mở modal biến động của một nhân khẩu chưa xóa mềm (`GET /residents/{id}/events`).
2. `ADMIN` chọn loại biến động (`CHUYEN_DI`, `CHUYEN_DEN`, `SINH`, `QUA_DOI`, `TRO_VE`), ngày hiệu lực và lý do, bấm `Lưu biến động`.
3. Backend kiểm tra hộ `ACTIVE`, máy trạng thái hợp lệ, đóng các `TemporaryAbsence` đang `ACTIVE` (nếu `TRO_VE` chuyển `RETURNED`, ngược lại `ENDED`), cập nhật `resident.residence_status`, tạo `ResidencyEvent`, ghi `AuditLog` và trả `201 Created`.

##### Ngoại lệ
- Chủ hộ đang hoạt động phát sinh `CHUYEN_DI`/`QUA_DOI` $\rightarrow$ `409 CANNOT_DELETE_HEAD`.
- Nhân khẩu `DA_QUA_DOI` hoặc `TRO_VE` không hợp lệ $\rightarrow$ `409 INVALID_STATE_TRANSITION`.

#### UC-08

##### Tác nhân
Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Mở `/temporary-stays`, tab `Danh sách Tạm trú`, bấm `Đăng ký tạm trú`, nhập hộ, căn hộ, thông tin khách, CCCD, thường trú và khoảng `start_date..end_date`.
2. Backend kiểm tra hộ và căn hộ khớp quyền cư trú hiện tại, lưu `TemporaryResidence (ACTIVE)`, tạo `ResidencyEvent (TAM_TRU)`, ghi `AuditLog`, trả `201 Created`.
3. Khi khách chuyển đi sớm hoặc hết nhu cầu, `ADMIN` bấm kết thúc gọi `POST /temporary-stays/{id}/end`.

##### Ngoại lệ
- `end_date <= start_date` hoặc căn hộ thuộc hộ khác $\rightarrow$ `400 VALIDATION_ERROR`.
- Đã kết thúc trước đó $\rightarrow$ `409 ALREADY_ENDED`.

#### UC-09

##### Tác nhân
Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Khi mở `/temporary-stays` (mặc định mở tab `Cảnh báo hết hạn (≤ 15 ngày)`), giao diện gọi `GET /api/v1/temporary-stays/expiring`.
2. Backend tổng hợp `TemporaryResidence` và `TemporaryAbsence` thỏa `end_date <= today + 15 days`, trả danh sách `ExpiringStay` sắp xếp mức độ khẩn cấp từ quá hạn lên trên.

##### Ngoại lệ
- Tài khoản không phải `ADMIN` $\rightarrow$ `403 FORBIDDEN`.

#### UC-10

##### Tác nhân
Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Trên tab `Danh sách Tạm vắng` của `/temporary-stays`, `ADMIN` chọn hộ và nhân khẩu đang cư trú (không phải `DA_CHUYEN_DI`/`DA_QUA_DOI`), nhập ngày đi/về dự kiến, nơi đến, lý do $\rightarrow$ `POST /temporary-absences`.
2. Khi nhân khẩu quay về, bấm nút báo về nhập `returned_date` $\rightarrow$ `POST /temporary-absences/{id}/return` khôi phục `THUONG_TRU`.

##### Ngoại lệ
- Nhân khẩu đang có tạm vắng hiệu lực $\rightarrow$ `409 ACTIVE_ABSENCE_EXISTS`; báo về đã xử lý $\rightarrow$ `409 ALREADY_ENDED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ADMIN chon thao tac cu tru] --> B{Phan loai nghiep vu}
    B -- Bien dong nhan khau --> C[POST residents id events check state machine & head]
    B -- Tam tru --> D[POST temporary-stays check occupancy & end_date]
    B -- Tam vang --> E[POST temporary-absences check khong CHUYEN_DI/QUA_DOI & no ACTIVE]
    B -- Bao ve --> F[POST temporary-absences id return lock FOR UPDATE]
    C --> G[Cap nhat Resident + ResidencyEvent + AuditLog ACID]
    D --> G
    E --> G
    F --> G
```

### Dữ liệu xử lý
- **`temporary_residences`**: `id`, `household_id`, `apartment_id`, `full_name`, `date_of_birth`, `gender`, `cccd`, `phone`, `permanent_address`, `start_date`, `end_date`, `status` (`ACTIVE` | `EXPIRED` | `ENDED`), `note`, `created_by`.
- **`temporary_absences`**: `id`, `resident_id`, `start_date`, `end_date`, `destination`, `reason`, `status` (`ACTIVE` | `ENDED` | `RETURNED`), `returned_date`, `created_by`.
- **`residency_events`**: `id`, `resident_id`, `temporary_residence_id`, `event_type` (`CHUYEN_DEN` | `CHUYEN_DI` | `SINH` | `QUA_DOI` | `TAM_TRU` | `TAM_VANG` | `TRO_VE`), `effective_date`, `reason`, `created_by`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `POST /api/v1/residents/{resident_id}/events`: `ADMIN`; trả `201 Created` (`ResidencyEvent`).
- `GET /api/v1/temporary-stays`, `POST /api/v1/temporary-stays`, `GET /api/v1/temporary-stays/expiring`, `POST /api/v1/temporary-stays/{id}/end`: `ADMIN`.
- `GET /api/v1/temporary-absences`, `POST /api/v1/temporary-absences`, `POST /api/v1/temporary-absences/{id}/return`: `ADMIN`.

### Thiết kế giao diện
- **Màn hình Tạm trú & Tạm vắng (`/temporary-stays` — `TemporaryStaysPage.tsx`)**: Dành riêng `ADMIN`, gồm 3 tab (`expiring` cảnh báo `<= 15 ngày`, `stays` tạm trú phân trang `PAGE_SIZE = 20`, `absences` tạm vắng phân trang có hỗ trợ lọc theo hộ bằng gộp trang), và 3 modal nghiệp vụ.
- **Modal Biến động nhân khẩu trong `ResidentsPage.tsx`**: Cho phép `ADMIN`/`ACCOUNTANT` xem lịch sử biến động và `ADMIN` ghi nhận biến động mới trực tiếp từ dòng nhân khẩu chưa xóa mềm.

### Tiêu chuẩn hoàn thành
- Bộ kiểm thử `test_us07_11_residency_stays.py` (`26` ca) đạt `passed` 100%, bao phủ cả các ca chuyển trạng thái, khóa dòng an toàn và cảnh báo `<= 15` ngày.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả chính thức cho giao diện và API quản lý biến động nhân khẩu, khai báo tạm trú, tạm vắng và cảnh báo hết hạn.

#### Nội dung mới
- Thiết lập đặc tả ban đầu cho cụm Biến động Cư trú (`US-07`, `US-08`, `US-09`, `US-10`), định nghĩa mô hình dữ liệu `models/residency.py`, các endpoint nghiệp vụ trong `routers/residents.py` và `routers/temporary_stays.py`.
- Quy định màn hình chuyên trách `TemporaryStaysPage.tsx` và phần mở rộng modal biến động nhân khẩu trên `ResidentsPage.tsx`.

### v1.1

#### Nội dung cũ
- Qua rà soát máy trạng thái và kiểm thử tích hợp PostgreSQL, phát hiện thiếu các chốt bảo vệ chuyển trạng thái nhân khẩu/chủ hộ trên `create_residency_event`, thiếu kiểm tra occupancy khác hộ khi đăng ký tạm trú và gọi `.with_for_update()` chung với `joinedload` gây xung đột outer join (`BUG_BE_US_07_RESIDENCY_GUARDS_01`, `BUG_BE_US_08_STAY_LOCK_CONFLICT_02`).

#### Nội dung mới
- Bổ sung đầy đủ chốt bảo vệ trạng thái hộ (`ACTIVE`), nhân khẩu (`DA_QUA_DOI`, `TRO_VE`), chặn `CHUYEN_DI`/`QUA_DOI` đối với Chủ hộ đang hoạt động và kiểm tra `effective_date >= date_of_birth` trên `routers/residents.py` nhằm ngăn sai lệch dữ liệu cư trú.
- Bổ sung kiểm tra căn hộ đã có hộ khác cư trú trong `create_temporary_stay` trên `routers/temporary_stays.py` để bảo toàn tính duy nhất của hộ cư trú tại căn hộ.
- Tách truy vấn khóa dòng `.with_for_update()` khỏi `joinedload` trong `end_temporary_stay` và `return_temporary_absence` để tránh lỗi outer join trên PostgreSQL, đồng thời chuẩn hóa ngày hiệu lực `effective_date = max(date.today(), stay.start_date)`.

### v1.2

#### Nội dung cũ
- Qua kiểm thử tích hợp Frontend trên `ResidentsPage.tsx`, phát hiện nút mở modal biến động cư trú vẫn hiển thị đối với các dòng nhân khẩu đã xóa mềm (`BUG_FE_US_07_RESIDENT_EVENTS_BTN_03`).

#### Nội dung mới
- Bổ sung điều kiện `!r.is_deleted` cho nút mở modal biến động cư trú trên `ResidentsPage.tsx` để ngăn thao tác trên bản ghi nhân khẩu đã xóa mềm.

### v1.3

#### Nội dung cũ
- Đặc tả cần được rà soát toàn diện về máy trạng thái, cơ chế khóa dòng PostgreSQL và luồng giao diện trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Đặc tả cụm Biến động Cư trú cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-07`..`US-10`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc khóa PostgreSQL và bộ kiểm thử tích hợp `test_us07_11_residency_stays.py`.
