# Đặc tả cụm Đơn giá Miễn giảm Phí

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Đơn giá và Miễn giảm Phí (`US-14`, `US-15`, `US-16`) thuộc Sprint 2 (`02/11/2026 - 13/11/2026` theo kế hoạch `Plan.pdf`; triển khai trên Git từ `23/11/2026` đến `27/11/2026` và đồng bộ OpenAPI đến `13/12/2026`), mở rộng phân hệ Danh mục khoản thu từ Sprint 1 bằng lịch sử biến động đơn giá theo ngày hiệu lực và quy trình tạo/phê duyệt/thu hồi chính sách miễn giảm phí cho từng hộ gia đình.

- `US-14`: Xem lịch sử đơn giá và thiết lập đơn giá mới kèm `effective_from`; tự động khép `effective_to` của đơn giá đang mở ngay vào ngày liền trước để kỳ thu cũ giữ nguyên snapshot lịch sử.
- `US-15`: Cấu hình chính sách miễn giảm theo hộ (`household_id`), khoản thu (`fee_type_id`), loại giảm (`PERCENT` hoặc `AMOUNT`), mức giảm và thời hạn hiệu lực (`valid_from` - `valid_to`), chống chồng lấn thời gian và chặn miễn giảm vượt mức phí gốc.
- `US-16`: Tra cứu, lọc danh sách hộ được hưởng miễn giảm kèm số quyết định (`decision_no`), lý do, người phê duyệt (`approved_by` lấy từ JWT) và thu hồi chính sách miễn giảm không xóa cứng.

### Kiến trúc áp dụng
- **Effective-Dated Pricing History**: Bảng `fee_rates` lưu nhiều mốc giá không giao nhau nhờ tầng logic router `fee_types.py` kết hợp ràng buộc loại trừ PostgreSQL (`EXCLUDE USING gist` trên daterange `[effective_from, COALESCE(effective_to, 'infinity')]`), buộc thực hiện `UPDATE` khép đơn giá cũ và `db.flush()` trước khi `INSERT` đơn giá mới.
- **Role-Derived Approval & Conflict Guard**: `POST /api/v1/fee-exemptions` lấy `approved_by = current_user.id`, kiểm tra trạng thái `ACTIVE` của khoản thu, đối chiếu mức giảm `AMOUNT` với đơn giá hiện hành cho phí `PER_HOUSEHOLD`, kiểm tra chồng lấn `[valid_from, valid_to]` ở trạng thái `ACTIVE` và ghi `AuditLog` (`CREATE_FEE_RATE`, `CREATE_EXEMPTION`, `REVOKE_EXEMPTION`).
- **UI Modal + Management Page Separation**: Quản trị đơn giá tích hợp thành modal lịch sử đơn giá nội tuyến (`ratesModalOpen`) ngay trên `FeeCatalogPage.tsx` (`/fee-catalog`), còn chính sách miễn giảm đặt tại màn hình riêng `/fee-exemptions` (`FeeExemptionsPage.tsx`).

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `or_`, `IntegrityError`), Pydantic 2.14.2 (`FeeRateCreate`, `FeeRate`, `ExemptionCreate`, `FeeExemption`, `FeeExemptionPage`, `math.isfinite`).
- **Database**: PostgreSQL 16 (bảng `fee_types`, `fee_rates`, `fee_exemptions`, `households`, `audit_logs`); SQLite `:memory:` cho suite `pytest`.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `FeeCatalogPage.tsx`, `FeeExemptionsPage.tsx`, `ApiClient`.

### Danh sách User Story

#### US-14

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) hoặc Ban Quản Trị (`ADMIN`) cần cập nhật đơn giá mới theo ngày hiệu lực và xem lịch sử giá của từng khoản thu để các kỳ đã chốt trước đó không bị tính lại theo giá mới.

##### Tiêu chí nghiệm thu
- `AC-14.1`: Lưu bảng `fee_rates` theo `effective_from`/`effective_to`; đơn giá hiện hành (`effective_to IS NULL`) tự động khép về `req.effective_from - 1 day`; kỳ thu cũ giữ nguyên snapshot; ghi nhận `AuditLog` (`CREATE_FEE_RATE`).
- Từ chối bằng HTTP `409 RATE_OVERLAP` nếu ngày hiệu lực mới nhỏ hơn hoặc bằng ngày bắt đầu đơn giá đang mở hoặc giao nhau với mốc đơn giá lịch sử.
- Không chấp nhận số âm, giá trị `bool` hoặc số thập phân lẻ cho `unit_price`.

