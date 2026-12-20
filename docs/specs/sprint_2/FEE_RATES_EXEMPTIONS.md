# Đặc tả cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
`v2.1`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Đơn giá, Chu kỳ và Miễn giảm Phí (`US-14`, `US-15`, `US-16`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026`), mở rộng phân hệ Danh mục khoản thu từ Sprint 1 bằng cấu hình đơn giá theo ngày hiệu lực (hỗ trợ đồng giá và biểu giá bậc thang cho tiện ích), cấu hình chu kỳ/hạn nộp kèm đánh dấu quá hạn (`OVERDUE`) và quy trình đề xuất – phê duyệt – thu hồi chính sách miễn giảm phí cho từng Hộ theo kiểm soát chéo SoD.

- `US-14`: Cấu hình 5 phương thức tính (`PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `PER_VEHICLE` cho phí gửi xe trong kỳ thu, `METERED` cho thu hộ điện/nước tách kỳ thu theo `D-14`), xem lịch sử đơn giá và thiết lập đơn giá mới kèm `effective_from` (`unit_price` hoặc `tier_rates` theo `AC-38.3`, `D-15`); tự động khép `effective_to` của đơn giá đang mở vào ngày liền trước để bảo toàn snapshot kỳ cũ.
- `US-15`: Cấu hình chu kỳ thu (`MONTHLY`, `QUARTERLY`, `YEARLY`) và ngày hạn nộp (`due_day` trên khoản thu, `due_date` trên kỳ thu/giấy báo) để lập kỳ thu đúng hạn và đánh dấu trạng thái **Quá hạn (`OVERDUE`)** kèm số ngày quá hạn (`days_overdue`) trên danh sách công nợ & giấy báo (`AC-15.1`, `AC-15.2`).
- `US-16`: Lập đề xuất (`ACCOUNTANT` $\rightarrow$ `PENDING`, bắt buộc `decision_no`), phê duyệt (`BQT` $\rightarrow$ `ACTIVE`), tra cứu (`BQT`, `ACCOUNTANT`) và thu hồi (`BQT` kèm lý do bắt buộc $\rightarrow$ `REVOKED`) chính sách miễn giảm cho từng Hộ (`%` hoặc số tiền cố định) không xóa cứng (`Ma trận R9`).

### Kiến trúc áp dụng
- **Effective-Dated Pricing History (`US-14`)**: Bảng `fee_rates` lưu nhiều mốc giá không giao nhau nhờ logic kiểm tra chồng lấn kết hợp ràng buộc loại trừ PostgreSQL (`EXCLUDE USING gist` trên khoảng ngày `[effective_from, COALESCE(effective_to, 'infinity')]`), buộc cập nhật khép đơn giá cũ và `flush()` trước khi chèn đơn giá mới. Hỗ trợ cả đơn giá đồng giá (`unit_price IS NOT NULL`) lẫn biểu giá bậc thang (`tier_rates` không rỗng, `unit_price IS NULL`).
- **Two-Step SoD Exemption Workflow (`US-16`, `Ma trận R9`)**: Phân tách rõ người lập và người phê duyệt:
  1. `ACCOUNTANT` tạo đề xuất miễn giảm (`POST /api/v1/fee-exemptions`) gắn `created_by = current_user.id`, trạng thái khởi tạo **`PENDING`**, `approved_by = null`.
  2. `BQT` phê duyệt (`POST /api/v1/fee-exemptions/{id}/approve`) chuyển sang **`ACTIVE`** (`approved_by = current_user.id`, `approved_at = now()`) hoặc thu hồi (`POST /api/v1/fee-exemptions/{id}/revoke`, bắt buộc `reason`) chuyển sang **`REVOKED`** (`revoked_by`, `revoked_at`, `revoke_reason`).
  3. Kiểm tra chồng lấn `[valid_from, valid_to]` trên các bản ghi có `status IN ('PENDING', 'ACTIVE')` (`AC-16.5`); ghi `AuditLog` ở mọi bước (`CREATE_FEE_RATE`, `CREATE_EXEMPTION`, `APPROVE_EXEMPTION`, `REVOKE_EXEMPTION`). **`ADMIN` bị chặn `403 FORBIDDEN`** trên toàn cụm.
- **Chu kỳ & Trạng thái Quá hạn (`US-15`, `D-09`)**: Dùng thống nhất 4 trạng thái thanh toán `UNPAID` (*Chưa nộp*), `PARTIAL` (*Nộp một phần*), `PAID` (*Đã nộp đủ*) và `OVERDUE` (*Quá hạn*, khi `due_date < current_date` và còn số tiền chưa nộp, tính kèm `days_overdue`).

