# Đặc tả cụm Cổng Cư dân Hồ sơ

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Cổng Cư dân và Hồ sơ (`US-33`, `US-34`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng giao diện ngày `07/12/2026`, triển khai Backend và hoàn thiện bảo vệ dữ liệu ngày `12/12/2026`), cung cấp cổng tự phục vụ cho tài khoản `RESIDENT` tra cứu thông tin hộ/nhân khẩu/phương tiện của chính mình và gửi yêu cầu chỉnh sửa hồ sơ kèm tệp minh chứng lên Ban Quản Trị xét duyệt.

- `US-33`: Cư dân đăng nhập `/portal` xem thông tin hộ gia đình, căn hộ, danh sách nhân khẩu và danh sách phương tiện của chính hộ mình (suy ra hộ trực tiếp từ JWT token, chống IDOR tuyệt đối). Ngoài ra, `portal.py` còn phục vụ endpoint tải biên lai PDF của hộ mình (`GET /portal/payments/{id}/receipt`, thuộc cụm Thu ngân `US-20`) và xem tổng hợp đợt vận động quỹ (`GET /portal/donation-campaigns`, thuộc cụm Quỹ tự nguyện `US-40`). Riêng hạng mục `US-35` (`/portal/invoices`, `/portal/payments`) thuộc phạm vi Sprint 4 nên chưa triển khai tại `HEAD`.
- `US-34`: Cư dân gửi đề nghị chỉnh sửa (`UPDATE_RESIDENT`, `ADD_RESIDENT`, `UPDATE_HOUSEHOLD`) kèm danh sách URL/tệp minh chứng (`evidence_files`); Ban Quản Trị xem danh sách ở `/admin/change-requests`, phê duyệt áp dụng dữ liệu vào bảng gốc trong 1 giao dịch ACID hoặc từ chối kèm lý do bắt buộc (`reject_reason`), ghi nhận `AuditLog`.

### Kiến trúc áp dụng
- **Zero-Trust Token Household Derivation**: Mọi endpoint `/portal/*` lấy `household_id` từ `current_user` thông qua hàm `_require_resident_household(db, current_user)` (tuyệt đối không nhận `household_id` từ URL hoặc request body); mọi tài nguyên thuộc hộ khác trả `404 NOT_FOUND` kèm ghi `AuditLog (ACCESS_DENIED)` (`AC-44.2`).
- **Whitelist Normalization & Workflow Integrity**: `_validate_and_normalize_proposed_data` chỉ cho phép các trường hợp lệ thuộc `_RESIDENT_ALLOWED_FIELDS` và `_HOUSEHOLD_ALLOWED_FIELDS`; chặn cư dân tự gán/gỡ nhãn quan hệ `'CHỦ HỘ'` (`_is_head_relationship`); chặn tạo/duyệt khi hộ `INACTIVE` hoặc nhân khẩu không còn `THUONG_TRU`/`TAM_VANG`.
- **Transactional Approve with `with_for_update`**: `approve_change_request` và `reject_change_request` khóa bản ghi `ProfileChangeRequest` bằng `.with_for_update()` để tránh xử lý trùng, kiểm tra lại trùng `CCCD` ngay trước khi áp dụng và ghi `AuditLog (APPROVE_CHANGE_REQUEST | REJECT_CHANGE_REQUEST)` trong cùng commit.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `joinedload`, `with_for_update`), Pydantic 2.14.2 (`ChangeRequestCreate`, `ChangeRequestReject`, `ChangeRequest`, `PortalHousehold`), `unicodedata`.
- **Database**: PostgreSQL 16 (bảng `profile_change_requests`, `households`, `residents`, `vehicles`, `audit_logs`); SQLite `:memory:` cho kiểm thử.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `PortalPage.tsx`, `ChangeRequestsReviewPage.tsx`, `utils/format.ts` (`PROPOSED_FIELD_LABELS`, `formatProposedSummary`), `ApiClient`.

### Danh sách User Story

#### US-33

##### Mô tả nhu cầu
Cư dân (`RESIDENT`) cần cổng thông tin riêng để kiểm tra lại hồ sơ căn hộ, nhân khẩu và phương tiện của gia đình mình nhằm kịp thời phát hiện sai sót dữ liệu.

##### Tiêu chí nghiệm thu
- `AC-33.1`: `GET /api/v1/portal/household` xác định hộ gia đình duy nhất từ `current_user.household_id`, trả `household`, danh sách `residents` chưa xóa mềm và danh sách `vehicles` của hộ đó (`WL-028`, chống IDOR).
- Tuyến đường `/portal` trên giao diện bảo vệ bởi `RoleRoute(['RESIDENT'])`, ẩn mọi dữ liệu hoặc menu quản trị của hộ khác.

#### US-34