#### US-15

##### Mô tả nhu cầu
Kế toán cần thiết lập mức miễn giảm theo phần trăm (`%`) hoặc số tiền (`VNĐ`) cho từng hộ gia đình chính sách theo từng khoản thu và khoảng thời gian xác định.

##### Tiêu chí nghiệm thu
- `AC-15.1`: Cho phép gắn mức miễn giảm theo `household_id`, `fee_type_id`, `discount_type`, `discount_value`, `valid_from`, `valid_to`; nếu `discount_type = PERCENT` bắt buộc `0 < discount_value <= 100`; nếu là khoản thu `PER_HOUSEHOLD` dạng `AMOUNT` thì `discount_value` không được vượt quá đơn giá hiệu lực tại `valid_from` (khi chạy tính phí cũng giới hạn `min(gross, discount)`).
- Chặn tạo miễn giảm cho khoản thu `INACTIVE` (`400 VALIDATION_ERROR`) và chặn chồng lấn thời gian với miễn giảm đang `ACTIVE` (`409 EXEMPTION_OVERLAP`).

#### US-16

##### Mô tả nhu cầu
Ban Quản Trị và Kế toán cần tra cứu danh sách hộ đang được miễn giảm phí kèm lý do, số quyết định, người phê duyệt và có thể thu hồi chính sách khi hết điều kiện ưu đãi.

##### Tiêu chí nghiệm thu
- `AC-16.1`: Hiển thị rõ lý do (`reason`), số văn bản (`decision_no`), `approved_by` (tự lấy từ người tạo hợp lệ) và trạng thái (`ACTIVE`/`REVOKED`).
- Thu hồi chính sách qua `POST /api/v1/fee-exemptions/{id}/revoke` chuyển trạng thái sang `REVOKED` (không xóa cứng), trả `409 ALREADY_REVOKED` nếu đã thu hồi trước đó và ghi `AuditLog (REVOKE_EXEMPTION)`.

### Đặc tả Use Case

#### UC-14

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Tại `/fee-catalog`, người dùng bấm biểu tượng xem đơn giá của một khoản thu $\rightarrow$ mở modal lịch sử đơn giá (`ratesModalOpen`).
2. Giao diện gọi song song `GET /api/v1/fee-types/{id}` và `GET /api/v1/fee-types/{id}/rates`.
3. Khi người dùng nhập đơn giá mới `unit_price >= 0` và `effective_from` rồi bấm áp dụng, `ApiClient.createFeeRate` gửi `POST /api/v1/fee-types/{id}/rates`.
4. Backend kiểm tra tồn tại `FeeType`, kiểm tra `unit_price >= 0`, truy vấn toàn bộ `FeeRate` hiện có và kiểm tra chồng lấn trước khi ghi.
5. Nếu có `active_rate` (`effective_to IS NULL`), Backend gán `active_rate.effective_to = req.effective_from - timedelta(days=1)` và gọi `db.flush()` trước khi thêm `FeeRate` mới (`effective_to = None`).
6. Ghi `AuditLog (CREATE_FEE_RATE)`, commit transaction, trả `201 Created` với `FeeRate` mới.

##### Ngoại lệ
- Khoản thu không tồn tại $\rightarrow$ HTTP `404 NOT_FOUND`.
- Trùng hoặc chồng lấn ngày hiệu lực $\rightarrow$ HTTP `409 RATE_OVERLAP`.
- `unit_price` âm, `bool` hoặc không phải số nguyên hợp lệ $\rightarrow$ HTTP `400 VALIDATION_ERROR`.

#### UC-15

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người dùng mở `/fee-exemptions`, bấm `Tạo chính sách miễn giảm`.
2. Chọn hộ gia đình, khoản thu, hình thức `PERCENT` hoặc `AMOUNT`, giá trị giảm, `valid_from`, tùy chọn `valid_to`, `decision_no` và `reason`.
3. Backend xác nhận `Household` và `FeeType` tồn tại (`fee_type.status == 'ACTIVE'`), kiểm tra quy tắc trần giảm giá và không chồng lấn ngày ở trạng thái `ACTIVE`.
4. Lưu `FeeExemption` với `approved_by = current_user.id`, `status = 'ACTIVE'`, ghi `AuditLog (CREATE_EXEMPTION)` và trả `201 Created`.

