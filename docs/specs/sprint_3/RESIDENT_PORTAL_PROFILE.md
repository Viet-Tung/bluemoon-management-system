# Đặc tả cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Cổng Cư dân và Hồ sơ (`US-33`, `US-34`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), cung cấp cổng tự phục vụ cho tài khoản `RESIDENT` tra cứu toàn diện thông tin căn hộ, hộ, nhân khẩu, tạm trú/tạm vắng, lịch sử biến động và phương tiện của chính mình (`AC-33.1`), tải biên lai/xem tổng hợp quỹ của hộ, và gửi yêu cầu chỉnh sửa/bổ sung nhân khẩu kèm tệp minh chứng lên Ban Quản Trị (`BQT`) xét duyệt (`AC-34.1..34.5`).

- `US-33`: Cư dân đăng nhập `/portal` xem thông tin căn hộ, hộ, nhân khẩu, tạm trú, tạm vắng, lịch sử biến động cư trú và phương tiện của chính hộ mình (`GET /portal/household` suy ra hộ từ JWT token, chống IDOR tuyệt đối theo `AC-33.1`, `AC-33.2`). Riêng các nội dung tài chính công nợ/hóa đơn/tiện ích `US-35` thuộc phạm vi Sprint 4.
- `US-34`: Cư dân tải tệp minh chứng (`POST /portal/change-requests/evidence`) và gửi đề nghị chỉnh sửa/bổ sung nhân khẩu (`UPDATE_RESIDENT`, `ADD_RESIDENT`, `UPDATE_HOUSEHOLD` — cấm chạm các trường tính phí `AC-34.4`). `BQT` xem danh sách và phê duyệt áp dụng vào bảng gốc trong 1 giao dịch ACID (`409 DUPLICATE_CCCD` nếu trùng CCCD ở bước duyệt theo `AC-34.5`) hoặc từ chối kèm lý do bắt buộc (`reject_reason`), ghi nhận `AuditLog`.

