# Đặc tả cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Quỹ Đóng góp Tự nguyện (`US-40`, `US-41`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), quản lý các đợt vận động quyên góp tự nguyện (`donation_campaigns`), ghi nhận phiếu thu đóng góp tách biệt hoàn toàn với công nợ bắt buộc và Số dư có (`donations`), xuất phiếu xác nhận PDF, hủy phiếu sai kèm lý do bởi Kế toán (`CANCELLED`), và cung cấp chế độ xem riêng tư cho cư dân trên Portal (`GET /portal/donation-campaigns`, `GET /portal/donations`, `GET /portal/donations/{id}/receipt`). Riêng báo cáo quyết toán mẫu phường (`US-42`) thuộc phạm vi Sprint 4.

- `US-40`: Kế toán tạo đợt vận động (`ACTIVE`, `code`, `name`, `start_date <= end_date`), theo dõi tổng thu hợp lệ (`total_collected`) và số lượt (`donation_count`), đóng đợt (`CLOSED`); `BQT` và `ACCOUNTANT` xem được cả đợt `ACTIVE`/`CLOSED`, còn `TREASURER` chỉ nhìn thấy đợt đang mở (`ACTIVE`) để thu tiền; cư dân xem tổng hợp đợt `ACTIVE`/`CLOSED` qua `/portal/donation-campaigns`.
- `US-41`: Thủ quỹ (`CASH` hoặc `BANK_TRANSFER`) hoặc Kế toán (`BANK_TRANSFER` — bị chặn `CASH`) ghi nhận đóng góp `amount > 0` kèm `Idempotency-Key`, sinh số phiếu `QT00000001` từ `DocumentCounter`, xuất phiếu xác nhận PDF (`GET /donations/{id}/receipt` đánh dấu `BẢN SAO` khi in lại), hủy phiếu sai bởi riêng `ACCOUNTANT` kèm `cancel_reason` (`TREASURER` bị chặn `AC-41.5`), và bảo vệ tuyệt đối quyền riêng tư mức đóng giữa các hộ trên Portal (`AC-41.3`, `AC-41.6`).

### Kiến trúc áp dụng
- **Strict Separation from Mandatory Debt**: Khoản đóng góp lưu hoàn toàn trong `donation_campaigns` và `donations`, không sinh dòng trong `invoices`, không ảnh hưởng `total_debt` hay `household_credit_ledger` (`AC-40.1`, `D-05`).
- **Role & Channel SoD Matrix (`Ma trận R15/R16/R17`)**:
  - `ADMIN` bị chặn `403 FORBIDDEN` toàn cụm; `BQT` chỉ xem danh sách đợt vận động (`GET /donation-campaigns`).
  - `ACCOUNTANT` tạo/đóng đợt vận động, xem chi tiết phiếu, ghi nhận chuyển khoản (`BANK_TRANSFER`, gửi `CASH` trả `403 FORBIDDEN`), xuất PDF và **hủy phiếu** (`POST /donations/{id}/cancel`).
  - `TREASURER` chỉ xem đợt `ACTIVE`, xem/tạo đóng góp (`CASH` & `BANK_TRANSFER`) và xuất PDF; bị chặn `403 FORBIDDEN` khi hủy phiếu (`AC-41.5`).
