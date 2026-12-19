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

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Giao diện phác thảo cục bộ ban đầu (`BillingPeriodsPage.tsx`) mới sử dụng bộ đếm `setTimeout` mô phỏng quy trình tính phí và chưa kết nối API thực tế. | Bổ sung lớp `.print-portal-root` cùng quy tắc `@media print` trong `index.css` để cô lập trang in khỏi overlay giao diện. | Khởi tạo phiên bản |
| Thay đổi #2 | — | Triển khai màn hình `BillingPage.tsx` (`1.660` dòng) thay thế giao diện phác thảo cục bộ ban đầu, hợp nhất 3 tab kỳ thu (`periods`), chỉ số công tơ (`utilities`) và giấy báo nộp phí (`invoices`) kèm in phiếu `invoicePrintSheet` qua `createPortal`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Chưa có tài liệu đối chiếu giữa cơ chế in qua `.print-portal-root` tại Frontend với hợp đồng OpenAPI `/invoices`. | Cập nhật rà soát tài liệu thiết kế Frontend cuối Sprint, đối chiếu đồng bộ kiến trúc thành phần và làm rõ phạm vi hiện hành (in phiếu theo từng hóa đơn được chọn qua trình duyệt, không tách endpoint xuất PDF hàng loạt trên server) khớp với đặc tả `BILLING_ENGINE.md` (`v1.3`), thiết kế Backend, `docs/openapi.yaml` và kiểm thử tích hợp. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Tuyến `/billing` cho phép `['ADMIN', 'ACCOUNTANT']`, gộp cả tab chỉ số điện/nước (`utilities`) vào `BillingPage.tsx`, chưa có trường `cycle`/`due_date` khi tạo kỳ thu, chưa hiển thị trạng thái `OVERDUE`/`days_overdue`, `credit_applied`/`exemption_reason`, và ghi nhận không hỗ trợ xuất giấy báo PDF/Excel trên server. | Điều chỉnh RBAC tuyến `/billing` sang `['BQT', 'ACCOUNTANT']` (`BQT` chế độ chỉ đọc; `ACCOUNTANT` thao tác tạo/tính/chốt kỳ; chặn `ADMIN` theo SSOT), tách tab điện/nước sang tuyến `/utilities`. | Đồng bộ theo phiên bản |
| Xuất báo cáo | — | Cập nhật mô tả giao diện tạo kỳ (`cycle`, `due_date`), hiển thị trạng thái quá hạn (`OVERDUE`, `days_overdue`), chi tiết `credit_applied`/`exemption_reason`, chuẩn hóa thuật ngữ SSOT và bổ sung tích hợp API xuất giấy báo PDF đơn lẻ (`GET /invoices/{id}/notice`) và xuất hàng loạt tối đa `1.000` hộ (`GET /billing-periods/{id}/notices`, `AC-47.1`). | `AC-47.1` |
