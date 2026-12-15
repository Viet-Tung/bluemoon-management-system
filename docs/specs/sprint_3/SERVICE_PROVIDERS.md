# Đặc tả cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
v1.3

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhà cung cấp Thu hộ (`US-39`) thuộc Sprint 3 (`16/11/2026 - 27/11/2026` theo kế hoạch `Plan.pdf`; xây dựng giao diện ngày `07/12/2026`, triển khai Backend ngày `12/12/2026` và hoàn thiện gỡ liên kết ngày `13/12/2026`), quản lý danh mục đơn vị cung cấp dịch vụ tiện ích (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), gắn khoản thu hộ `is_pass_through = True` với `provider_id`, và tự động tổng hợp bảng đối soát chuyển trả tiền thu hộ theo từng kỳ thu (`provider_settlements`).

- `US-39`: Tạo và quản lý danh sách nhà cung cấp; liên kết hoặc gỡ liên kết khoản thu hộ với nhà cung cấp; tự động tổng hợp tiền thu hộ thực tế theo từng kỳ thu và xác nhận đối soát đã chuyển trả tiền cho nhà cung cấp (`RECONCILED`).

### Kiến trúc áp dụng
- **Pass-Through Account Segregation**: Khoản thu hộ gắn cờ `FeeType.is_pass_through = True` và `FeeType.provider_id` trỏ tới `service_providers.id`; mọi chứng từ đối soát theo kỳ thu gom vào bảng `provider_settlements` độc lập thay vì trộn lẫn với quỹ phí quản lý vận hành.
- **Credit-Aware Collection Sync**: Hàm `compute_pass_through_collections` sử dụng `compute_item_credit_breakdowns` từ `services/credit_allocation.py` để cộng đúng cả tiền mặt thu qua biên lai (`InvoiceItem.paid_amount`) lẫn phần công nợ thu hộ được bù trừ tự động bằng số dư có (`Invoice.credit_applied` phân bổ theo FIFO).
- **Safe Unlink Semantics (`model_fields_set`)**: Router `fee_types.py` kiểm tra `if "provider_id" in req.model_fields_set` (khớp `nullable: true` trong `openapi.yaml`) cho phép truyền `provider_id: null` để gỡ liên kết an toàn, đồng thời chặn gán nhà cung cấp `is_active = False`.

### Công nghệ áp dụng
- **Backend**: Python 3.14.2, FastAPI 0.162.0, SQLAlchemy 2.1.6 (`select`, `UniqueConstraint`, `with_for_update`), Pydantic 2.14.2 (`ServiceProviderCreate`, `ProviderSettlementReconcile`), service `credit_allocation.py`.
- **Database**: PostgreSQL 16 (bảng `service_providers`, `provider_settlements`, `fee_types`, `invoice_items`, `invoices`, `billing_periods`, `audit_logs`); SQLite `:memory:` cho kiểm thử.
- **Frontend**: React 19.3.1, TypeScript ~7.0.2, `ServiceProvidersPage.tsx`, `FeeCatalogPage.tsx`, `ApiClient`.

### Danh sách User Story

#### US-39

##### Mô tả nhu cầu
Kế toán (`ACCOUNTANT`) và Ban Quản Trị (`ADMIN`) cần quản lý danh mục nhà cung cấp điện/nước/internet, hạch toán riêng các khoản thu hộ theo từng đơn vị và chốt đối soát chuyển trả theo kỳ thu để bảo đảm minh bạch tài chính.

##### Tiêu chí nghiệm thu
- `AC-39.1`: Khai báo nhà cung cấp (`name`, `service_type` thuộc `ELECTRIC | WATER | INTERNET | OTHER`, `contact`); chỉ gắn `fee_types` tới `ServiceProvider` đang `is_active = True` và cho phép gỡ bằng `provider_id: null`.
- Khi gọi `GET /api/v1/provider-settlements`, hệ thống tự đồng bộ (`sync_provider_settlements`) theo cặp `(provider_id, billing_period_id)`: tạo mới ở trạng thái `PENDING` nếu chưa có, cập nhật `total_collected` nếu đang `PENDING`, và giữ nguyên snapshot nếu đã `RECONCILED`.
- Xác nhận đối soát qua `POST /api/v1/provider-settlements/{id}/reconcile` nhận `amount_remitted >= 0` (`ge=0` trên `ProviderSettlementReconcile` và `openapi.yaml`, không giới hạn `<= total_collected`), `remitted_date`, `note`; chuyển trạng thái `RECONCILED`, chặn chốt lặp (`409 ALREADY_RECONCILED`) và ghi `AuditLog (RECONCILE_PROVIDER_SETTLEMENT)`.