- **Privacy Isolation & Receipt Download for `RESIDENT` (`AC-41.3`, `AC-41.6`)**: `RESIDENT` bị chặn `403` tại `/donations*` và `/donation-campaigns*`; trên Portal chỉ xem tổng hợp chung của đợt (`/portal/donation-campaigns`), danh sách đóng góp của **chính hộ mình** (`/portal/donations`) và tải PDF phiếu của chính hộ mình (`/portal/donations/{id}/receipt` — phiếu của hộ khác trả `403 FORBIDDEN` kèm log bảo mật `ACCESS_DENIED`).
- **Atomic Document Sequencing & Idempotency**: `create_donation` khóa chiến dịch (`with_for_update()`), kiểm tra chiến dịch `ACTIVE` và chưa quá `end_date` (`AC-40.2`), kiểm tra hộ `ACTIVE` (`409 HOUSEHOLD_INACTIVE`), hỗ trợ `Idempotency-Key` (`409 IDEMPOTENCY_KEY_REUSED` khi trùng khóa khác nội dung), sinh mã `QT...` từ `DocumentCounter` và ghi `AuditLog` trong 1 transaction ACID.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `func.sum`, `func.count`, `with_for_update`, `IntegrityError`), Pydantic (`DonationCampaignCreate`, `DonationCreate`, `DonationCancel`), `DocumentCounter` và bộ kết xuất PDF phiếu xác nhận.
- **Database**: PostgreSQL 15+ (bảng `donation_campaigns`, `donations`, `document_counters`, `households`, `audit_logs`).
- **Frontend**: React, TypeScript, màn hình Quỹ Đóng góp Tự nguyện cho nhân sự, cổng Cư dân (tab Đợt vận động quỹ & đóng góp của hộ), tra cứu hộ qua `lookupHouseholdsByKeyword`, giao tiếp `ApiClient`.

### Danh sách User Story

#### US-40

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần tạo và đóng đợt vận động quỹ tự nguyện kèm tên quỹ và thời hạn thực hiện, đồng thời `BQT`, `TREASURER` và `RESIDENT` xem thông tin theo đúng thẩm quyền để quản lý tập trung nhiều quỹ tách biệt công nợ bắt buộc.

##### Tiêu chí nghiệm thu
- `AC-40.1`: `ACCOUNTANT` tạo đợt vận động mới (`POST /donation-campaigns`) với tên quỹ, mã duy nhất (`409 DUPLICATE_CAMPAIGN_CODE`), `start_date <= end_date` (`400 VALIDATION_ERROR`) $\rightarrow$ lưu ở trạng thái `ACTIVE`, hiển thị trong danh sách đợt và không cộng vào công nợ bắt buộc của hộ.
- `AC-40.2`: Khi đợt vận động đã quá `end_date` hoặc đang ở trạng thái `CLOSED`, `TREASURER` hoặc `ACCOUNTANT` cố gắng ghi nhận đóng góp mới cho đợt này $\rightarrow$ hệ thống từ chối (`409 CAMPAIGN_CLOSED` / `400 VALIDATION_ERROR`).
- `AC-40.3`: `ACCOUNTANT` đóng đợt vận động đang `ACTIVE` (`POST /donation-campaigns/{id}/close`) $\rightarrow$ chuyển `CLOSED` (`409 ALREADY_CLOSED` nếu đã đóng) và không tiếp nhận đóng góp mới.

#### US-41

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần ghi nhận đóng góp quỹ tự nguyện của từng hộ theo kênh được phân quyền, xuất phiếu xác nhận PDF, hủy phiếu sai (chỉ Kế toán) kèm lý do bắt buộc, trong khi giữ riêng tư mức đóng giữa các hộ cho cư dân.

