# Thiết kế Frontend cụm Động cơ Tính phí

## Phiên bản hiện tại
v1.1

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [BILLING_ENGINE.md](../../../specs/sprint_2/BILLING_ENGINE.md) (`v1.3`)
- Thiết kế Backend tương ứng: [BILLING_ENGINE.md](../backend/BILLING_ENGINE.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Toàn bộ luồng quản trị kỳ thu, chạy tính phí tự động, chốt kỳ và tra cứu/in giấy báo nộp phí đặt trong `BillingPage.tsx` kết hợp stylesheet in `@media print` tại `index.css`:

```text
frontend/src/
├── App.tsx                                 # Route /billing (RoleRoute(['ADMIN', 'ACCOUNTANT']))
├── index.css                               # .print-portal-root và @media print ẩn .no-print khi in
├── types/index.ts                          # BillingPeriod, GenerateResult, Invoice, InvoiceItem, InvoiceDetail
├── api/index.ts                            # getBillingPeriods, createBillingPeriod, getBillingPeriod, generateBillingInvoices, closeBillingPeriod, getInvoices, getInvoice
└── pages/billing/BillingPage.tsx           # 3 tab periods | utilities | invoices, in phiếu qua createPortal (1.660 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Ky thu va Giay bao phi] --> B[Tab Ky thu phi periods]
    B --> C[Modal Tao ky thu moi]
    B --> D[Bam Tinh phi tu dong -> Modal Ket qua]
    D --> E[Chuyen sang Tab Giay bao nop phi]
    B --> F[Bam Chot ky thu]
    E --> G[Bam dong hoa don -> Modal Giay bao nop phi]
    G --> H[createPortal print-portal-root -> window.print]
```

### Bố cục màn hình
- **Thanh chuyển tab**: 3 nút chuyển đổi `Kỳ thu phí` (`periods`), `Chỉ số điện nước` (`utilities`) và `Giấy báo nộp phí` (`invoices`) với điều kiện tải dữ liệu theo tab đang mở (`activeTab`).
- **Tab Kỳ thu phí (`periods`)**: Bộ lọc trạng thái (`DRAFT`, `OPEN`, `CLOSED`) và năm (`periodYearFilter` có debounce & kiểm tra khoảng hợp lệ), nút `+ Tạo kỳ thu mới`, bảng kỳ thu (`PAGE_SIZE = 20`) kèm thao tác `Xem chi tiết`, `Tính phí tự động` và `Chốt kỳ thu`.
- **Tab Giấy báo nộp phí (`invoices`)**: 3 bộ lọc (`invPeriodFilter`, `invHouseholdFilter`, `invStatusFilter`: `UNPAID`, `PARTIAL`, `PAID`), bảng liệt kê phân trang `PAGE_SIZE = 20` hiển thị số phiếu, kỳ thu, hộ/căn hộ, phí phát sinh, miễn giảm, tổng phải nộp, đã nộp, trạng thái và nút `Xem / In`.
- **Mẫu in Giấy báo nộp phí (`invoicePrintSheet`)**: Hiển thị đồng thời trong modal và trong `createPortal(<div className="print-portal-root">...</div>, document.body)` gồm header chung cư, hạn nộp, khối hộ/căn hộ/diện tích, bảng `invoiceDetail.items` (`STT`, `Khoản thu`, `SL`, `Đơn giá`, `Thành tiền`, `Miễn giảm`, `Phải nộp`) và khối tổng hợp tài chính (`Tổng phí phát sinh`, `Tổng miễn giảm`, `Nợ kỳ trước chuyển sang`, `Khấu trừ số dư ứng trước`, `Tổng cộng phải thanh toán`, `Đã thanh toán`, `Còn lại cần nộp`).

### Thành phần giao diện
- `BillingPage`: Bảng 3 phân hệ con, các Modal tạo kỳ (`Tạo kỳ thu phí mới`), xem chi tiết kỳ (`Thông tin kỳ thu: <tên kỳ>`), kết quả tính phí (`Kết quả tính phí tự động`), và chi tiết/in giấy báo (`Giấy báo nộp phí #id`).
- `createPortal` + `.print-portal-root`: Cách ly biểu mẫu in khỏi cây modal để `window.print()` xuất trang sạch không dính thanh cuộn hoặc nền tối overlay.

### Quản lý trạng thái giao diện
- Tab & dữ liệu nền dùng chung: `activeTab`, `allPeriods`, `households`, `feeTypes`.
- Tab Kỳ thu: `periods`, `periodsTotal`, `periodsPage`, `periodStatusFilter`, `periodYearFilter`, `debouncedPeriodYear`, `periodYearError`, `generatingId`, `generateResult`, `closingId`, `periodDetail`.
- Tab Giấy báo phí: `invoices`, `invoicesTotal`, `invoicesPage`, `invPeriodFilter`, `invHouseholdFilter`, `invStatusFilter`, `invoiceDetail: InvoiceDetail | null`, `loadingInvoiceDetail`.

### Tích hợp API
- Kỳ thu: `ApiClient.getBillingPeriods`, `ApiClient.createBillingPeriod`, `ApiClient.getBillingPeriod(id)`, `ApiClient.generateBillingInvoices(id)`, `ApiClient.closeBillingPeriod(id)`.
- Giấy báo nộp phí: `ApiClient.getInvoices({ page, page_size: 20, billing_period_id, household_id, status })`, `ApiClient.getInvoice(id)`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Giao diện phác thảo cục bộ ban đầu (`BillingPeriodsPage.tsx`) mới sử dụng bộ đếm `setTimeout` mô phỏng quy trình tính phí và chưa kết nối API thực tế.

#### Nội dung mới
- Bổ sung lớp `.print-portal-root` cùng quy tắc `@media print` trong `index.css` để cô lập trang in khỏi overlay giao diện.
- Triển khai hoàn chỉnh màn hình `BillingPage.tsx` (`1.660` dòng) thay thế giao diện phác thảo cục bộ ban đầu, hợp nhất 3 tab kỳ thu (`periods`), chỉ số công tơ (`utilities`) và giấy báo nộp phí (`invoices`) kèm in phiếu `invoicePrintSheet` qua `createPortal`.

### v1.1

#### Nội dung cũ
- Chưa có tài liệu đối chiếu giữa cơ chế in qua `.print-portal-root` tại Frontend với hợp đồng OpenAPI `/invoices`.

#### Nội dung mới
- Hoàn thiện rà soát tài liệu thiết kế Frontend cuối Sprint, đối chiếu đồng bộ kiến trúc thành phần và làm rõ phạm vi hiện hành (in phiếu theo từng hóa đơn được chọn qua trình duyệt, không tách endpoint xuất PDF hàng loạt trên server) khớp với đặc tả `BILLING_ENGINE.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml` và kiểm thử tích hợp.