##### Ngoại lệ
- Hộ hoặc khoản thu không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Khoản thu đang `INACTIVE`, `valid_to < valid_from`, `% > 100`, hoặc `AMOUNT` vượt đơn giá `PER_HOUSEHOLD` $\rightarrow$ `400 VALIDATION_ERROR`.
- Chồng lấn hiệu lực với bản ghi `ACTIVE` cùng hộ và khoản thu $\rightarrow$ `409 EXEMPTION_OVERLAP`.

#### UC-16

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Người dùng lọc danh sách miễn giảm theo `household_id`, `fee_type_id`, `status` (`GET /api/v1/fee-exemptions`).
2. Để dừng chính sách còn hiệu lực, người dùng bấm thu hồi và xác nhận gửi `POST /api/v1/fee-exemptions/{id}/revoke`.
3. Backend kiểm tra bản ghi tồn tại và chưa `REVOKED`, cập nhật `status = 'REVOKED'`, ghi `AuditLog (REVOKE_EXEMPTION)` và trả `200 OK`.

##### Ngoại lệ
- Bản ghi không tồn tại $\rightarrow$ `404 NOT_FOUND`.
- Chính sách đã bị thu hồi trước đó $\rightarrow$ `409 ALREADY_REVOKED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Ke toan gui POST fee-types id rates] --> B{FeeType ton tai va unit_price nguyen khong am}
    B -- Khong --> C[Tra 404 hoac 400 VALIDATION_ERROR]
    B -- Co --> D{Co chong lan ngay hieu luc voi FeeRate cu}
    D -- Co --> E[Tra 409 RATE_OVERLAP]
    D -- Khong --> F[UPDATE active_rate.effective_to va flush]
    F --> G[INSERT FeeRate moi + AuditLog CREATE_FEE_RATE]
    G --> H[COMMIT va tra 201 Created]
```

### Dữ liệu xử lý
- **`fee_rates`**: `id`, `fee_type_id` (`FK -> fee_types.id`), `unit_price`, `effective_from`, `effective_to` (nullable), `created_by`, `created_at`.
- **`fee_exemptions`**: `id`, `household_id` (`FK -> households.id`), `fee_type_id` (`FK -> fee_types.id`), `discount_type` (`PERCENT` | `AMOUNT`), `discount_value`, `reason`, `decision_no` (`text` trên `01_schema.sql` / `String(100)` trên ORM), `approved_by` (`FK -> users.id`), `valid_from`, `valid_to` (nullable), `status` (`ACTIVE` | `REVOKED`), `created_at`, `updated_at`.

### Hợp đồng API
Đường dẫn và phương thức tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md); lưu ý riêng phản hồi `404 NOT_FOUND` và `409 EXEMPTION_OVERLAP` ở `POST /api/v1/fee-exemptions` do router cài đặt chi tiết hơn khai báo tối giản trên `openapi.yaml`:
- `GET /api/v1/fee-types/{id}/rates`: Quyền `ADMIN`, `ACCOUNTANT`; trả `List[FeeRate]`.
- `POST /api/v1/fee-types/{id}/rates`: Quyền `ADMIN`, `ACCOUNTANT`; body `FeeRateCreate`, trả `201 Created` (`FeeRate`) hoặc `409 RATE_OVERLAP`.
- `GET /api/v1/fee-exemptions`: Quyền `ADMIN`, `ACCOUNTANT`; query `page`, `page_size`, `household_id`, `fee_type_id`, `status`; trả `FeeExemptionPage`.
- `POST /api/v1/fee-exemptions`: Quyền `ADMIN`, `ACCOUNTANT`; body `ExemptionCreate`, trả `201 Created` (`FeeExemption`) hoặc `409 EXEMPTION_OVERLAP`.
- `POST /api/v1/fee-exemptions/{id}/revoke`: Quyền `ADMIN`, `ACCOUNTANT`; trả `200 OK` (`FeeExemption`) hoặc `409 ALREADY_REVOKED`.