### Đặc tả Use Case

#### UC-39

##### Tác nhân
Ban Quản Trị (`ADMIN`), Kế toán (`ACCOUNTANT`).

##### Luồng xử lý chính
1. Mở `/service-providers` (`ServiceProvidersPage.tsx`), tạo mới nhà cung cấp ở tab `Danh sách Nhà cung cấp` (`POST /api/v1/service-providers`).
2. Tại `/fee-catalog`, gán khoản thu `is_pass_through = true` tới nhà cung cấp đang `is_active = true` (hoặc chọn bỏ liên kết gửi `provider_id: null`).
3. Sau khi cư dân nộp tiền ở quầy thu (hoặc hóa đơn được bù trừ bằng số dư có), kế toán chuyển sang tab `Đối soát thu hộ theo kỳ` trên `/service-providers`.
4. `GET /api/v1/provider-settlements` kích hoạt `sync_provider_settlements`, tính tổng thực thu từng cặp nhà cung cấp $\times$ kỳ thu và trả `ProviderSettlementPage`.
5. Kế toán bấm đối soát, nhập số tiền thực chuyển trả (`amount_remitted`), ngày chuyển (`remitted_date`) và ghi chú $\rightarrow$ `POST /api/v1/provider-settlements/{id}/reconcile`.
6. Backend khóa bản ghi bằng `.with_for_update()`, làm mới `total_collected` lần cuối, kiểm tra hợp lệ `amount_remitted`, lưu `RECONCILED`, ghi `AuditLog` và trả `200 OK`.

##### Ngoại lệ
- Chốt đối soát đã ở trạng thái `RECONCILED` $\rightarrow$ `409 ALREADY_RECONCILED`.
- Truyền `provider_id` không tồn tại hoặc `is_active = false` khi tạo/sửa `FeeType`, hoặc `amount_remitted < 0` / số `bool` / thập phân $\rightarrow$ `400 VALIDATION_ERROR`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Ke toan mo tab Doi soat -> GET provider-settlements] --> B[sync_provider_settlements]
    B --> C[compute_pass_through_collections tinh paid_amount + credit_applied FIFO]
    C --> D[Tao PENDING moi hoac cap nhat PENDING, giu nguyen RECONCILED]
    D --> E[Ke toan gui POST reconcile]
    E --> F{Dang PENDING va amount_remitted hop le}
    F -- Da RECONCILED --> G[Tra 409 ALREADY_RECONCILED]
    F -- Hop le --> H[Lam moi total_collected, dat RECONCILED + AuditLog]