### Công nghệ áp dụng
- **Backend**: Python, FastAPI, SQLAlchemy ORM (`FeeType`, `FeeRate`, `FeeExemption`, `Household`, `AuditLog`), Pydantic (`FeeRateCreate`, `FeeTierRate`, `FeeRate`, `ExemptionCreate`, `ExemptionRevoke`, `FeeExemption`, `FeeExemptionPage`).
- **Database**: PostgreSQL 15+ (`fee_types`, `fee_rates` có `tier_rates JSONB` + `EXCLUDE USING gist`, `fee_exemptions` với `status IN ('PENDING', 'ACTIVE', 'EXPIRED', 'REVOKED')`, `audit_logs`).
- **Frontend**: React, TypeScript, modal lịch sử đơn giá trên Danh mục khoản thu (`/fee-catalog`) và màn hình Chính sách miễn giảm (`/fee-exemptions`).

### Danh sách User Story

#### US-14

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần cấu hình 5 phương thức tính (`m²`, đầu người, cố định hộ, phương tiện cho gửi xe và chỉ số tiêu thụ cho thu hộ tách biệt kỳ thu) cùng đơn giá/biểu giá theo ngày hiệu lực để áp dụng đúng mức giá theo từng giai đoạn mà không làm sai lệch kỳ trước, trong khi `BQT` có quyền xem để đối chiếu.

##### Tiêu chí nghiệm thu
- `AC-14.1`..`AC-14.4`: Tính đúng theo diện tích $\text{m}^2$ (vd `70 m² × 7.000 đ = 490.000 đ`; `85 m² × 5.000 đ = 425.000 đ`); đơn giá hiệu lực từ `01/01` chỉ áp dụng cho kỳ từ `01/01` trở đi, kỳ trước `01/01` giữ nguyên đơn giá cũ; đơn giá mới (`effective_to IS NULL`) tự động khép đơn giá đang mở về `effective_from - 1 day`, từ chối `409 RATE_OVERLAP` nếu chồng lấn và ghi `AuditLog (CREATE_FEE_RATE)`.
- `AC-14.5`: Khoản thu cố định theo hộ (`PER_HOUSEHOLD`) tính đúng `1` lần đơn giá không phụ thuộc số nhân khẩu.
- `AC-14.6`: Khoản thu theo đầu người (`PER_PERSON`) tính theo số nhân khẩu thường trú đang cư trú hợp lệ (`THUONG_TRU`, `TAM_VANG`, loại trừ chuyển đi/qua đời và không gộp khách tạm trú `T-05`).
- Hỗ trợ cấu hình đơn giá đồng giá (`unit_price >= 0`, không nhận số âm/`bool`/thập phân) hoặc biểu giá bậc thang (`tier_rates`) cho tiện ích (`D-15`, `AC-38.3`).

#### US-15

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) cần thiết lập chu kỳ thu (`MONTHLY`, `QUARTERLY`, `YEARLY`) và hạn nộp (`due_day`) cho từng khoản thu để phát hành kỳ thu đúng hạn và hệ thống đánh dấu chính xác các khoản/giấy báo quá hạn (`BQT` và `ACCOUNTANT` cùng theo dõi).

##### Tiêu chí nghiệm thu
- `AC-15.1`: Lưu đúng chu kỳ thu (`MONTHLY`, `QUARTERLY`, `YEARLY`) và ngày hạn nộp (`due_day` `1..31` ở `FeeType`, `due_date` ở `BillingPeriod`) qua `/fee-types` và `/billing-periods`.
- `AC-15.2`: Khi khoản thu hoặc giấy báo đã qua ngày hạn nộp (`due_date`) mà vẫn còn số tiền chưa thanh toán, `GET /api/v1/invoices` và `GET /api/v1/reports/debt` hiển thị trạng thái **`OVERDUE` (Quá hạn)** kèm số ngày quá hạn (`days_overdue > 0`) cho `BQT` và `ACCOUNTANT`.

#### US-16

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) lập đề xuất miễn giảm phí kèm số quyết định và lý do; Ban quản trị (`BQT`) phê duyệt hoặc thu hồi chính sách miễn giảm kèm lý do bắt buộc nhằm bảo đảm kiểm soát chéo SoD minh bạch.