##### Tiêu chí nghiệm thu
- `AC-41.1`: Đợt vận động đang mở (`ACTIVE`) $\rightarrow$ `TREASURER` ghi nhận `CASH` hoặc `BANK_TRANSFER`, `ACCOUNTANT` ghi nhận `BANK_TRANSFER` kèm ghi chú (gửi `CASH` bởi `ACCOUNTANT` trả `403 FORBIDDEN`); tách biệt hoàn toàn khỏi công nợ dịch vụ bắt buộc, sinh `voucher_no` dạng `QT...` và ghi `AuditLog`.
- `AC-41.2`: Giao dịch hợp lệ $\rightarrow$ `GET /donations/{id}/receipt` xuất PDF phiếu xác nhận (`print_count` tăng, đánh dấu `BẢN SAO` khi in lại; trả `409 DONATION_CANCELLED` nếu phiếu đã hủy).
- `AC-41.3`: `RESIDENT` xem các đợt vận động qua `GET /portal/donation-campaigns` và lịch sử của riêng mình qua `GET /portal/donations` $\rightarrow$ chỉ thấy tổng chung của đợt và đóng góp của chính hộ mình, không lộ số tiền hay danh tính của hộ khác (`403 FORBIDDEN` + log bảo mật nếu truy cập phiếu hộ khác).
- `AC-41.4`: `ACCOUNTANT` hủy phiếu ghi sai kèm `cancel_reason` bắt buộc (`POST /donations/{id}/cancel`) $\rightarrow$ chuyển `CANCELLED` (chứng từ gốc giữ nguyên, chặn hủy lặp `409 ALREADY_CANCELLED`, ghi `AuditLog`).
- `AC-41.5`: `TREASURER` cố gắng hủy phiếu đóng góp $\rightarrow$ từ chối `403 FORBIDDEN` do vượt thẩm quyền (kèm ghi log bảo mật).
- `AC-41.6`: `RESIDENT` tải phiếu xác nhận đóng góp của chính hộ mình trên Portal (`GET /portal/donations/{id}/receipt`) $\rightarrow$ xuất đúng bản PDF phiếu của hộ đó (`409 DONATION_CANCELLED` nếu đã hủy).

### Đặc tả Use Case

#### UC-40

##### Tác nhân
Kế toán (`ACCOUNTANT`), Ban Quản Trị (`BQT`, chỉ xem), Thủ quỹ (`TREASURER`, xem đợt `ACTIVE`), Cư dân (`RESIDENT`, xem tổng hợp).

##### Luồng xử lý chính
1. `ACCOUNTANT` mở màn hình Quỹ tự nguyện, tạo đợt vận động mới (`POST /api/v1/donation-campaigns`, mặc định `ACTIVE`) hoặc theo dõi tiến độ đóng góp.
2. Khi kết thúc đợt, `ACCOUNTANT` bấm `Đóng đợt` (`POST /api/v1/donation-campaigns/{id}/close`) chuyển trạng thái sang `CLOSED`.
3. `TREASURER` chỉ nhìn thấy các đợt `ACTIVE` khi mở danh sách đợt; `BQT` xem được lịch sử tổng hợp; `RESIDENT` xem tổng hợp qua `GET /portal/donation-campaigns`.

##### Ngoại lệ
- Trùng mã đợt (`code`) $\rightarrow$ `409 DUPLICATE_CAMPAIGN_CODE`; `end_date < start_date` $\rightarrow$ `400 VALIDATION_ERROR`; đóng đợt đã `CLOSED` $\rightarrow$ `409 ALREADY_CLOSED`; `ADMIN`/`TREASURER`/`BQT` gọi tạo/đóng đợt $\rightarrow$ `403 FORBIDDEN`.

#### UC-41

##### Tác nhân
Thủ quỹ (`TREASURER`), Kế toán (`ACCOUNTANT`), Cư dân (`RESIDENT` xem/tải phiếu của hộ mình).

##### Luồng xử lý chính
1. Nhân sự chọn đợt `ACTIVE`, tìm hộ `ACTIVE`, nhập `amount > 0`, hình thức đúng kênh (`TREASURER`: `CASH`/`BANK_TRANSFER`; `ACCOUNTANT`: `BANK_TRANSFER`), ghi chú và `reference_no` $\rightarrow$ `POST /api/v1/donations`.
2. Backend khóa chiến dịch, kiểm tra hộ `ACTIVE`, kiểm tra `Idempotency-Key`, sinh `voucher_no = "QT..."`, lưu `Donation (VALID)`, ghi `AuditLog` và trả `201 Created` (`200 OK` nếu replay idempotent).
3. Xuất phiếu xác nhận PDF qua `GET /donations/{id}/receipt` (hoặc `GET /portal/donations/{id}/receipt` phía cư dân).
4. Khi phát hiện sai sót, riêng `ACCOUNTANT` gọi `POST /api/v1/donations/{id}/cancel` kèm `cancel_reason` để hủy phiếu mà vẫn giữ nguyên chứng từ lịch sử.