```

### Dữ liệu xử lý
- **`service_providers`**: `id`, `name`, `service_type` (`ELECTRIC` | `WATER` | `INTERNET` | `OTHER`), `contact`, `is_active`.
- **`provider_settlements`**: `id`, `provider_id` (`FK -> service_providers.id`), `billing_period_id` (`FK -> billing_periods.id`), `total_collected`, `amount_remitted`, `remitted_date`, `status` (`PENDING` | `RECONCILED`), `note`, `created_by`, `created_at`, `updated_at`; khóa duy nhất `uq_provider_settlements_provider_period`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml) và [API_CONTRACT.md](../../API_CONTRACT.md):
- `GET /api/v1/service-providers`, `POST /api/v1/service-providers`: Quyền `ADMIN`, `ACCOUNTANT`.
- `GET /api/v1/provider-settlements`: Quyền `ADMIN`, `ACCOUNTANT`; query `page`, `page_size`, `provider_id`, `billing_period_id`, `status` (`PENDING`, `RECONCILED`).
- `POST /api/v1/provider-settlements/{id}/reconcile`: Quyền `ADMIN`, `ACCOUNTANT`; body `ProviderSettlementReconcile`, trả `ProviderSettlement`.
- Liên kết trên `fee_types`: `PATCH /api/v1/fee-types/{id}` hỗ trợ `provider_id: null` (`nullable: true`).

### Thiết kế giao diện
- **Màn hình Nhà cung cấp thu hộ (`/service-providers` — `ServiceProvidersPage.tsx`)**: Dành cho `ADMIN`, `ACCOUNTANT`, tổ chức thành 2 tab (`Danh sách Nhà cung cấp` và `Đối soát thu hộ theo kỳ`), bảng `PAGE_SIZE = 20`, modal `Thêm nhà cung cấp dịch vụ` và modal `Ghi nhận nộp lại nhà cung cấp`.
- **Liên thông trên `FeeCatalogPage.tsx` (`/fee-catalog`)**: Hiển thị badge `Thu hộ • <tên nhà cung cấp>` trong cột `Tên khoản thu`, chỉ nạp `activeProviders` trong danh sách chọn tạo/sửa và cảnh báo nếu nhà cung cấp gắn trước đó đã ngừng hoạt động.

### Tiêu chuẩn hoàn thành
- Bộ kiểm thử `test_us39_service_providers.py` (`13` ca) đạt 100% `passed`.
- Đảm bảo đối soát thu hộ khớp đồng bộ cả thanh toán tiền mặt và khấu trừ số dư có (`credit_applied`), cũng như cho phép gỡ liên kết `provider_id: null`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Đã có thực thể `ServiceProvider` cơ bản từ Sprint 2, nhưng chưa có đặc tả cho router quản lý nhà cung cấp thu hộ, bảng đối soát chuyển trả theo kỳ `provider_settlements` và giao diện nghiệp vụ đi kèm.

#### Nội dung mới
- Thiết lập đặc tả ban đầu cho cụm Nhà cung cấp Thu hộ (`US-39`), bổ sung thực thể `ProviderSettlement`, router `routers/service_providers.py` và kiểm tra ràng buộc `provider.is_active` trong `routers/fee_types.py`.
- Quy định màn hình quản lý đối soát `ServiceProvidersPage.tsx` và tích hợp chọn nhà cung cấp thu hộ trên `FeeCatalogPage.tsx`.

### v1.1

#### Nội dung cũ
- Qua rà soát hạch toán đối soát và kiểm thử tích hợp Backend, phát hiện `sync_provider_settlements` chỉ cộng `InvoiceItem.paid_amount`, dẫn đến thiếu phần công nợ thu hộ đã được bù trừ từ `Invoice.credit_applied` (`BUG_BE_US_19_CREDIT_FIFO_01`).

#### Nội dung mới
- Tách hàm trợ giúp `compute_pass_through_collections` gọi `compute_item_credit_breakdowns` từ `services/credit_allocation.py` dùng chung cho cả `sync_provider_settlements` và `reconcile_provider_settlement`, đảm bảo phản ánh đúng tổng thực thu gồm cả tiền mặt và khấu trừ số dư có theo FIFO.

### v1.2

#### Nội dung cũ
- Qua kiểm thử tích hợp đầu-cuối, phát hiện `FeeCatalogPage.tsx` còn hiển thị nhà cung cấp ngừng hoạt động, chưa đặt lại đầy đủ trạng thái biểu mẫu tạo mới, đồng thời Backend và hợp đồng OpenAPI chưa hỗ trợ gỡ liên kết `provider_id: null` (`BUG_FE_US_39_PROVIDER_RESET_05`, `BUG_BE_US_39_PROVIDER_UNLINK_01`).

#### Nội dung mới
- Cập nhật giao diện `FeeCatalogPage.tsx` chỉ lọc hiển thị `activeProviders`, đặt lại sạch trạng thái biểu mẫu tạo mới và gửi tường minh `provider_id: null` khi bỏ chọn nhà cung cấp.
- Điều chỉnh endpoint `PATCH /api/v1/fee-types/{id}` kiểm tra `req.model_fields_set` để cho phép gỡ liên kết `provider_id: null`, đồng thời bổ sung `nullable: true` trong `docs/openapi.yaml` để đồng bộ hợp đồng API.

### v1.3

#### Nội dung cũ
- Đặc tả cần được rà soát toàn diện về hạch toán thu hộ bù trừ số dư có, ngữ nghĩa gỡ liên kết và luồng giao diện trước khi nghiệm thu cuối Sprint 3.

#### Nội dung mới
- Hoàn thiện và đóng băng tài liệu Đặc tả cụm Nhà cung cấp Thu hộ cho giai đoạn nghiệm thu cuối Sprint 3.
- Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-39`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc đối soát và bộ kiểm thử tích hợp `test_us39_service_providers.py`.
