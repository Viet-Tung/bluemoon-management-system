# Đặc tả cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Người viết
Backend Developer, Frontend Developer

### Phạm vi tính năng
Cụm tính năng Nhà cung cấp Thu hộ (`US-39`) thuộc Sprint 3 theo kế hoạch [Plan.pdf](../../Plan.pdf), tách biệt hoàn toàn với kỳ thu phí quản lý/bắt buộc (`billing_periods`, `invoices`, `payments` theo `D-14` và `AC-39.1`): quản lý danh mục nhà cung cấp dịch vụ (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), ghi nhận giao dịch thu hộ tiện ích theo từng nhà cung cấp và tháng (`utility_payments` gạch vào `utility_bills`), xuất biên lai thu hộ PDF (`TH...`), hủy giao dịch thu hộ sai bởi riêng Kế toán, và lập/xuất/chốt bảng đối soát chuyển trả nhà cung cấp theo `billing_month` (`provider_settlements`, `AC-39.2`).

- `US-39`: Tạo và quản lý danh mục nhà cung cấp (`service_providers`); Thủ quỹ (`CASH`/`BANK_TRANSFER`) và Kế toán (`BANK_TRANSFER`) thu tiền thu hộ điện, nước, internet theo nhà cung cấp (`POST /utility-payments`, sinh biên lai `TH...`, xuất PDF đánh dấu `BẢN SAO` từ lần 2); Kế toán tạo bảng đối soát tháng (`billing_month`), xuất báo cáo đối soát Excel/PDF từng nhà cung cấp khớp giao dịch `VALID` chưa hủy (`GET /provider-settlements?format=xlsx|pdf`), và xác nhận đã chuyển trả cho nhà cung cấp (`RECONCILED`).

### Kiến trúc áp dụng
- **Full Utility Pass-Through Isolation (`AC-39.1`, `D-14`)**: Tiền thu hộ điện, nước, internet (sinh ở `utility_bills` theo từng `billing_month` ở phân hệ `VEHICLES_UTILITIES`) được thu qua `utility_payments` + `utility_payment_allocations` và đối soát qua `provider_settlements` theo cặp `(provider_id, billing_month)`; tuyệt đối không gộp vào `billing_periods`, `invoices`, `payments` hay `household_credit_ledger` (`SUM(allocations) == amount`, không hạch toán phần vượt sang Số dư có phí quản lý).
- **Role & Channel SoD Matrix (`Ma trận R10/R11`, OpenAPI)**:
  - **`ADMIN` bị chặn `403 FORBIDDEN` toàn cụm**.
  - `BQT`: chỉ xem danh mục nhà cung cấp (`GET /service-providers`) và xem/xuất bảng đối soát (`GET /provider-settlements`).
  - `ACCOUNTANT`: tạo nhà cung cấp (`POST /service-providers`), chỉ ghi nhận thu hộ qua `BANK_TRANSFER` kèm `note` bắt buộc (`CASH` $\rightarrow$ `403 FORBIDDEN`), hủy giao dịch thu hộ (`POST /utility-payments/{id}/cancel`), tạo và chốt đối soát nhà cung cấp (`/provider-settlements*`).
  - `TREASURER`: thu tiền thu hộ (`CASH`/`BANK_TRANSFER`) và xem/in biên lai thu hộ PDF (`GET /utility-payments*`); bị chặn `403 FORBIDDEN` khi hủy giao dịch thu hộ hoặc tạo/chốt đối soát nhà cung cấp.
- **Reconciliation Lock Guard**: Tổng tiền đã thu (`total_collected`) của bảng đối soát tháng được tính chính xác từ tổng các giao dịch `UtilityPayment` ở trạng thái `VALID` thuộc nhà cung cấp và `billing_month` đó (`AC-39.2`). Khi bảng đối soát tháng đã chuyển trạng thái `RECONCILED`, mọi yêu cầu hủy giao dịch thu hộ thuộc tháng/nhà cung cấp đó bị chặn bằng `409 ALREADY_RECONCILED`.

### Công nghệ áp dụng
- **Backend**: FastAPI, SQLAlchemy ORM (`select`, `UniqueConstraint`, `with_for_update`), Pydantic (`ServiceProviderCreate`, `UtilityPaymentCreate`, `PaymentCancel`, `ProviderSettlementCreate`, `ProviderSettlementReconcile`), `DocumentCounter` (`UTILITY_RECEIPT` $\rightarrow$ `TH...`), kết xuất PDF/Excel hỗ trợ tiếng Việt có dấu.
- **Database**: PostgreSQL 15+ (bảng `service_providers`, `utility_bills`, `utility_payments`, `utility_payment_allocations`, `provider_settlements`, `document_counters`, `audit_logs`).
- **Frontend**: React, TypeScript, màn hình Nhà cung cấp & Đối soát thu hộ, phân hệ thu tiền thu hộ tiện ích tại quầy, giao tiếp `ApiClient`.

