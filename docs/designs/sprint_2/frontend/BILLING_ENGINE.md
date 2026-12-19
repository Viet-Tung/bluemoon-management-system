# Thiết kế Frontend cụm Động cơ Tính phí

## Phiên bản hiện tại
v2.0

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [BILLING_ENGINE.md](../../../specs/sprint_2/BILLING_ENGINE.md) (`v2.0`)
- Thiết kế Backend tương ứng: [BILLING_ENGINE.md](../backend/BILLING_ENGINE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Toàn bộ luồng quản trị kỳ thu, chạy tính phí tự động, chốt kỳ, xuất/in giấy báo phí (đơn lẻ và hàng loạt) và theo dõi công nợ quá hạn đặt trong `BillingPage.tsx` kết hợp stylesheet in `@media print` tại `index.css`:

```text
frontend/src/
├── App.tsx                                 # Route /billing (RoleRoute(['BQT', 'ACCOUNTANT']))
├── index.css                               # .print-portal-root và @media print ẩn .no-print khi in
├── types/index.ts                          # BillingPeriod, FeeCycle, GenerateResult, Invoice, InvoiceItem, InvoiceDetail, DebtRow
├── api/index.ts                            # getBillingPeriods, createBillingPeriod, getBillingPeriod, generateBillingInvoices, closeBillingPeriod, getInvoices, getInvoice, getInvoiceNoticePdf, exportBillingPeriodNotices, getDebtReport
└── pages/billing/BillingPage.tsx           # Phân hệ Kỳ thu phí & Giấy báo phí (tách riêng điện/nước sang /utilities), xem trước & in/xuất hàng loạt
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Ky thu va Giay bao phi] --> B[Tab Ky thu phi]
    B --> C[Modal Tao ky thu moi - ACCOUNTANT]
    B --> D[Tinh phi tu dong -> Modal Ket qua - ACCOUNTANT]
    D --> E[Chuyen sang Tab Giay bao phi]
    B --> F[Chot ky thu - ACCOUNTANT]
    B --> I[Xuat hang loat 1.000 giay bao PDF/Excel]
    E --> G[Bam dong giay bao -> Modal Chi tiet Giay bao phi]
    G --> H[In qua trinh duyet hoac Tai PDF tu Server]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Cho phép `BQT` và `ACCOUNTANT` truy cập tuyến `/billing` (`ADMIN`, `TREASURER`, `RESIDENT` bị chặn). Chỉ `ACCOUNTANT` nhìn thấy và kích hoạt được các nút thao tác ghi (`+ Tạo kỳ thu mới`, `Tính phí tự động`, `Chốt kỳ thu`); vai trò `BQT` hiển thị chế độ chỉ đọc (`read-only`) và vẫn xem/tải được giấy báo phí.
- **Thanh chuyển tab**: 2 tab trọng tâm thuộc Động cơ Tính phí là `Kỳ thu phí` và `Giấy báo phí` (phần `Chỉ số điện/nước & Thu hộ` tách sang tuyến `/utilities` theo mô hình `billing_month` độc lập).
- **Tab Kỳ thu phí**: Bộ lọc trạng thái (`DRAFT`, `OPEN`, `CLOSED`), chu kỳ (`MONTHLY`, `QUARTERLY`, `YEARLY`) và năm; nút `+ Tạo kỳ thu mới` (`ACCOUNTANT`) yêu cầu nhập `period_month`, `name`, `due_date`, `cycle`; bảng kỳ thu (`page_size = 20`) hiển thị hạn nộp, chu kỳ, kèm thao tác `Xem chi tiết`, `Tính phí tự động` (`AC-14.1`, chỉ tính khoản bắt buộc và phí gửi xe theo phương tiện `ACTIVE`, không gộp thu hộ điện/nước hoặc đóng góp tự nguyện), `Chốt kỳ thu` và `Xuất giấy báo hàng loạt` (`PDF`/`Excel`, tối đa `1.000` hộ theo `AC-47.1`).
- **Tab Giấy báo phí**: Bộ lọc theo kỳ thu, hộ và trạng thái (`UNPAID`, `PARTIAL`, `OVERDUE`, `PAID`); bảng liệt kê phân trang (`page_size = 20`) hiển thị số giấy báo, kỳ thu, hộ/căn hộ, hạn nộp, số ngày quá hạn (`days_overdue`), phí phát sinh, miễn giảm, tổng phải thu, đã thu, trạng thái (nhấn mạnh cảnh báo đỏ cho `OVERDUE`) và nút `Xem / In` hoặc `Tải PDF`.
- **Chi tiết và mẫu in Giấy báo phí**: Hiển thị đồng thời trong modal xem trước và vùng in `.print-portal-root` (hoặc tải bản PDF chuẩn từ server qua `GET /invoices/{id}/notice`) gồm tiêu đề chung cư, kỳ thu, hạn nộp, số ngày quá hạn (nếu có), thông tin hộ/căn hộ/diện tích, bảng `items` (`STT`, `Khoản thu`, `SL`, `Đơn giá`, `Thành tiền`, `Miễn giảm`, `Lý do miễn giảm`, `Khấu trừ Số dư có`, `Còn phải thu`) và khối tổng hợp tài chính (`Tổng phí phát sinh`, `Tổng miễn giảm`, `Nợ kỳ trước chuyển sang`, `Khấu trừ Số dư có`, `Tổng cộng phải thu`, `Đã thu`, `Còn lại phải thu`).

### Thành phần giao diện
- `BillingPage`: Tổ chức 2 phân hệ con (`Kỳ thu phí`, `Giấy báo phí`), modal tạo kỳ thu mới (hỗ trợ chọn `cycle` và `due_date`), modal chi tiết kỳ thu, modal kết quả tính phí tự động, điều khiển xuất hàng loạt PDF/Excel tối đa `1.000` giấy báo, và modal xem/in giấy báo phí.
- Vùng in tách biệt qua `createPortal` + `.print-portal-root`: Cách ly biểu mẫu in khỏi cây modal để in trực tiếp trên trình duyệt không dính thanh cuộn hoặc nền overlay; bổ sung nút tải PDF gốc từ server cho cả đơn lẻ và hàng loạt.

### Quản lý trạng thái giao diện
- Dữ liệu danh mục dùng chung: danh sách kỳ thu nền, danh sách hộ đang hoạt động và biểu phí.
- Trạng thái tab Kỳ thu phí: danh sách kỳ thu phân trang, bộ lọc trạng thái/chu kỳ/năm, trạng thái kiểm tra hợp lệ biểu mẫu tạo kỳ, trạng thái xử lý tính phí/chốt kỳ và kết quả phản hồi tạo giấy báo.
- Trạng thái tab Giấy báo phí: danh sách giấy báo phân trang, bộ lọc kỳ thu/hộ/trạng thái (gồm `OVERDUE`), dữ liệu chi tiết giấy báo đang chọn và trạng thái tải/xuất tệp `PDF`/`XLSX`.

### Tích hợp API
- Kỳ thu (`BQT` xem, `ACCOUNTANT` tạo/tính/chốt): `GET /api/v1/billing-periods`, `POST /api/v1/billing-periods`, `GET /api/v1/billing-periods/{id}`, `POST /api/v1/billing-periods/{id}/generate`, `POST /api/v1/billing-periods/{id}/close`.
- Giấy báo phí & xuất hàng loạt (`BQT`, `ACCOUNTANT`): `GET /api/v1/invoices`, `GET /api/v1/invoices/{id}`, `GET /api/v1/invoices/{id}/notice` (PDF đơn lẻ), `GET /api/v1/billing-periods/{id}/notices` (PDF/Excel hàng loạt tối đa `1.000` hộ theo `AC-47.1`).
- Tổng hợp công nợ quá hạn: `GET /api/v1/reports/debt`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `AC-17.1` | `BillingPage` (tab `Kỳ thu phí`), `generateBillingInvoices`, modal kết quả tính phí | `ACCOUNTANT` chạy tính phí bắt buộc và phí xe `ACTIVE` (tách thu hộ/tự nguyện), hiển thị miễn giảm, nợ cũ và khấu trừ Số dư có |
| `AC-17.2` | `BillingPage` (modal Tạo kỳ thu mới), `createBillingPeriod` | Nhập `period_month`, `name`, `cycle`, `due_date`; hiển thị thông báo khi backend trả `409 DUPLICATE_PERIOD` |
| `AC-17.3` | `BillingPage` (thao tác `Tính phí tự động`), `generateBillingInvoices` | Hiển thị trạng thái xử lý và modal kết quả sau khi động cơ backend hoàn tất (`<= 10s` cho `1.000` Hộ) |
| `AC-17.4` | `BillingPage` (tab `Giấy báo phí`, modal chi tiết), `getInvoice` | Hiển thị `Khấu trừ Số dư có`, `Tổng cộng phải thu = 0` và trạng thái `PAID` khi Số dư có đủ bù trừ |
| `AC-17.5` | `BillingPage` (nút `Chốt kỳ thu`), `closeBillingPeriod` | Ẩn/khóa thao tác tính lại trên kỳ `CLOSED`; giới hạn nút thao tác ghi chỉ cho `ACCOUNTANT` (`BQT` chỉ đọc) |
| `AC-47.1` | `BillingPage` (tab `Giấy báo phí`), `getInvoices`, `getInvoice`, `getInvoiceNoticePdf`, `exportBillingPeriodNotices`, `.print-portal-root` | Lọc `UNPAID`/`PARTIAL`/`OVERDUE`/`PAID`, hiển thị `days_overdue`, `exemption_reason`, `credit_applied`; in qua `createPortal`, tải PDF đơn lẻ và xuất PDF/Excel hàng loạt tối đa `1.000` Hộ |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `.print-portal-root` | Chưa có lớp CSS cô lập bản in | Thêm `.print-portal-root` và `@media print` trong `index.css` | Khởi tạo phiên bản |
| `BillingPage.tsx` | Bản phác thảo `BillingPeriodsPage.tsx` dùng `setTimeout` | Xây dựng 3 tab (`periods`, `utilities`, `invoices`) kèm in `invoicePrintSheet` qua `createPortal` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối chiếu cơ chế in | Chưa đối chiếu `.print-portal-root` với OpenAPI `/invoices` | Xác nhận in từng hóa đơn qua trình duyệt khớp `BILLING_ENGINE.md` (`v1.3`) và `docs/openapi.yaml` | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC tuyến `/billing` | Cho phép `['ADMIN', 'ACCOUNTANT']` | Chuyển sang `['BQT', 'ACCOUNTANT']` (`BQT` chỉ đọc; chặn `ADMIN`) | Đồng bộ theo phiên bản |
| Tách tab điện/nước | Gộp tab `utilities` trong `BillingPage.tsx` | Tách sang tuyến `/utilities` theo `billing_month` | Đồng bộ theo phiên bản |
| Trường tạo kỳ thu | Thiếu chọn `cycle` và `due_date` | Bổ sung nhập `cycle` (`FeeCycle`) và `due_date` trên modal tạo kỳ | Đồng bộ theo phiên bản |
| Hiển thị quá hạn & khấu trừ | Thiếu `OVERDUE`, `days_overdue`, `credit_applied`, `exemption_reason` | Hiển thị đủ các trường trong bảng và modal/mẫu in giấy báo | Đồng bộ theo phiên bản |
| `GET /invoices/{id}/notice` | Ghi nhận không xuất PDF phía server | Bổ sung `getInvoiceNoticePdf` tải PDF đơn lẻ từ server | `AC-47.1` |
| `GET /billing-periods/{id}/notices` | Không hỗ trợ xuất hàng loạt phía server | Bổ sung `exportBillingPeriodNotices` (PDF/Excel tối đa `1.000` Hộ) | `AC-47.1` |