##### Tiêu chí nghiệm thu
- `AC-16.1`: Khi chính sách miễn giảm ở trạng thái `ACTIVE` trong thời hạn hiệu lực của kỳ thu, động cơ tính phí tự động giảm trừ (`PERCENT` hoặc `AMOUNT` không vượt phí gốc), hiển thị rõ lý do (`exemption_reason`) và tổng số tiền miễn giảm trong kỳ.
- `AC-16.2`: `POST /api/v1/fee-exemptions` (`ACCOUNTANT`) chỉ chấp nhận Hộ đang `ACTIVE` và Khoản thu đang `ACTIVE`, `discount_type = PERCENT` (`0 < value <= 100`) hoặc `AMOUNT` (không vượt đơn giá `PER_HOUSEHOLD` tại `valid_from`), bắt buộc `valid_from`, `reason`, `decision_no`; lưu trạng thái khởi tạo **`PENDING`**, ghi `created_by` và `AuditLog (CREATE_EXEMPTION)`.
- `AC-16.3`: `POST /api/v1/fee-exemptions/{id}/approve` (`BQT`) chuyển chính sách từ `PENDING` sang **`ACTIVE`**, ghi `approved_by`, `approved_at` và `AuditLog (APPROVE_EXEMPTION)`.
- `AC-16.4`: `POST /api/v1/fee-exemptions/{id}/revoke` (`BQT`, bắt buộc `reason` trong `ExemptionRevoke`) chuyển chính sách `ACTIVE` sang **`REVOKED`** (không áp dụng cho kỳ thu sau), ghi `revoked_by`, `revoked_at`, `revoke_reason` và `AuditLog (REVOKE_EXEMPTION)`; từ chối `409 INVALID_EXEMPTION_STATUS` / `ALREADY_REVOKED` nếu trạng thái không hợp lệ.
- `AC-16.5`: Nếu cùng Hộ và Khoản thu đã có bản ghi miễn giảm ở trạng thái **`PENDING` hoặc `ACTIVE`** giao với khoảng `[valid_from, valid_to]`, từ chối bằng `409 EXEMPTION_OVERLAP`.

### Đặc tả Use Case

#### UC-14

##### Tác nhân
Kế toán (`ACCOUNTANT` — tạo/xem), Ban quản trị (`BQT` — chỉ xem).

##### Luồng xử lý chính
1. Tại `/fee-catalog`, người dùng mở xem lịch sử đơn giá của một khoản thu (`GET /api/v1/fee-types/{id}` và `GET /api/v1/fee-types/{id}/rates`).
2. Để phát hành mức giá mới, `ACCOUNTANT` nhập `effective_from` kèm đơn giá đồng giá (`unit_price >= 0`) hoặc các bậc thang (`tier_rates`), rồi gửi `POST /api/v1/fee-types/{id}/rates`.
3. Backend kiểm tra tồn tại `FeeType`, kiểm tra hợp lệ `unit_price` hoặc dãy `tier_rates` (không âm, ngưỡng liền mạch), kiểm tra chồng lấn `effective_from` với lịch sử `FeeRate`.
4. Nếu có `active_rate` (`effective_to IS NULL`), khép `active_rate.effective_to = req.effective_from - 1 day` và `flush()` trước khi chèn `FeeRate` mới.
5. Ghi `AuditLog (CREATE_FEE_RATE)`, commit và trả `201 Created` (`FeeRate`).

##### Ngoại lệ
- Vai trò không phải `ACCOUNTANT` (`BQT`, `ADMIN`, `TREASURER`, `RESIDENT`) gọi `POST` $\rightarrow$ `403 FORBIDDEN`.
- Khoản thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Trùng hoặc chồng lấn ngày hiệu lực $\rightarrow$ `409 RATE_OVERLAP`.
- Thiếu cả `unit_price` và `tier_rates`, giá âm hoặc sai định dạng $\rightarrow$ `400 VALIDATION_ERROR`.

#### UC-15 & UC-16

##### Tác nhân
Kế toán (`ACCOUNTANT` — lập đề xuất & xem), Ban quản trị (`BQT` — phê duyệt, thu hồi & xem).

