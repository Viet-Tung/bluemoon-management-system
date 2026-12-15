# Đặc tả cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
v1.2

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Quỹ Đóng góp Tự nguyện (`US-40`, `US-41`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng giao diện ngày `07/12/2026`, triển khai Backend và hoàn thiện ngày `12/12/2026`), quản lý các đợt vận động quyên góp tự nguyện (`donation_campaigns`), ghi nhận phiếu thu đóng góp tách biệt hoàn toàn với phí bắt buộc và sổ dư có (`donations`), hỗ trợ hủy phiếu ghi sai không xóa vật lý, và cung cấp góc nhìn tổng hợp bảo mật riêng tư hộ gia đình cho cư dân trên Portal. Riêng báo cáo quyết toán mẫu phường (`US-42`) thuộc phạm vi Sprint 4 nên chưa triển khai trong Sprint 3.

- `US-40`: Tạo đợt vận động quỹ tự nguyện (`code`, `name`, `start_date`, `end_date`), theo dõi tổng thu (`total_collected`) và số lượt ủng hộ hợp lệ (`donation_count`), kết thúc đợt (`CLOSED`); cư dân xem danh sách các đợt `ACTIVE`/`CLOSED` qua `GET /portal/donation-campaigns` (chỉ số liệu tổng hợp).
- `US-41`: Ghi nhận số tiền ủng hộ tùy tâm (`amount > 0`), sinh mã phiếu xác nhận duy nhất dạng `QT00000001` qua `DocumentCounter`, in phiếu xác nhận qua mẫu in trình duyệt (`DonationsPage`), hủy phiếu sai kèm lý do (`CANCELLED`), và chặn tuyệt đối mọi truy cập danh sách chi tiết đóng góp của hộ khác từ phía `RESIDENT` (`WL-026`, `WL-034`).

### Kiến trúc áp dụng
- **Strict Separation from Mandatory Debt**: Khoản đóng góp lưu hoàn toàn trong bảng `donation_campaigns` và `donations`, không sinh dòng trong `invoices`, không ảnh hưởng `total_debt` hay `household_credit_ledger` (`AC-40.1`).
- **Privacy Isolation for Residents (`WL-026`)**: Các endpoint nhân sự `/donation-campaigns*` và `/donations*` cấp quyền cho `ADMIN`, `ACCOUNTANT`, `TREASURER`; tài khoản `RESIDENT` bị chặn bằng `403 FORBIDDEN` khi truy cập `/donations*` và chỉ được xem tổng hợp chiến dịch công khai (`ACTIVE`/`CLOSED`) qua `/portal/donation-campaigns` (ẩn hoàn toàn chiến dịch `DRAFT` và từng phiếu đóng góp hộ).
- **Atomic Document Sequencing & Conflict Guard**: `create_donation` khóa chiến dịch (`with_for_update()`), từ chối `CLOSED` (`409 CAMPAIGN_CLOSED`) và `DRAFT` (`400 VALIDATION_ERROR`), kiểm tra hộ tồn tại (`db.get(Household, payload.household_id)` $\rightarrow$ `404 NOT_FOUND`), sinh mã `QT...` từ `generate_next_document_no(db, "DONATION", "QT")` và bọc trọn `flush()` + `AuditLog` + `commit()` trong `try/except IntegrityError` trả `409 CONFLICT`.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `func.sum`, `func.count`, `with_for_update`, `IntegrityError`), Pydantic 2.14.2 (`DonationCampaignCreate`, `DonationCreate`, `DonationCancel`, `_validate_strict_positive_vnd`), `DocumentCounter`.
- **Database**: PostgreSQL 16 (bảng `donation_campaigns`, `donations`, `document_counters`, `households`, `audit_logs`); SQLite `:memory:` cho kiểm thử.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `DonationsPage.tsx` (1.515 dòng, `createPortal` `.print-portal-root` `window.print()`), `PortalPage.tsx` (tab `campaigns`), `utils/householdLookup.ts`, `ApiClient`.

### Danh sách User Story

#### US-40

##### Mô tả nhu cầu
Kế toán, Thủ quỹ hoặc Ban Quản Trị cần tạo các đợt vận động quyên góp tự nguyện có thời hạn và theo dõi tổng kết quả vận động tách biệt hoàn toàn với danh mục phí bắt buộc.

##### Tiêu chí nghiệm thu
- `AC-40.1`: Đợt vận động không có đơn giá bắt buộc, tuyệt đối không cộng vào công nợ hóa đơn hộ; chặn trùng mã đợt (`409 DUPLICATE_CAMPAIGN_CODE`); đóng đợt chuyển `status = 'CLOSED'` (`409 ALREADY_CLOSED` nếu đã đóng trước đó) kèm ghi `AuditLog (CREATE_DONATION_CAMPAIGN | CLOSE_DONATION_CAMPAIGN)`.
- Cư dân qua `GET /api/v1/portal/donation-campaigns` chỉ thấy danh sách đợt `ACTIVE`/`CLOSED` và tổng số tiền đã vận động (`exclude_draft = True`).