### Kiến trúc áp dụng
- **Zero-Trust Token Household Derivation (`AC-33.2`, `AC-44.2`)**: Mọi endpoint `/portal/*` xác định duy nhất `household_id` từ `current_user` (không nhận `household_id` từ URL hoặc request body). Mọi thao tác truy cập chéo sang tài nguyên của hộ khác (ví dụ gửi `resident_id` không thuộc hộ mình hoặc tải biên lai hộ khác) trả về **`403 FORBIDDEN`** và ghi nhận `AuditLog (ACCESS_DENIED)`.
- **Strict Role Separation (`Ma trận R13/R14`, `D-11`)**: Thẩm quyền xem danh sách và xét duyệt `ProfileChangeRequest` (`/change-requests*`) chỉ dành riêng cho **`BQT`** (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT` bị chặn `403 FORBIDDEN`). Tài khoản `RESIDENT` chỉ thao tác trên `/portal/*`.
- **Whitelist Normalization & Deferred CCCD Uniqueness Check**: Chặn cư dân sửa các trường liên quan tính phí (`area_m2`, `code`, `apartment_code`, `household_code`, `apartment_id` theo `AC-34.4`) và chặn tự gán/gỡ quan hệ `'CHỦ HỘ'`. Kiểm tra trùng `CCCD` với nhân khẩu cư trú ở hộ khác được thực hiện tại thời điểm **`BQT` xét duyệt** (`PUT /change-requests/{id}/approve` $\rightarrow$ `409 DUPLICATE_CCCD`) để không làm lộ sự tồn tại CCCD hộ khác cho phía cư dân (`NFR-011`, `AC-34.5`).
- **Transactional Approve with `with_for_update`**: Khóa bản ghi `ProfileChangeRequest` bằng `.with_for_update()` để tránh xử lý lặp (`409 REQUEST_ALREADY_PROCESSED`), kiểm tra hộ `ACTIVE` và ghi `AuditLog` trong cùng 1 transaction ACID.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `with_for_update`), Pydantic (`ChangeRequestCreate`, `ChangeRequestReject`, `ChangeRequest`, `PortalHousehold`, `EvidenceUploadResult`), hỗ trợ upload minh chứng `multipart/form-data`.
- **Database**: PostgreSQL 15+ (bảng `profile_change_requests`, `households`, `apartments`, `residents`, `temporary_residences`, `temporary_absences`, `residency_events`, `vehicles`, `audit_logs`).
- **Frontend**: React, TypeScript, Cổng cư dân (`/portal`) cho `RESIDENT`, màn hình BQT Xét duyệt đề nghị chỉnh sửa hồ sơ cho `BQT`, giao tiếp qua `ApiClient`.

### Danh sách User Story

#### US-33

##### Mô tả nhu cầu
Cư dân (`RESIDENT`) cần cổng thông tin riêng để xem thông tin căn hộ, hộ, danh sách nhân khẩu, tạm trú, tạm vắng, lịch sử biến động và phương tiện của chính hộ mình nhằm kiểm tra dữ liệu `BQT` quản lý đã chính xác chưa.

##### Tiêu chí nghiệm thu
- `AC-33.1`: `GET /api/v1/portal/household` xác định hộ duy nhất từ token, trả về `household`, `residents` (chưa xóa mềm), `temporary_stays`, `temporary_absences`, `residency_events` và `vehicles` của chính hộ mình (`PortalHousehold`).
- `AC-33.2`: Khi cư dân cố gắng truy cập hồ sơ hộ, nhân khẩu, căn hộ, giấy báo phí hoặc biên lai thuộc về hộ khác $\rightarrow$ hệ thống từ chối `403 FORBIDDEN` và ghi nhật ký bảo mật (`ACCESS_DENIED`).

#### US-34

##### Mô tả nhu cầu
Cư dân (`RESIDENT`) cần gửi đề nghị chỉnh sửa thông tin hộ hoặc bổ sung nhân khẩu kèm minh chứng để Ban Quản Trị (`BQT`) xét duyệt trực tuyến mà không phải lên văn phòng.

##### Tiêu chí nghiệm thu
- `AC-34.1`: Gửi `POST /api/v1/portal/change-requests` (kèm tệp minh chứng tải qua `POST /portal/change-requests/evidence` nếu có) tạo bản ghi trạng thái `PENDING` hiển thị trong danh sách tiếp nhận của `BQT`, ghi `AuditLog (CREATE_CHANGE_REQUEST)`.
- `AC-34.2`: `BQT` gọi `PUT /api/v1/change-requests/{id}/approve` (khi không trùng CCCD hay vi phạm ràng buộc) $\rightarrow$ cập nhật `residents`/`households` trong cùng giao dịch, chuyển `APPROVED`, ghi `AuditLog (APPROVE_CHANGE_REQUEST)` hiển thị cho cư dân.
- `AC-34.3`: `BQT` gọi `PUT /api/v1/change-requests/{id}/reject` bắt buộc nhập `reject_reason` $\rightarrow$ giữ nguyên dữ liệu gốc, chuyển `REJECTED` kèm lý do hiển thị cho cư dân và ghi `AuditLog`; từ chối duyệt/từ chối lặp bằng `409 REQUEST_ALREADY_PROCESSED`.
- `AC-34.4`: Khi cư dân gửi đề nghị đụng các trường liên quan tính phí như `area_m2`, `code`, `apartment_code`, `household_code`, `apartment_id` $\rightarrow$ hệ thống không cho phép và trả `400 VALIDATION_ERROR`.
- `AC-34.5`: Nếu đề nghị `PENDING` có `CCCD` trùng với nhân khẩu đang cư trú ở hộ khác, khi `BQT` nhấn Duyệt $\rightarrow$ từ chối cập nhật với `409 DUPLICATE_CCCD` kèm thông báo trùng để `BQT` xử lý.

### Đặc tả Use Case

#### UC-33

##### Tác nhân
Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Tài khoản `RESIDENT` đăng nhập (sau khi đổi mật khẩu lần đầu nếu cần) và truy cập Cổng cư dân (`/portal`).
2. Giao diện gọi `GET /api/v1/portal/household` (không truyền `household_id`).
3. Backend lấy `current_user.household_id`, truy vấn `Household`, `Resident`, `TemporaryResidence`, `TemporaryAbsence`, `ResidencyEvent` và `Vehicle` của hộ, trả về `PortalHousehold`.
4. Giao diện hiển thị đầy đủ thông tin căn hộ/hộ, bảng nhân khẩu, danh sách tạm trú/tạm vắng, dòng thời gian biến động cư trú và danh sách phương tiện của hộ.

##### Ngoại lệ
- Tài khoản không có vai trò `RESIDENT` $\rightarrow$ `403 FORBIDDEN`; gửi yêu cầu tài nguyên của hộ khác $\rightarrow$ `403 FORBIDDEN` kèm log bảo mật (`ACCESS_DENIED`).

#### UC-34

##### Tác nhân
Cư dân (`RESIDENT`), Ban Quản Trị (`BQT`).

##### Luồng xử lý chính
1. Cư dân chọn tạo đề nghị mới trên Cổng cư dân (`UPDATE_RESIDENT`, `ADD_RESIDENT` hoặc `UPDATE_HOUSEHOLD`), tải lên tệp minh chứng qua `POST /portal/change-requests/evidence` (nếu có) và gửi `POST /api/v1/portal/change-requests`.
2. Trên màn hình xét duyệt đề nghị, `BQT` lọc danh sách (`PENDING` mặc định, `APPROVED`, `REJECTED`) qua `GET /change-requests` và xem chi tiết dữ liệu đề xuất + minh chứng đính kèm.
3. `BQT` chọn `Duyệt` (`PUT /change-requests/{id}/approve`) hoặc `Từ chối` kèm `reject_reason` bắt buộc (`PUT /change-requests/{id}/reject`). Trạng thái và phản hồi được hiển thị lại cho cư dân trên tab Đề nghị chỉnh sửa.

##### Ngoại lệ
- Chỉnh sửa trường tính phí (`area_m2`, `apartment_code`...) hoặc đổi quan hệ `'CHỦ HỘ'` $\rightarrow$ `400 VALIDATION_ERROR`.
- Đề nghị đã được xử lý trước đó $\rightarrow$ `409 REQUEST_ALREADY_PROCESSED`; trùng CCCD khi `BQT` duyệt $\rightarrow$ `409 DUPLICATE_CCCD`.
- Vai trò không phải `BQT` (`ADMIN`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`) gọi `/change-requests*` $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[RESIDENT tai minh chung & gui POST portal change-requests] --> B{Hop le whitelist & thuoc ho minh?}
    B -- Khac ho --> C[403 FORBIDDEN + AuditLog ACCESS_DENIED]
    B -- Sai truong tinh phi / CHU HO --> D[400 VALIDATION_ERROR]
    B -- Hop le --> E[Luu ProfileChangeRequest PENDING + AuditLog]
    E --> F[BQT xem tai man hinh xet duyet]
    F --> G{Duyet hay Tu choi?}
    G -- Duyet --> H[Lock FOR UPDATE + check ACTIVE & DUPLICATE_CCCD -> Ap dung vao DB + APPROVED]
    G -- Tu choi --> I[Bat buoc reject_reason -> REJECTED + AuditLog]
```

### Dữ liệu xử lý
- **`profile_change_requests`**: `id`, `household_id`, `resident_id`, `requested_by`, `request_type` (`UPDATE_RESIDENT` | `ADD_RESIDENT` | `UPDATE_HOUSEHOLD`), `proposed_data` (`JSON`), `evidence_files` (`JSON` array), `status` (`PENDING` | `APPROVED` | `REJECTED`), `reject_reason`, `reviewed_by`, `reviewed_at`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/portal/household`: **`RESIDENT`**; trả `PortalHousehold` (`household`, `residents`, `temporary_stays`, `temporary_absences`, `residency_events`, `vehicles`).
- `POST /api/v1/portal/change-requests/evidence`: **`RESIDENT`** (`multipart/form-data`); trả `201 Created` (`EvidenceUploadResult`).
- `GET /api/v1/portal/change-requests`, `POST /api/v1/portal/change-requests`: **`RESIDENT`**; trả `ChangeRequestPage` / `201 Created`.
- `GET /api/v1/change-requests`, `PUT /api/v1/change-requests/{id}/approve`, `PUT /api/v1/change-requests/{id}/reject`: **`BQT`** (chặn `ADMIN` bằng `403 FORBIDDEN`).
- Ghi chú: `GET /api/v1/portal/payments/{id}/receipt` và `/portal/donation-campaigns`, `/portal/donations*` phục vụ liên thông `US-20`, `US-40`, `US-41`; `GET /api/v1/portal/invoices*` và `GET /api/v1/portal/utility-*` thuộc `US-35` ở Sprint 4.

### Thiết kế giao diện
- **Cổng thông tin cư dân (`/portal`)**: Dành cho `RESIDENT`, hiển thị thông tin hộ/căn hộ, nhân khẩu, tạm trú, tạm vắng, lịch sử biến động cư trú, phương tiện (`AC-33.1`), cùng khu vực tạo/theo dõi đề nghị chỉnh sửa có hỗ trợ tải tệp minh chứng và khóa không cho sửa diện tích/mã căn hộ (`AC-34.4`).
- **Màn hình Duyệt sửa hồ sơ cư dân (`/change-requests`)**: Dành riêng `BQT`, lọc theo trạng thái `PENDING`/`APPROVED`/`REJECTED`, bảng `page_size = 20`, hiển thị tên trường tiếng Việt và nút Phê duyệt / Từ chối kèm lý do bắt buộc.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-33.1..33.2`, `AC-34.1..34.5` và `Ma trận R13/R14` qua unit tests và integration tests PostgreSQL 15+ (chống IDOR `403` + log `ACCESS_DENIED`, kiểm tra `409 DUPLICATE_CCCD` ở bước `BQT` duyệt, khóa chỉnh `area_m2` và chặn `ADMIN`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Chưa có đặc tả chính thức cho cổng thông tin cư dân và luồng phê duyệt yêu cầu chỉnh sửa thông tin; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API. | Thiết lập đặc tả ban đầu cho cụm Cổng Cư dân và Hồ sơ (`US-33`, `US-34`), quy định cơ chế xác định hộ duy nhất từ JWT token (`_require_resident_household`) nhằm ngăn ngừa lỗ hổng IDOR. | `US-33`, `US-34` |
| Thay đổi #2 | — | Định nghĩa các thành phần Backend `models/portal.py`, `schemas/portal.py`, `routers/portal.py` cùng hai màn hình `PortalPage.tsx` (dành cho `RESIDENT`) và `ChangeRequestsReviewPage.tsx` (dành cho `ADMIN`). | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Qua rà soát bảo mật và kiểm thử tích hợp Backend, phát hiện thiếu các ràng buộc hộ hoạt động (`INACTIVE`), trạng thái nhân khẩu cư trú (`DA_CHUYEN_DI`/`DA_QUA_DOI`) và thiếu cơ chế khóa đổi quan hệ `'CHỦ HỘ'` qua `proposed_data` (`BUG_BE_US_34_PORTAL_ROLE_GUARD_03`), đồng thời luồng xuất biên lai cho cư dân chưa giữ khóa dòng xuyên suốt lúc dựng PDF. | Bổ sung hàm chuẩn hóa `_is_head_relationship` để ngăn cư dân tự gán hoặc gỡ nhãn quan hệ `'CHỦ HỘ'` trái luồng nghiệp vụ Đổi chủ hộ. | `BUG_BE_US_34_PORTAL_ROLE_GUARD_03` |
| Nghiệp vụ hộ / cư dân | — | Bổ sung kiểm tra hộ `ACTIVE` và nhân khẩu thuộc trạng thái `THUONG_TRU`/`TAM_VANG` ở cả bước tạo lẫn duyệt đề nghị, kết hợp khóa dòng `.with_for_update()` để tránh phê duyệt/từ chối trùng lặp. | Đồng bộ theo phiên bản |
| Thay đổi #3 | — | Quy định giữ khóa dòng `FOR UPDATE` xuyên suốt quá trình dựng PDF trong `get_portal_payment_receipt` nhằm bảo toàn chính xác số lần in và watermark `BẢN SAO`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp Frontend trên `PortalPage.tsx`, phát hiện hệ thống bắt buộc kiểm tra `CCCD` theo điều kiện tuổi `14` ngay cả khi không sửa ngày sinh/CCCD, bỏ sót chuỗi minh chứng chưa bấm thêm trong `evidenceInput`, hiển thị thiếu badge 4 trạng thái cư trú và thiếu nhãn Việt hóa cho `vehicle_type` (`BUG_FE_US_34_PORTAL_EVIDENCE_02`). | Điều chỉnh logic kiểm chuẩn trên biểu mẫu chỉ bắt buộc `CCCD` tuổi `>= 14` khi `(dobChanged \|\| cccdChanged)` nhằm cho phép cập nhật bình thường các trường thông tin khác. | `BUG_FE_US_34_PORTAL_EVIDENCE_02` |
| Thay đổi #2 | — | Tự động gộp `evidenceInput.trim()` vào danh sách minh chứng lúc gửi đề nghị để không làm thất thoát tệp đang nhập, đồng thời bổ sung `RESIDENCE_STATUS_VARIANTS` và `VEHICLE_TYPE_LABELS`. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Bề mặt API | Đặc tả cần được rà soát thống nhất giữa Backend, Frontend và ranh giới phạm vi Sprint 3 (`US-33`/`US-34` tách bạch với `US-35` Sprint 4) trước khi nghiệm thu. | chốt phiên bản tài liệu Đặc tả cụm Cổng Cư dân Hồ sơ cho giai đoạn nghiệm thu cuối Sprint 3, giữ rõ ranh giới `US-33`/`US-34` (cùng các endpoint liên thông `US-20`, `US-40`) tách biệt khỏi `US-35` thuộc Sprint 4. | `US-33`, `US-34`, `US-35`, `US-20`, `US-40` |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ, hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc chống IDOR/whitelist và bộ kiểm thử tích hợp `test_us33_34_resident_portal.py`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Bề mặt API | Giao thẩm quyền xét duyệt `/change-requests*` cho `ADMIN`, mô tả `PortalHousehold` chỉ gồm `household`, `residents` và `vehicles`, chưa nêu endpoint `POST /portal/change-requests/evidence`, trả `404` cho truy cập chéo hộ và có thông tin code-first cùng thuật ngữ cũ. | Chuyển thẩm quyền `/change-requests*` sang riêng **`BQT`** (`403 FORBIDDEN` cho `ADMIN`), mở rộng `PortalHousehold` gồm đủ `temporary_stays`, `temporary_absences`, `residency_events` (`AC-33.1`). | `AC-33.1` |
| Nghiệp vụ hộ / cư dân | — | Bổ sung `POST /portal/change-requests/evidence` (`AC-34.1`), quy định trả `403 FORBIDDEN` + `AuditLog (ACCESS_DENIED)` khi truy cập chéo hộ (`AC-33.2`), cấm sửa trường tính phí (`AC-34.4`), kiểm tra `DUPLICATE_CCCD` ở bước `BQT` duyệt (`AC-34.5`) và dọn nội dung code-first/thuật ngữ cũ. | `AC-34.1`, `AC-33.2`, `AC-34.4`, `AC-34.5` |