##### Ngoại lệ
- Đợt `CLOSED` hoặc quá hạn $\rightarrow$ `409 CAMPAIGN_CLOSED` / `400 VALIDATION_ERROR`; hộ `INACTIVE` $\rightarrow$ `409 HOUSEHOLD_INACTIVE`; `ACCOUNTANT` chọn `CASH` hoặc `TREASURER` bấm hủy phiếu $\rightarrow$ `403 FORBIDDEN`.
- Đã hủy trước đó $\rightarrow$ `409 ALREADY_CANCELLED`; tải PDF của phiếu đã hủy $\rightarrow$ `409 DONATION_CANCELLED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Thu quy / Ke toan gui POST donations + Idempotency-Key] --> B{Quyen kenh & Ho ACTIVE & Chien dich ACTIVE chua het han?}
    B -- Sai kenh --> C1[403 FORBIDDEN]
    B -- CLOSED / Het han / Ho INACTIVE --> C2[409 CAMPAIGN_CLOSED / HOUSEHOLD_INACTIVE]
    B -- Hop le --> D[generate_next_document_no DONATION -> QT00000001]
    D --> E[Luu Donation VALID + AuditLog CREATE_DONATION]
    E --> F[Xuat PDF receipt hoac ACCOUNTANT huy kem cancel_reason]
```