#### US-41

##### Mô tả nhu cầu
Thủ quỹ, Kế toán hoặc Ban Quản Trị cần ghi nhận nhanh phiếu ủng hộ tùy tâm cho từng hộ, in phiếu xác nhận `QT...`, hủy phiếu khi ghi nhầm và đảm bảo cư dân không thấy số tiền ủng hộ của các hộ khác.

##### Tiêu chí nghiệm thu
- `AC-41.1`: `POST /api/v1/donations` kiểm tra chiến dịch khác `CLOSED` (`409 CAMPAIGN_CLOSED`) và khác `DRAFT` (`400 VALIDATION_ERROR`), kiểm tra hộ tồn tại (`404 NOT_FOUND`), sinh `voucher_no` dạng `QT00000001`, ghi nhận `collected_by = current_user.id` và `AuditLog (CREATE_DONATION)`.
- Hủy phiếu qua `POST /api/v1/donations/{id}/cancel` bắt buộc `cancel_reason`, không xóa cứng (`status = 'CANCELLED'`), chặn hủy lặp (`409 ALREADY_CANCELLED`) và ghi `AuditLog (CANCEL_DONATION)`.
- Bảo mật riêng tư (`WL-026`): `RESIDENT` bị từ chối `403 FORBIDDEN` trên `GET /api/v1/donations` và toàn bộ endpoint quản lý quỹ.

### Đặc tả Use Case

#### UC-40

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`), Thủ quỹ (`TREASURER`), Cư dân (`RESIDENT` xem tổng hợp).

##### Luồng xử lý chính
1. Nhân sự mở `/donations` (tab `Đợt vận động quỹ`), tạo đợt mới (`POST /api/v1/donation-campaigns` tạo ở trạng thái `ACTIVE`, hoặc xem tổng hợp kết quả).
2. Khi kết thúc thời hạn vận động, nhân sự bấm `Đóng đợt` (hiển thị với các đợt `status !== 'CLOSED'`) $\rightarrow$ `POST /api/v1/donation-campaigns/{id}/close`.
3. Về phía cư dân, tab `Đợt vận động quỹ` trên `/portal` gọi `GET /api/v1/portal/donation-campaigns` để xem tổng tiền đã quyên góp (`total_collected`) và số lượt ủng hộ (`donation_count`).

##### Ngoại lệ
- Trùng mã đợt (`code`) $\rightarrow$ `409 DUPLICATE_CAMPAIGN_CODE`; ngày kết thúc nhỏ hơn ngày bắt đầu $\rightarrow$ `400 VALIDATION_ERROR`; đóng lại đợt đã `CLOSED` $\rightarrow$ `409 ALREADY_CLOSED`.

#### UC-41

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`), Thủ quỹ (`TREASURER`).

##### Luồng xử lý chính
1. Tại `/donations` (tab `Phiếu thu đóng góp`), nhân sự bấm ghi nhận ủng hộ, chọn đợt `ACTIVE`, tìm kiếm hộ (`lookupHouseholdsByKeyword`), nhập `amount > 0`, chọn `CASH` / `BANK_TRANSFER` và ghi chú.
2. `POST /api/v1/donations` khóa chiến dịch, xác thực hộ tồn tại (`404 NOT_FOUND`), sinh `voucher_no = "QT..."`, lưu `Donation (VALID)`, ghi `AuditLog` và trả `201 Created`.
3. Giao diện cho phép mở modal xem phiếu thu đóng góp `QT...` và bấm `Xem & In phiếu` để in qua `createPortal` `.print-portal-root` (`window.print()`).
4. Nếu có sai sót, nhân sự bấm hủy phiếu nhập `cancel_reason` $\rightarrow$ `POST /api/v1/donations/{id}/cancel` loại trừ khỏi tổng thu hợp lệ (`_fetch_campaign_aggregates` chỉ đếm phiếu `VALID`).

##### Ngoại lệ
- Đợt đã `CLOSED` $\rightarrow$ `409 CAMPAIGN_CLOSED`; đợt đang `DRAFT` hoặc `amount <= 0` $\rightarrow$ `400 VALIDATION_ERROR`; không tìm thấy hộ/đợt $\rightarrow$ `404 NOT_FOUND`.
- Hủy phiếu đã `CANCELLED` $\rightarrow$ `409 ALREADY_CANCELLED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Nhan su gui POST donations] --> B{Chien dich khong CLOSED/DRAFT va Ho ton tai}
    B -- Khong --> C[Tra 409 CAMPAIGN_CLOSED hoac 400 VALIDATION_ERROR hoac 404 NOT_FOUND]
    B -- Co --> D[generate_next_document_no DONATION -> QT00000001]
    D --> E[Luu Donation VALID + AuditLog CREATE_DONATION]
    E --> F{IntegrityError}
    F -- Co --> G[Rollback va tra 409 CONFLICT]
    F -- Khong --> H[COMMIT va tra 201 Created, khong anh huong cong no]
```