##### Luồng xử lý chính
1. Người dùng truy cập `/fee-exemptions`, lọc danh sách theo `household_id`, `fee_type_id`, `status` (`PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`), `billing_period_id` (`GET /api/v1/fee-exemptions`).
2. `ACCOUNTANT` bấm *Lập đề xuất miễn giảm*, chọn Hộ `ACTIVE`, Khoản thu `ACTIVE`, loại giảm (`PERCENT`/`AMOUNT`), mức giảm, `valid_from`, `valid_to`, `decision_no` và `reason` $\rightarrow$ `POST /api/v1/fee-exemptions` tạo bản ghi ở trạng thái **`PENDING`**.
3. `BQT` xem các đề xuất `PENDING`, bấm **Phê duyệt** (`POST /api/v1/fee-exemptions/{id}/approve`) $\rightarrow$ Backend xác nhận trạng thái `PENDING`, kiểm tra không trùng `EXEMPTION_OVERLAP`, chuyển `status = 'ACTIVE'`, ghi `approved_by`, `approved_at` và `AuditLog (APPROVE_EXEMPTION)`.
4. Với bản ghi đang `ACTIVE`, `BQT` chọn **Thu hồi** kèm nhập lý do bắt buộc (`ExemptionRevoke.reason`) $\rightarrow$ `POST /api/v1/fee-exemptions/{id}/revoke` chuyển `status = 'REVOKED'`, ghi `revoked_by`, `revoked_at`, `revoke_reason` và `AuditLog (REVOKE_EXEMPTION)`.
5. Khi tra cứu công nợ (`GET /api/v1/reports/debt`) hoặc giấy báo (`GET /api/v1/invoices`), các khoản quá hạn chưa nộp đủ được đánh dấu `OVERDUE` kèm `days_overdue`.

##### Ngoại lệ
- Hộ hoặc khoản thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Hộ không `ACTIVE`, khoản thu `INACTIVE`, thiếu `decision_no`/`reason`, `valid_to < valid_from`, `% > 100`, hoặc `AMOUNT` vượt đơn giá `PER_HOUSEHOLD` $\rightarrow$ `400 VALIDATION_ERROR`.
- Chồng lấn khoảng hiệu lực với bản ghi `PENDING`/`ACTIVE` cùng hộ và khoản thu $\rightarrow$ `409 EXEMPTION_OVERLAP`.
- Phê duyệt bản ghi không ở `PENDING` hoặc thu hồi bản ghi không ở `ACTIVE` $\rightarrow$ `409 INVALID_EXEMPTION_STATUS` / `ALREADY_REVOKED`.
- `BQT` gọi `POST /fee-exemptions` tạo đề xuất, hoặc `ACCOUNTANT` gọi `/approve` hay `/revoke`, hoặc `ADMIN`/`TREASURER`/`RESIDENT` gọi bất kỳ endpoint nào $\rightarrow$ `403 FORBIDDEN`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[ACCOUNTANT lap de xuat POST fee-exemptions] --> B{Ho & Khoan thu ACTIVE, hop le & khong chong lan PENDING/ACTIVE}
    B -- Khong --> C[400 VALIDATION_ERROR / 409 EXEMPTION_OVERLAP]
    B -- Co --> D[Luu PENDING + AuditLog]
    D --> E[BQT phe duyet POST approve]
    E --> F{Dang PENDING & khong chong lan}
    F -- Co --> G[Chuyen ACTIVE + approved_by + approved_at + AuditLog]
    G --> H[BQT thu hoi kem reason POST revoke]
    H --> I[Chuyen REVOKED + revoked_by + revoke_reason + AuditLog]