##### Mô tả nhu cầu
Cư dân cần gửi yêu cầu chỉnh sửa thông tin nhân khẩu hoặc hộ gia đình kèm ảnh minh chứng trực tuyến để Ban Quản Trị kiểm tra và phê duyệt cập nhật thay vì lên văn phòng làm thủ tục giấy.

##### Tiêu chí nghiệm thu
- `AC-34.1`: Gửi `POST /api/v1/portal/change-requests` tạo bản ghi trạng thái `PENDING` với `proposed_data` đã kiểm chuẩn định dạng (ngày sinh, giới tính, CCCD tuổi `>= 14`, email) và ghi `AuditLog (CREATE_CHANGE_REQUEST)`.
- `AC-34.2`: `ADMIN` gọi `PUT /api/v1/change-requests/{id}/approve` $\rightarrow$ áp dụng đồng thời thay đổi vào `residents` hoặc `households` (có kiểm tra hộ `ACTIVE`, nhân khẩu `THUONG_TRU`/`TAM_VANG` và `DUPLICATE_CCCD`), chuyển `status = 'APPROVED'` và ghi `AuditLog (APPROVE_CHANGE_REQUEST)`.
- `AC-34.3`: `ADMIN` gọi `PUT /api/v1/change-requests/{id}/reject` bắt buộc có `reject_reason`, chuyển `status = 'REJECTED'` và ghi `AuditLog (REJECT_CHANGE_REQUEST)`; từ chối mọi thao tác duyệt/hủy lần hai bằng `409 REQUEST_ALREADY_PROCESSED`.

### Đặc tả Use Case

#### UC-33

##### Tác nhân
Cư dân (`RESIDENT`).

##### Luồng xử lý chính
1. Tài khoản `RESIDENT` đăng nhập (sau khi hoàn tất đổi mật khẩu lần đầu), truy cập `/portal` (`PortalPage.tsx`).
2. Tab mặc định `Hồ sơ hộ & Nhân khẩu` gọi `GET /api/v1/portal/household` (không truyền tham số hộ).
3. Backend trích `current_user.household_id`, tải `Household`, danh sách `Resident (is_deleted = False)` và danh sách `Vehicle` của hộ, trả `PortalHousehold`.
4. Giao diện hiển thị thẻ hộ/căn hộ, bảng thành viên kèm badge trạng thái 4 loại và bảng phương tiện đã Việt hóa nhãn loại xe.

##### Ngoại lệ
- Tài khoản không có vai trò `RESIDENT` hoặc chưa gắn `household_id` hợp lệ $\rightarrow$ `403 FORBIDDEN` hoặc `404 NOT_FOUND`.

#### UC-34

##### Tác nhân
Cư dân (`RESIDENT`), Ban Quản Trị (`ADMIN`).

##### Luồng xử lý chính
1. Trên `/portal` (tab `Đề nghị chỉnh sửa`), cư dân bấm tạo đề nghị mới, chọn loại `UPDATE_RESIDENT` / `ADD_RESIDENT` / `UPDATE_HOUSEHOLD`, nhập dữ liệu đề xuất cùng link minh chứng và gửi `POST /api/v1/portal/change-requests`.
2. Trên `/admin/change-requests` (`ChangeRequestsReviewPage.tsx`), `ADMIN` lọc theo trạng thái (`PENDING` mặc định, `APPROVED`, `REJECTED`), mở xem chi tiết bản đề nghị (hiển thị bằng `PROPOSED_FIELD_LABELS`).
3. Khi `ADMIN` phê duyệt (`PUT /change-requests/{id}/approve`), hệ thống cập nhật trực tiếp bảng `residents`/`households`, lưu `reviewed_by`, `reviewed_at` và `AuditLog`. Nếu từ chối (`PUT /change-requests/{id}/reject`), hệ thống lưu `reject_reason` bắt buộc và ghi `AuditLog`.

##### Ngoại lệ
- Đề xuất sai định dạng, vượt danh sách trường cho phép hoặc chỉnh quan hệ `'CHỦ HỘ'` $\rightarrow$ `400 VALIDATION_ERROR`.
- Phê duyệt hoặc từ chối đơn đã xử lý $\rightarrow$ `409 REQUEST_ALREADY_PROCESSED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[RESIDENT gui POST portal change-requests] --> B[Validate proposed_data + chan quyen CHU HO + chong IDOR]
    B --> C[Luu ProfileChangeRequest PENDING + AuditLog]
    C --> D[ADMIN xem tai ChangeRequestsReviewPage]
    D --> E{Phe duyet hay Tu choi}
    E -- Duyet --> F[Lock FOR UPDATE + check ACTIVE & DUPLICATE_CCCD -> Ap dung vao DB + AuditLog APPROVED]
    E -- Tu choi --> G[Bat buoc reject_reason -> Cap nhat REJECTED + AuditLog]
```