### Dữ liệu xử lý
- **`donation_campaigns`**: `id`, `code` (`UK`), `name`, `description`, `start_date`, `end_date`, `status` (`DRAFT` | `ACTIVE` | `CLOSED`), `created_by`, `created_at`, `updated_at`.
- **`donations`**: `id`, `campaign_id` (`FK -> donation_campaigns.id`), `household_id` (`FK -> households.id`), `voucher_no` (`UK`, dạng `QT00000001`), `amount` (`> 0`), `donated_at`, `method` (`CASH` | `BANK_TRANSFER`), `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `note`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/donation-campaigns`, `POST /api/v1/donation-campaigns`, `POST /api/v1/donation-campaigns/{id}/close`: `ADMIN`, `ACCOUNTANT`, `TREASURER`.
- `GET /api/v1/donations`, `POST /api/v1/donations`, `POST /api/v1/donations/{id}/cancel`: `ADMIN`, `ACCOUNTANT`, `TREASURER`.
- `GET /api/v1/portal/donation-campaigns`: `RESIDENT` (tổng hợp, không lộ chi tiết hộ).

### Thiết kế giao diện
- **Màn hình Quỹ đóng góp tự nguyện (`/donations` — `DonationsPage.tsx`)**: Hỗ trợ `ADMIN`, `ACCOUNTANT`, `TREASURER`; 2 tab (`Đợt vận động quỹ` và `Phiếu thu đóng góp`) với `PAGE_SIZE = 20`, tìm hộ bằng `lookupHouseholdsByKeyword`, modal tạo đợt, modal ghi nhận ủng hộ, modal hủy phiếu và modal xem/in phiếu thu `QT...` thông qua `createPortal` `.print-portal-root`.
- **Tab Đợt vận động quỹ trên Portal (`/portal` — `PortalPage.tsx`)**: Dành cho `RESIDENT`, chỉ hiển thị lưới thẻ 2 cột liệt kê đợt vận động và tổng cộng/số lượt từng đợt.

### Tiêu chuẩn hoàn thành
- Bộ kiểm thử `test_us40_41_donations.py` (`4` ca kiểm thử tích hợp bảo mật/nghiệp vụ) đạt 100% `passed`.
- Tách biệt hoàn toàn dữ liệu đóng góp tự nguyện khỏi bảng nợ và bảo vệ tuyệt đối quyền riêng tư cư dân theo `WL-026`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có đặc tả chính thức cho phân hệ quản lý đợt vận động và phiếu thu đóng góp tự nguyện; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API.

#### Nội dung mới
- Thiết lập đặc tả ban đầu cho cụm Quỹ Đóng góp Tự nguyện (`US-40`, `US-41`), quy định tách biệt hoàn toàn dữ liệu quyên góp khỏi hóa đơn công nợ bắt buộc và áp dụng cách ly bảo mật cho cư dân (`WL-026`).
- Định nghĩa các thành phần triển khai chính gồm `models/donation.py`, `schemas/donation.py`, `routers/donations.py`, endpoint `/portal/donation-campaigns`, màn hình `DonationsPage.tsx` và tab `campaigns` trên `PortalPage.tsx`.

### v1.1

#### Nội dung cũ
- Qua rà soát thiết kế và kiểm thử tích hợp Backend, phát hiện `create_donation` chưa bắt ngoại lệ `IntegrityError` quanh thao tác lưu và hoàn tất giao dịch CSDL, đồng thời docstring hàm `generate_next_document_no` ghi sai tiền tố mẫu `'QD'` thay cho `'QT'` (`BUG_BE_US_41_DONATION_CONFLICT_04`).

#### Nội dung mới
- Bổ sung xử lý `try/except IntegrityError` trả về `409 CONFLICT` trong `routers/donations.py` để bảo vệ toàn vẹn giao dịch khi ghi nhận phiếu thu và nhật ký kiểm toán dưới tranh chấp đồng thời.
- Hiệu chỉnh docstring tiền tố mẫu thành `'QT00000001'` trong `models/payment.py` cho đúng chuẩn bộ sinh mã `DocumentCounter`, đồng thời bổ sung kịch bản kiểm thử xung đột trong `test_us40_41_donations.py`.

### v1.2

#### Nội dung cũ
- Đặc tả cần được rà soát đối chiếu nhất quán giữa `DonationsPage.tsx`, `PortalPage.tsx`, `donations.py`, `portal.py` và làm rõ ranh giới phạm vi Sprint 3 trước khi nghiệm thu.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Đặc tả cụm Quỹ Đóng góp Tự nguyện cho giai đoạn nghiệm thu cuối Sprint 3, tách bạch rõ báo cáo quyết toán phường (`US-42`) thuộc phạm vi Sprint 4.
- Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-40`, `US-41`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc bảo mật `WL-026` và bộ kiểm thử tích hợp `test_us40_41_donations.py`.