### Dữ liệu xử lý
- **`donation_campaigns`**: `id`, `code` (`UK`), `name`, `description`, `start_date`, `end_date`, `status` (`ACTIVE` | `CLOSED`), `created_by`, `created_at`, `updated_at`.
- **`donations`**: `id`, `campaign_id`, `household_id`, `voucher_no` (`UK`, dạng `QT00000001`), `amount` (`> 0`), `donated_at`, `method` (`CASH` | `BANK_TRANSFER`), `reference_no`, `collected_by`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `note`, `created_at`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/donation-campaigns` (`BQT`, `ACCOUNTANT`, `TREASURER` — Thủ quỹ chỉ thấy `ACTIVE`), `POST /api/v1/donation-campaigns` (`ACCOUNTANT`), `POST /api/v1/donation-campaigns/{id}/close` (`ACCOUNTANT`).
- `GET /api/v1/donations` (`ACCOUNTANT`, `TREASURER`), `POST /api/v1/donations` (`TREASURER` `CASH`/`BANK_TRANSFER`; `ACCOUNTANT` chỉ `BANK_TRANSFER`), `GET /api/v1/donations/{id}/receipt` (`ACCOUNTANT`, `TREASURER`), `POST /api/v1/donations/{id}/cancel` (`ACCOUNTANT`).
- `GET /api/v1/portal/donation-campaigns`, `GET /api/v1/portal/donations`, `GET /api/v1/portal/donations/{id}/receipt` (`RESIDENT`).

### Thiết kế giao diện
- **Màn hình Quỹ đóng góp tự nguyện (`/donations`)**: Mở cho `ACCOUNTANT`, `TREASURER` và `BQT` (chế độ xem đợt vận động); ẩn nút tạo/đóng đợt với không phải `ACCOUNTANT`, ẩn chọn `CASH` với `ACCOUNTANT`, ẩn nút hủy phiếu với `TREASURER`; tích hợp tải/in phiếu xác nhận PDF.
- **Cổng cư dân (`/portal`, tab Đợt vận động quỹ)**: Dành cho `RESIDENT`, xem tổng hợp đợt công khai cùng lịch sử đóng góp và tải phiếu PDF của riêng hộ mình.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-40.1..40.3`, `AC-41.1..41.6` và `Ma trận R15/R16/R17` qua unit tests và integration tests PostgreSQL 15+ (tách biệt khỏi công nợ, chặn `ADMIN`, SoD kênh thu/hủy giữa `TREASURER` và `ACCOUNTANT`, chống rò rỉ dữ liệu hộ khác trên Portal).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Bảo mật | Chưa có đặc tả chính thức cho phân hệ quản lý đợt vận động và phiếu thu đóng góp tự nguyện; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API. | Thiết lập đặc tả ban đầu cho cụm Quỹ Đóng góp Tự nguyện (`US-40`, `US-41`), quy định tách biệt dữ liệu quyên góp khỏi hóa đơn công nợ bắt buộc và áp dụng cách ly bảo mật cho cư dân (`WL-026`). | `US-40`, `US-41` |
| Bề mặt API | — | Định nghĩa các thành phần triển khai chính gồm `models/donation.py`, `schemas/donation.py`, `routers/donations.py`, endpoint `/portal/donation-campaigns`, màn hình `DonationsPage.tsx` và tab `campaigns` trên `PortalPage.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua rà soát thiết kế và kiểm thử tích hợp Backend, phát hiện `create_donation` chưa bắt ngoại lệ `IntegrityError` quanh thao tác lưu và hoàn tất giao dịch CSDL, đồng thời docstring hàm `generate_next_document_no` ghi sai tiền tố mẫu `'QD'` thay cho `'QT'` (`BUG_BE_US_41_DONATION_CONFLICT_04`). | Bổ sung xử lý `try/except IntegrityError` trả về `409 CONFLICT` trong `routers/donations.py` để bảo vệ toàn vẹn giao dịch khi ghi nhận phiếu thu và nhật ký kiểm toán dưới tranh chấp đồng thời. | `BUG_BE_US_41_DONATION_CONFLICT_04` |
| Phạm vi kiểm thử | — | Hiệu chỉnh docstring tiền tố mẫu thành `'QT00000001'` trong `models/payment.py` cho đúng chuẩn bộ sinh mã `DocumentCounter`, đồng thời bổ sung kịch bản kiểm thử xung đột trong `test_us40_41_donations.py`. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Đặc tả cần được rà soát đối chiếu nhất quán giữa `DonationsPage.tsx`, `PortalPage.tsx`, `donations.py`, `portal.py` và làm rõ ranh giới phạm vi Sprint 3 trước khi nghiệm thu. | chốt phiên bản tài liệu Đặc tả cụm Quỹ Đóng góp Tự nguyện cho giai đoạn nghiệm thu cuối Sprint 3, tách bạch rõ báo cáo quyết toán phường (`US-42`) thuộc phạm vi Sprint 4. | `US-42` |
| Bảo mật | — | Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-40`, `US-41`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc bảo mật `WL-026` và bộ kiểm thử tích hợp `test_us40_41_donations.py`. | `US-40`, `US-41` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Cấp quyền `ADMIN` trên toàn cụm quỹ và cho `TREASURER` hủy phiếu hoặc thấy cả đợt `CLOSED`, giữ trạng thái `DRAFT` không tồn tại trên DB, chưa ràng buộc kênh `BANK_TRANSFER` cho `ACCOUNTANT`, `HOUSEHOLD_INACTIVE`, `Idempotency-Key`, hết hạn `end_date` và chưa đặc tả `GET /donations/{id}/receipt`, `GET /portal/donations`, `GET /portal/donations/{id}/receipt`. | Chuẩn hóa RBAC 5 vai trò theo `Ma trận R15/R16/R17`: chặn `ADMIN` (`403`), `BQT` chỉ xem đợt vận động, `ACCOUNTANT` tạo/đóng đợt và hủy phiếu (chỉ nhập đóng góp `BANK_TRANSFER`), `TREASURER` chỉ thấy đợt `ACTIVE`, tạo đóng góp tại quầy và bị chặn hủy phiếu (`AC-41.5`). | `AC-41.5` |
| Idempotency | — | Bỏ trạng thái `DRAFT` (chỉ dùng `ACTIVE` \| `CLOSED`), bổ sung `GET /donations/{id}/receipt`, `GET /portal/donations`, `GET /portal/donations/{id}/receipt` (`AC-41.2`, `AC-41.3`, `AC-41.6`), `Idempotency-Key`, kiểm tra hộ `ACTIVE`, `end_date` và dọn nội dung code-first/thuật ngữ cũ. | `AC-41.2`, `AC-41.3`, `AC-41.6` |