### Dữ liệu xử lý
- **`profile_change_requests`**: `id`, `household_id`, `resident_id`, `requested_by`, `request_type` (`UPDATE_RESIDENT` | `ADD_RESIDENT` | `UPDATE_HOUSEHOLD`), `proposed_data` (`JSON`), `evidence_files` (`JSON` array), `status` (`PENDING` | `APPROVED` | `REJECTED`), `reject_reason`, `reviewed_by`, `reviewed_at`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/portal/household`: `RESIDENT`; trả `PortalHousehold`.
- `GET /api/v1/portal/change-requests`, `POST /api/v1/portal/change-requests`: `RESIDENT`; phân trang `ChangeRequestPage` và tạo mới `201 Created`.
- `GET /api/v1/change-requests`, `PUT /api/v1/change-requests/{id}/approve`, `PUT /api/v1/change-requests/{id}/reject`: `ADMIN`.
- Ghi chú: `GET /api/v1/portal/payments/{id}/receipt` và `GET /api/v1/portal/donation-campaigns` trong `portal.py` phục vụ liên thông `US-20` và `US-40` tương ứng.

### Thiết kế giao diện
- **Cổng thông tin cư dân (`/portal` — `PortalPage.tsx`)**: Dành cho `RESIDENT`, có 3 tab (`household` xem hộ/nhân khẩu/xe, `requests` danh sách & modal gửi đề nghị kèm đính kèm minh chứng, `campaigns` xem tổng hợp quỹ vận động).
- **Màn hình Duyệt sửa hồ sơ cư dân (`/admin/change-requests` — `ChangeRequestsReviewPage.tsx`)**: Dành cho `ADMIN`, lọc theo trạng thái `PENDING`/`APPROVED`/`REJECTED`, bảng `PAGE_SIZE = 20`, modal xem đề xuất Việt hóa qua `PROPOSED_FIELD_LABELS` cùng hai luồng nút phê duyệt và nhập lý do từ chối.

### Tiêu chuẩn hoàn thành
- Bộ kiểm thử `test_us33_34_resident_portal.py` (`18` ca) đạt 100% `passed`.
- Đảm bảo chống IDOR ở mọi truy vấn `RESIDENT`, chống gán sai `'CHỦ HỘ'` và xử lý nguyên tử trong cùng 1 transaction khi phê duyệt.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có cổng thông tin cư dân và luồng phê duyệt yêu cầu chỉnh sửa thông tin (bản mẫu `53bfd3f`/`b474be5` trước đây đã bị dọn ở `fb3a1f4`).

#### Nội dung mới
Frontend hoàn thiện `PortalPage.tsx` và `ChangeRequestsReviewPage.tsx` (`140d0b3`, `07/12/2026`); Backend khởi tạo `models/portal.py`, `schemas/portal.py`, `routers/portal.py` (`38e171b`, `12/12/2026`). Ở bản Backend đầu tiên, chưa chặn tạo/duyệt đối với hộ `INACTIVE`, nhân khẩu `DA_CHUYEN_DI`/`DA_QUA_DOI` và chưa chặn thay đổi quan hệ `'CHỦ HỘ'` qua `proposed_data`.

### v1.1

#### Nội dung cũ
Thiếu các ràng buộc hộ hoạt động, trạng thái nhân khẩu cư trú và khóa đổi quan hệ `'CHỦ HỘ'` (`BUG_BE_US_34_PORTAL_ROLE_GUARD_03`).

#### Nội dung mới
Commit `28c1d4a` (`12/12/2026`) bổ sung `_is_head_relationship`, chặn chỉnh sửa nhân khẩu ngoài `THUONG_TRU`/`TAM_VANG` khi tạo/duyệt và chặn duyệt khi hộ `INACTIVE`; đồng thời sửa `get_portal_payment_receipt` giữ khóa `FOR UPDATE` xuyên suốt khi xuất PDF.

### v1.2

#### Nội dung cũ
`PortalPage.tsx` còn bắt CCCD tuổi 14 ngay cả khi không sửa ngày sinh/CCCD, bỏ sót chuỗi chưa thêm trong `evidenceInput`, hiển thị thiếu badge 4 trạng thái cư trú và thiếu nhãn Việt hóa `vehicle_type` (`BUG_FE_US_34_PORTAL_EVIDENCE_02`).

#### Nội dung mới
Commit `3b951db` (`12/12/2026`) kiểm tra `(dobChanged || cccdChanged)` trước khi ép CCCD, tự gộp `evidenceInput.trim()` lúc gửi đề nghị, bổ sung `RESIDENCE_STATUS_VARIANTS` và `VEHICLE_TYPE_LABELS`.

### v1.3

#### Nội dung cũ
Cần chốt phiên bản đặc tả thống nhất giữa Backend, Frontend và ranh giới phạm vi Sprint 3 (`US-33`/`US-34` tách bạch với `US-35` Sprint 4).

#### Nội dung mới
Rà soát và đồng bộ toàn văn đặc tả khớp hoàn toàn mã nguồn `HEAD`.