### Thiết kế giao diện
- **Modal Lịch sử đơn giá trong `FeeCatalogPage.tsx` (`/fee-catalog`)**: Biểu mẫu thêm đơn giá mới (`unit_price`, `effective_from`) kèm chú thích tự khép đơn giá cũ và bảng lịch sử hiển thị badge `Đang mở hiệu lực` / `Đã khép kỳ`.
- **Màn hình Chính sách miễn giảm (`/fee-exemptions` — `FeeExemptionsPage.tsx`)**: Bộ lọc theo hộ gia đình, khoản thu và trạng thái; bảng phân trang `PAGE_SIZE = 20`; nút thao tác `Thu hồi` và modal `Tạo chính sách miễn giảm phí` (tự động đổi nhãn/placeholder theo `PERCENT`/`AMOUNT`).

### Tiêu chuẩn hoàn thành
- Toàn bộ `29` ca trong `test_us14_fee_rates.py` và `43` ca trong `test_us15_fee_exemptions.py` đều `passed`.
- Ràng buộc khép đơn giá trước khi chèn hoạt động đúng trên cả SQLite test và PostgreSQL `EXCLUDE USING gist`; không dùng xóa cứng cho cả đơn giá lẫn miễn giảm.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có chức năng quản lý lịch sử đơn giá theo ngày hiệu lực (`US-14`) và chính sách miễn giảm phí (`US-15`, `US-16`).

#### Nội dung mới
- Thiết lập mô hình `FeeRate` và các endpoint `GET/POST /api/v1/fee-types/{id}/rates` quản lý lịch sử đơn giá theo khoảng hiệu lực (`effective_from`, `effective_to`), tự động khép đơn giá đang mở khi phát hành giá mới.
- Thiết lập mô hình `FeeExemption` và router `fee_exemptions.py` (`GET/POST /api/v1/fee-exemptions`, `POST /api/v1/fee-exemptions/{id}/revoke`) phục vụ tạo, tra cứu và thu hồi chính sách miễn giảm phí.

### v1.1

#### Nội dung cũ
- Qua rà soát tích hợp phát hiện `fee_types.py` và `fee_exemptions.py` còn truyền trực tiếp `request.client.host` chưa qua `sanitize_ip_address` khi ghi `AuditLog`, đồng thời mô hình `FeeType` chưa khai báo khóa ngoại `ServiceProvider` hay kiểm tra `provider_id` tồn tại (`BUG_BE_US_12_PROVIDER_FK_01`, `BUG_BE_US_04_IMPORT_IP_INET_02`).

#### Nội dung mới
- Bổ sung `sanitize_ip_address` cho các thao tác ghi `AuditLog` trong `fee_types.py` và `fee_exemptions.py`.
- Khai báo `ServiceProvider` với khóa ngoại `FeeType.provider_id`, bổ sung kiểm tra tồn tại nhà cung cấp khi tạo/sửa khoản thu và bắt `IntegrityError` $\rightarrow$ `409 DUPLICATE_FEE_CODE`.

### v1.2

#### Nội dung cũ
- Chưa có giao diện Frontend cho `US-14`, `US-15`, `US-16` kết nối API thực tế; trước đó mới có giao diện phác thảo cục bộ ban đầu sử dụng dữ liệu tĩnh.

#### Nội dung mới
- Xây dựng hoàn chỉnh modal lịch sử đơn giá trên `FeeCatalogPage.tsx` và màn hình `FeeExemptionsPage.tsx` (`PAGE_SIZE = 20`) thay thế giao diện phác thảo cục bộ ban đầu.
- Kết nối đầy đủ các phương thức `ApiClient.getFeeRates`, `createFeeRate`, `getFeeExemptions`, `createFeeExemption` và `revokeFeeExemption`.

### v1.3

#### Nội dung cũ
- `FeeCatalogPage.tsx` chưa gắn liên kết nhà cung cấp thu hộ và khi chỉnh sửa khoản thu chưa hỗ trợ gỡ `provider_id: null`.

#### Nội dung mới
- Trong giai đoạn Sprint 3, bổ sung chọn `activeProviders` trên `FeeCatalogPage`, đặt lại state form tạo mới sau khi lưu, cho phép gửi `provider_id: null` và kiểm tra `provider.is_active` ở Backend.
- Hoàn thiện rà soát đặc tả cuối Sprint, đồng bộ với `docs/openapi.yaml`, lược đồ CSDL (`fee_rates`, `fee_exemptions`) và bộ kiểm thử tích hợp (`test_us14_fee_rates.py`, `test_us15_fee_exemptions.py`).