```

### Dữ liệu xử lý
- **`fee_rates`**: `id`, `fee_type_id` (`FK -> fee_types.id`), `unit_price` (nullable khi dùng bậc thang), `tier_rates` (`JSONB`, nullable), `effective_from`, `effective_to` (nullable), `created_by`, `created_at`.
- **`fee_exemptions`**: `id`, `household_id` (`FK -> households.id`), `fee_type_id` (`FK -> fee_types.id`), `discount_type` (`PERCENT` | `AMOUNT`), `discount_value`, `reason`, `decision_no` (bắt buộc ở API), `created_by`, `approved_by`, `approved_at`, `valid_from`, `valid_to` (nullable), `status` (`PENDING` | `ACTIVE` | `EXPIRED` | `REVOKED`), `revoked_by`, `revoked_at`, `revoke_reason`, `created_at`, `updated_at`.

### Hợp đồng API
Tuân thủ đầy đủ đặc tả tại [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/fee-types/{id}/rates` (`BQT`, `ACCOUNTANT`): `200 OK` `FeeRate[]`; `404 NOT_FOUND`.
- `POST /api/v1/fee-types/{id}/rates` (`ACCOUNTANT`): `FeeRateCreate` (`unit_price` hoặc `tier_rates`) $\rightarrow$ `201 Created` (`FeeRate`); `400`, `404`, `409 RATE_OVERLAP`.
- `GET /api/v1/fee-exemptions` (`BQT`, `ACCOUNTANT`): Query `page`, `page_size`, `household_id`, `fee_type_id`, `status`, `billing_period_id` $\rightarrow$ `200 OK` `FeeExemptionPage`.
- `POST /api/v1/fee-exemptions` (`ACCOUNTANT`): `ExemptionCreate` (bắt buộc `decision_no`) $\rightarrow$ `201 Created` (`FeeExemption` `PENDING`); `400`, `404`, `409 EXEMPTION_OVERLAP`.
- `POST /api/v1/fee-exemptions/{id}/approve` (`BQT`): `200 OK` (`FeeExemption` `ACTIVE`); `404`, `409 INVALID_EXEMPTION_STATUS` / `EXEMPTION_OVERLAP`.
- `POST /api/v1/fee-exemptions/{id}/revoke` (`BQT`): `ExemptionRevoke` (`reason` bắt buộc) $\rightarrow$ `200 OK` (`FeeExemption` `REVOKED`); `400`, `404`, `409 ALREADY_REVOKED` / `INVALID_EXEMPTION_STATUS`.
- `GET /api/v1/reports/debt` (`BQT`, `ACCOUNTANT`): hỗ trợ `format=json|xlsx|pdf`, trả `DebtReport` gồm trạng thái `UNPAID`, `PARTIAL`, **`OVERDUE`** kèm `days_overdue` (`AC-15.2`).

### Thiết kế giao diện
- **Modal Lịch sử đơn giá trên Danh mục khoản thu (`/fee-catalog` — `FeeCatalogPage`)**: `ACCOUNTANT` thấy form thêm đơn giá mới (chuyển đổi linh hoạt giữa **Đơn giá đồng giá** `unit_price` và **Biểu giá bậc thang** `tier_rates` cho khoản thu tiện ích) kèm bảng lịch sử hiệu lực; **`BQT` chỉ xem** bảng lịch sử (ẩn form tạo mới).
- **Màn hình Chính sách miễn giảm (`/fee-exemptions` — `FeeExemptionsPage`)**: Bộ lọc theo Hộ, Khoản thu, Trạng thái (`PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`); bảng phân trang `PAGE_SIZE = 20` hiển thị đầy đủ lý do, số quyết định, người tạo/duyệt/thu hồi; phân tách rõ nút thao tác: **`ACCOUNTANT`** thấy nút *Lập đề xuất miễn giảm*, **`BQT`** thấy nút *Phê duyệt* (trên dòng `PENDING`) và *Thu hồi* kèm hộp thoại nhập lý do bắt buộc (trên dòng `ACTIVE`); vai trò khác bị chặn.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-14.1..14.6`, `AC-15.1..15.2`, `AC-16.1..16.5` và `Ma trận R8..R9` qua unit tests và integration tests PostgreSQL 15+ (`EXCLUDE USING gist` trên `fee_rates`, quy trình 2 bước `PENDING -> ACTIVE -> REVOKED`, kiểm soát SoD `ACCOUNTANT` vs `BQT` và chặn `ADMIN`).
- Không hard delete, kiểm tra `drift` khớp 100% [openapi.yaml](../../openapi.yaml).

### Sơ đồ trạng thái nghiệp vụ (`fee_exemptions`)

```mermaid
stateDiagram-v2
    [*] --> PENDING: POST /fee-exemptions (ACCOUNTANT)
    PENDING --> ACTIVE: POST /fee-exemptions/{id}/approve (BQT, SoD)
    ACTIVE --> EXPIRED: quá valid_to
    ACTIVE --> REVOKED: POST /fee-exemptions/{id}/revoke (BQT, kèm lý do)
    EXPIRED --> [*]
    REVOKED --> [*]