### Danh sách User Story

#### US-39

##### Mô tả nhu cầu
Thủ quỹ (`TREASURER`) và Kế toán (`ACCOUNTANT`) cần ghi nhận tiền thu hộ điện, nước, internet tách biệt với công nợ phí quản lý và Kế toán lập, xuất và đối soát chuyển tiền định kỳ hằng tháng cho từng nhà cung cấp; `BQT` giám sát đối soát.

##### Tiêu chí nghiệm thu
- `AC-39.1`: Khoản thu hộ điện, nước, internet đã được tính theo từng nhà cung cấp (`utility_bills` theo `billing_month`); khi Thủ quỹ thu tại quầy (`CASH` hoặc `BANK_TRANSFER`) hoặc Kế toán ghi nhận chuyển khoản (`BANK_TRANSFER` kèm `note`, chọn `CASH` trả `403`) qua `POST /api/v1/utility-payments` (bắt buộc `Idempotency-Key`, `SUM(allocations) == amount`), số tiền thu hộ hạch toán theo đúng nhà cung cấp và tách biệt hoàn toàn ngoài kỳ thu bắt buộc và công nợ phí quản lý chung cư. Sinh số biên lai `TH...`, xuất PDF (`GET /utility-payments/{id}/receipt`, đóng dấu `BẢN SAO` từ lần 2); riêng `ACCOUNTANT` được hủy giao dịch sai (`POST /utility-payments/{id}/cancel`, chặn `409 ALREADY_CANCELLED` / `409 ALREADY_RECONCILED`).
- `AC-39.2`: Cuối tháng có các giao dịch thu hộ hợp lệ trong kỳ $\rightarrow$ `ACCOUNTANT` lập (`POST /provider-settlements`), đối soát chuyển tiền (`POST /provider-settlements/{id}/reconcile`) và `ACCOUNTANT`/`BQT` xuất báo cáo đối soát qua `GET /api/v1/provider-settlements?format=xlsx|pdf`, liệt kê từng nhà cung cấp kèm `total_collected`, `amount_remitted`, `amount_to_remit` khớp chính xác với các giao dịch `VALID` chưa bị hủy.

### Đặc tả Use Case

#### UC-39

##### Tác nhân
Kế toán (`ACCOUNTANT`), Thủ quỹ (`TREASURER`), Ban Quản Trị (`BQT`, chỉ xem).

##### Luồng xử lý chính
1. `ACCOUNTANT` khai báo danh mục nhà cung cấp (`POST /api/v1/service-providers`, `409 DUPLICATE_PROVIDER` nếu trùng) phục vụ cấu hình công thức/gói cước thu hộ (`FeeType` / `UtilitySubscription`).
2. Sau khi `utility_bills` được sinh theo `billing_month`, tại quầy thu: `TREASURER` (`CASH`/`BANK_TRANSFER`) hoặc `ACCOUNTANT` (`BANK_TRANSFER` + `note`) thu tiền thu hộ qua `POST /api/v1/utility-payments` kèm `Idempotency-Key` và danh sách `allocations` theo từng `utility_bill_id` (`SUM(allocations) == amount`).
3. Hệ thống sinh biên lai `TH...`, cập nhật trạng thái `UtilityBill`, cho phép xuất PDF (`/utility-payments/{id}/receipt`). Nếu ghi nhầm, riêng `ACCOUNTANT` hủy qua `POST /utility-payments/{id}/cancel` kèm `cancel_reason`.
4. Cuối tháng, `ACCOUNTANT` tạo bảng đối soát theo cặp `(provider_id, billing_month)` (`POST /provider-settlements`), xuất báo cáo Excel/PDF (`GET /provider-settlements?billing_month=...&format=xlsx|pdf`) và xác nhận chuyển tiền cho nhà cung cấp (`POST /provider-settlements/{id}/reconcile` nhập `amount_remitted`, `remitted_date`, `note`).

##### Ngoại lệ
- Trùng nhà cung cấp $\rightarrow$ `409 DUPLICATE_PROVIDER`; trùng bảng đối soát cùng tháng $\rightarrow$ `409 DUPLICATE_SETTLEMENT`.
- `ACCOUNTANT` gửi `CASH` tại `/utility-payments` hoặc `TREASURER`/`BQT` gọi `/cancel` hoặc `/reconcile` hoặc `ADMIN` gọi bất kỳ endpoint nào $\rightarrow$ `403 FORBIDDEN`.
- Thanh toán thu hộ trùng hoặc hóa đơn đã `PAID` $\rightarrow$ `409 IDEMPOTENCY_KEY_REUSED` / `ALLOCATION_EXCEEDS_AMOUNT` / `ALLOCATION_EXCEEDS_DEBT` / `UTILITY_BILL_ALREADY_PAID`.
- Hủy giao dịch thu hộ sau khi tháng đó đã đối soát `RECONCILED` $\rightarrow$ `409 ALREADY_RECONCILED`.

### Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Thu quy / Ke toan gui POST utility-payments + Idempotency-Key] --> B{Quyen kenh & SUM allocations == amount?}
    B -- ACCOUNTANT chon CASH --> C0[403 FORBIDDEN]
    B -- Khop utility_bills --> D[Sinh bien lai TH... + Cap nhat UtilityBill ACID]
    D --> E[Xuat PDF receipt hoac ACCOUNTANT huy neu chua RECONCILED]
    E --> F[Cuoi thang ACCOUNTANT lap & xuat GET provider-settlements?format=xlsx/pdf]
    F --> G[POST reconcile -> Khoa chuyen tien NCC RECONCILED]
```

### Dữ liệu xử lý
- **`service_providers`**: `id`, `name`, `service_type` (`ELECTRIC` | `WATER` | `INTERNET` | `OTHER`), `contact`, `is_active`.
- **`utility_payments`** & **`utility_payment_allocations`**: Lưu giao dịch thu hộ theo nhà cung cấp và `billing_month`, phân bổ vào từng `utility_bill_id` với `receipt_no` (`TH...`), `method`, `status` (`VALID` | `CANCELLED`), `cancel_reason`, `cancelled_by`, `cancelled_at`, `print_count`, `idempotency_key`.
- **`provider_settlements`**: `id`, `provider_id` (`FK -> service_providers.id`), `billing_month` (`date` ngày 01 tháng), `total_collected`, `amount_remitted`, `remitted_date`, `status` (`PENDING` | `RECONCILED`), `note`, `created_by`, `created_at`, `updated_at`; khóa duy nhất `(provider_id, billing_month)`.

### Hợp đồng API
Tuân thủ [openapi.yaml](../../openapi.yaml):
- `GET /api/v1/service-providers` (`BQT`, `ACCOUNTANT`), `POST /api/v1/service-providers` (`ACCOUNTANT`).
- `GET /api/v1/utility-payments` (`ACCOUNTANT`, `TREASURER`), `POST /api/v1/utility-payments` (`TREASURER` `CASH`/`BANK_TRANSFER`; `ACCOUNTANT` chỉ `BANK_TRANSFER`), `GET /api/v1/utility-payments/{id}/receipt` (`TREASURER`, `ACCOUNTANT`), `POST /api/v1/utility-payments/{id}/cancel` (`ACCOUNTANT`).
- `GET /api/v1/provider-settlements` (`BQT`, `ACCOUNTANT`, query `provider_id`, `billing_month`, `status`, `format=json|xlsx|pdf`), `POST /api/v1/provider-settlements` (`ACCOUNTANT`), `POST /api/v1/provider-settlements/{id}/reconcile` (`ACCOUNTANT`).

### Thiết kế giao diện
- **Màn hình Nhà cung cấp & Đối soát Thu hộ (`/service-providers`)**: Cho phép `BQT` (chỉ xem/xuất báo cáo) và `ACCOUNTANT` (tạo nhà cung cấp, tạo bảng đối soát theo `billing_month`, chốt đối soát, xuất Excel/PDF mẫu đối soát); hiển thị danh sách giao dịch thu hộ, biên lai PDF `TH...` và nút hủy (`ACCOUNTANT`).
- **Tích hợp thu hộ tiện ích cho Thủ quỹ & Kế toán**: Hiển thị mục khoản thu hộ tiện ích tách biệt khỏi công nợ phí quản lý tại quầy thu để thực hiện thu qua `POST /utility-payments` và in biên lai thu hộ.

### Tiêu chuẩn hoàn thành
- Đạt 100% `AC-39.1`, `AC-39.2` và `Ma trận R10/R11` qua unit tests và integration tests PostgreSQL 15+ (tách biệt hoàn toàn thu hộ khỏi `invoices`/`payments`/`household_credit_ledger`, xuất báo cáo đối soát Excel/PDF theo `billing_month` khớp giao dịch `VALID`, chặn hủy sau khi `RECONCILED`, phân quyền đúng `ACCOUNTANT`/`TREASURER`/`BQT` và chặn `ADMIN`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối soát thu hộ | Đã có thực thể `ServiceProvider` cơ bản từ Sprint 2, nhưng chưa có đặc tả cho router quản lý nhà cung cấp thu hộ, bảng đối soát chuyển trả theo kỳ `provider_settlements` và giao diện nghiệp vụ đi kèm. | Thiết lập đặc tả ban đầu cho cụm Nhà cung cấp Thu hộ (`US-39`), bổ sung thực thể `ProviderSettlement`, router `routers/service_providers.py` và kiểm tra ràng buộc `provider.is_active` trong `routers/fee_types.py`. | `US-39` |
| Đối soát thu hộ | — | Quy định màn hình quản lý đối soát `ServiceProvidersPage.tsx` và tích hợp chọn nhà cung cấp thu hộ trên `FeeCatalogPage.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua rà soát hạch toán đối soát và kiểm thử tích hợp Backend, phát hiện `sync_provider_settlements` chỉ cộng `InvoiceItem.paid_amount`, dẫn đến thiếu phần công nợ thu hộ đã được bù trừ từ `Invoice.credit_applied` (`BUG_BE_US_19_CREDIT_FIFO_01`). | Tách hàm trợ giúp `compute_pass_through_collections` gọi `compute_item_credit_breakdowns` từ `services/credit_allocation.py` dùng chung cho cả `sync_provider_settlements` và `reconcile_provider_settlement`, đảm bảo phản ánh đúng tổng thực thu gồm cả tiền mặt và khấu trừ số dư có theo FIFO. | `BUG_BE_US_19_CREDIT_FIFO_01` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Hợp đồng OpenAPI | Qua kiểm thử tích hợp đầu-cuối, phát hiện `FeeCatalogPage.tsx` còn hiển thị nhà cung cấp ngừng hoạt động, chưa đặt lại đầy đủ trạng thái biểu mẫu tạo mới, đồng thời Backend và hợp đồng OpenAPI chưa hỗ trợ gỡ liên kết `provider_id: null` (`BUG_FE_US_39_PROVIDER_RESET_05`, `BUG_BE_US_39_PROVIDER_UNLINK_01`). | Cập nhật giao diện `FeeCatalogPage.tsx` chỉ lọc hiển thị `activeProviders`, đặt lại sạch trạng thái biểu mẫu tạo mới và gửi tường minh `provider_id: null` khi bỏ chọn nhà cung cấp. | `BUG_FE_US_39_PROVIDER_RESET_05`, `BUG_BE_US_39_PROVIDER_UNLINK_01` |
| Hợp đồng OpenAPI | — | Điều chỉnh endpoint `PATCH /api/v1/fee-types/{id}` kiểm tra `req.model_fields_set` để cho phép gỡ liên kết `provider_id: null`, đồng thời bổ sung `nullable: true` trong `docs/openapi.yaml` để đồng bộ hợp đồng API. | Đồng bộ theo phiên bản |

### v1.3

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Đặc tả cần được rà soát về hạch toán thu hộ bù trừ số dư có, ngữ nghĩa gỡ liên kết và luồng giao diện trước khi nghiệm thu cuối Sprint 3. | chốt phiên bản tài liệu Đặc tả cụm Nhà cung cấp Thu hộ cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa đặc tả nghiệp vụ (`US-39`), hợp đồng API `docs/openapi.yaml`, lược đồ cơ sở dữ liệu `database/01_schema.sql`, quy tắc đối soát và bộ kiểm thử tích hợp `test_us39_service_providers.py`. | `US-39` |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Gắn thu hộ và `provider_settlements` vào `billing_period_id` và `invoices`/`payment_allocations` chung kỳ thu bắt buộc, giao quyền `ADMIN`, thiếu toàn bộ phân hệ `/utility-payments*` (thu hộ, in biên lai `TH...`, hủy giao dịch) và chức năng xuất Excel/PDF đối soát theo `billing_month`. | chuyển theo mô hình tách biệt thu hộ (*Phương án A*): tách `utility_payments` & `utility_payment_allocations` khỏi `invoices`/`payments`/`household_credit_ledger`, gắn `provider_settlements` theo `billing_month` kèm tạo bảng đối soát (`POST /provider-settlements`) và xuất Excel/PDF (`GET /provider-settlements?format=xlsx\|pdf`). | Đồng bộ theo phiên bản |
| Phân quyền (RBAC) | — | Áp dụng RBAC chuẩn 5 vai trò (chặn `ADMIN` `403`, `BQT` chỉ xem/xuất đối soát, `ACCOUNTANT` chỉ thu `BANK_TRANSFER` và giữ quyền hủy + tạo/chốt đối soát, `TREASURER` thu hộ & in PDF `TH...`), bổ sung `409 ALREADY_RECONCILED`, gỡ nội dung code-first. | Đồng bộ theo phiên bản |