```

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `FeeRate` | Chưa có | Thiết lập model `FeeRate` và `GET/POST /api/v1/fee-types/{id}/rates`, tự khép giá cũ | `US-14` |
| `FeeExemption` | Chưa có | Thiết lập model `FeeExemption` và `fee_exemptions.py` (`GET/POST`, `/revoke`) | `US-15`, `US-16` |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Ghi nhận IP `AuditLog` | `fee_types.py` và `fee_exemptions.py` truyền `request.client.host` thô | Bọc `sanitize_ip_address` khi ghi `AuditLog` | `BUG_BE_US_04_IMPORT_IP_INET_02` |
| `ServiceProvider` / `FeeType.provider_id` | Chưa khai báo FK nhà cung cấp và chưa kiểm tra `provider_id` | Khai báo `ServiceProvider`, FK `FeeType.provider_id`, kiểm tra tồn tại khi tạo/sửa | `BUG_BE_US_12_PROVIDER_FK_01` |
| Mã lỗi trùng khoản thu | Chưa bắt `IntegrityError` | Bắt `IntegrityError` trả `409 DUPLICATE_FEE_CODE` | `BUG_BE_US_12_PROVIDER_FK_01` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Modal đơn giá & `FeeExemptionsPage.tsx` | Giao diện phác thảo cục bộ dùng dữ liệu tĩnh | Xây dựng modal lịch sử đơn giá trên `FeeCatalogPage.tsx` và `FeeExemptionsPage.tsx` (`PAGE_SIZE = 20`) | `US-14`, `US-15`, `US-16` |
| Tích hợp `ApiClient` | Chưa kết nối API thực tế | Kết nối `getFeeRates`, `createFeeRate`, `getFeeExemptions`, `createFeeExemption`, `revokeFeeExemption` | `US-14`, `US-15`, `US-16` |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `provider_id` trên `FeeCatalogPage.tsx` | Chưa chọn nhà cung cấp và chưa hỗ trợ gỡ `provider_id: null` | Thêm `activeProviders`, reset form sau lưu, cho phép `provider_id: null`, kiểm tra `provider.is_active` | Đồng bộ theo phiên bản |
| Đối chiếu cuối Sprint | Chưa rà soát đối chiếu cuối Sprint | Đối chiếu `docs/openapi.yaml`, `fee_rates`, `fee_exemptions`, `test_us14_fee_rates.py`, `test_us15_fee_exemptions.py` | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi `US-14` | Thiếu cấu hình biểu giá bậc thang `tier_rates` | Bổ sung đủ 5 phương thức tính, hỗ trợ `unit_price` đồng giá và `tier_rates` bậc thang | `US-14`, `US-38`, `D-15` |
| Phạm vi `US-15` | Gán nhầm miễn giảm sang `US-15`, bỏ sót chu kỳ/hạn nộp/`OVERDUE` | Đưa chu kỳ thu, hạn nộp và đánh dấu `OVERDUE` kèm `days_overdue` về `US-15` | `US-15`, `CR-BE-01` |
| Quy trình SoD `US-16` | Tạo 1 bước thành `ACTIVE` ngay, thiếu `/approve` | Đổi sang 2 bước: `ACCOUNTANT` tạo `PENDING` (`decision_no` bắt buộc) → `BQT` gọi `/approve` | `US-16`, `CR-DB-01`, `CR-BE-01` |
| `ExemptionRevoke.reason` | Thu hồi không bắt buộc `reason` | Bắt buộc nhập `reason` khi `BQT` gọi `/revoke` sang `REVOKED` | `AC-16.4`, `CR-BE-01` |
| RBAC `ADMIN` | Gán nhầm quyền ghi cho `ADMIN` | Chặn `ADMIN` trả `403 FORBIDDEN` trên toàn cụm | `CR-BE-01`, `CR-FE-01` |
| `EXEMPTION_OVERLAP` | Chỉ nêu kiểm tra trùng trên bản ghi `ACTIVE` | Mở rộng kiểm tra chồng lấn cho cả `PENDING` và `ACTIVE` | `AC-16.5`, `CR-BE-01` |
| Bộ lọc `billing_period_id` | Thiếu tham số lọc theo kỳ thu | Bổ sung query `billing_period_id` trên `GET /api/v1/fee-exemptions` | `CR-BE-01`, `docs/openapi.yaml` |
| `API_CONTRACT.md` | Còn tham chiếu `API_CONTRACT.md` | Đã gỡ tham chiếu | `CR-BE-01`, `CR-FE-01` |
| Thuật ngữ & văn phong | Còn phiên bản thư viện, tên file test và từ cũ | Chuẩn hóa `Hộ`/`Kỳ thu`/`Đã nộp đủ`/`Quá hạn`, gỡ dấu vết code-first | `CR-BE-01`, `CR-FE-01` |

### v2.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `stateDiagram-v2` (`fee_exemptions`) | Chỉ có `flowchart` luồng nghiệp vụ | Bổ sung sơ đồ trạng thái `PENDING → ACTIVE → EXPIRED / REVOKED` | `01_schema.sql`, `US-16` |
