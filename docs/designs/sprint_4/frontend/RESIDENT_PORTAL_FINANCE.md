# Thiết kế Frontend cụm Cổng Cư dân Tài chính

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [RESIDENT_PORTAL_FINANCE.md](../../../specs/sprint_4/RESIDENT_PORTAL_FINANCE.md) (`v2.0`)
- Thiết kế Backend tương ứng: [RESIDENT_PORTAL_FINANCE.md](../backend/RESIDENT_PORTAL_FINANCE.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Cổng Cư dân Tài chính mở rộng các tab tài chính và tiện ích thu hộ ngay trong màn hình `PortalPage.tsx` (`/portal`, chỉ dành cho `RESIDENT`), kết hợp hàm tải tệp PDF và định dạng tiền tệ tại `utils/format.ts`:

```text
frontend/src/
├── App.tsx                                    # Tuyến /portal (RoleRoute(['RESIDENT']))
├── utils/format.ts                            # formatVND, formatDateTimeVN, triggerBlobDownload
├── types/index.ts                             # PortalInvoicePage, InvoiceDetail, Payment, UtilityReading, UtilityBill, UtilityPayment
├── api/index.ts                               # getPortalInvoices/Detail/NoticePdf, getPortalPayments/ReceiptPdf, getPortalUtilityReadings/Bills/Payments/ReceiptPdf
└── pages/portal/PortalPage.tsx                # Mở rộng 3 tab tài chính: Giấy báo phí | Lịch sử nộp tiền | Chỉ số & Thu hộ tiện ích
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[RESIDENT tren PortalPage /portal] --> B[Tab Cong no & Giay bao phi]
    B --> B1[Modal Chi tiet Giay bao cong thuc tung khoan AC-35.1]
    B --> B2[Tai PDF Giay bao phi /portal/invoices/id/notice]
    A --> C[Tab Lich su nop tien]
    C --> C1[Tai PDF Bien lai DOC-02 /portal/payments/id/receipt]
    A --> D[Tab Tien ich & Thu ho]
    D --> D1[Xem chi so dien/nuoc, hoa don bac thang & Tai bien lai TH PDF]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Chỉ hiển thị và cho phép truy cập với vai trò **`RESIDENT`**, không gửi hoặc nhận tham số `household_id` từ phía trình duyệt (mọi dữ liệu gắn liền token đăng nhập).
- **Tab Công nợ & Giấy báo phí (`AC-35.1`, `AC-35.2`, `AC-35.3`)**:
  - Hàng thẻ tóm tắt tức thì: `Tổng công nợ hiện tại` (`total_debt`), `Số dư có` (`credit_balance`).
  - Bảng danh sách giấy báo phí phân trang (`page_size = 20`) hiển thị kỳ thu, hạn nộp, số ngày quá hạn, tổng phải nộp, đã thu, còn thiếu, trạng thái badge chuẩn `D-09` (`Chưa nộp`, `Nộp một phần`, `Quá hạn`, `Đã nộp đủ`), nút `Xem chi tiết` và `Tải PDF`.
  - Modal Chi tiết giấy báo phí: hiển thị diện tích căn hộ (`apartment_area`), bảng từng khoản thu (`tên khoản`, `công thức/mô tả`, `số lượng`, `đơn giá`, `thành tiền`, `miễn giảm`, `lý do miễn giảm`, `khấu trừ Số dư có`, `còn phải thu`) và khối tổng hợp `nợ cũ`, `Số dư có áp dụng`, `tổng cộng phải nộp`.
- **Tab Lịch sử nộp tiền (`AC-35.4`)**:
  - Bảng danh sách giao dịch thu phí quản lý của hộ (`số biên lai BL...`, `ngày nộp`, `số tiền`, `hình thức`, `người thu`, `trạng thái` `VALID`/`CANCELLED`) kèm nút `Tải biên lai PDF` (tự động khóa nút nếu biên lai đã hủy; mở trực tiếp PDF có đánh dấu `BẢN SAO` từ lần tải thứ 2).
- **Tab Tiện ích & Thu hộ (`AC-35.5`)**:
  - Khu vực `Chỉ số tiêu thụ điện/nước`: lọc theo tháng (`billing_month`), hiển thị chỉ số cũ, chỉ số mới, sản lượng tiêu thụ và đơn giá/bậc thang.
  - Khu vực `Hóa đơn & Biên lai thu hộ`: danh sách khoản thu hộ theo nhà cung cấp (chi tiết bậc thang điện/nước `tier_breakdown`, gói Internet `package_name`, trạng thái `Chưa nộp`/`Nộp một phần`/`Đã nộp đủ`) và danh sách giao dịch thu hộ kèm nút `Tải biên lai thu hộ PDF` (`TH...`).

### Thành phần giao diện
- `PortalPage` (phân hệ Tài chính): Modal chi tiết công thức tính từng khoản trên giấy báo phí, hiển thị trạng thái công nợ làm mới tức thì (`<= 2` giây) mỗi khi truy cập tab, và nút tải nhanh PDF giấy báo phí / biên lai quản lý / biên lai thu hộ.

### Quản lý trạng thái giao diện
- Trạng thái Công nợ & Giấy báo phí: danh sách giấy báo phân trang, tổng công nợ và Số dư có hiện tại của hộ, dữ liệu chi tiết giấy báo đang xem và trạng thái tải tệp PDF giấy báo.
- Trạng thái Biên lai & Tiện ích: danh sách biên lai phí quản lý phân trang, bộ lọc `billing_month`/`status` cho chỉ số/hóa đơn/thanh toán tiện ích và trạng thái tải từng biên lai PDF.

### Tích hợp API
- Giấy báo phí (`RESIDENT`): `GET /api/v1/portal/invoices`, `GET /api/v1/portal/invoices/{id}`, `GET /api/v1/portal/invoices/{id}/notice`.
- Lịch sử thu phí quản lý (`RESIDENT`): `GET /api/v1/portal/payments`, `GET /api/v1/portal/payments/{id}/receipt`.
- Thu hộ tiện ích (`RESIDENT`): `GET /api/v1/portal/utility-readings`, `GET /api/v1/portal/utility-bills`, `GET /api/v1/portal/utility-payments`, `GET /api/v1/portal/utility-payments/{id}/receipt`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sơ đồ / Kiến trúc | Tài liệu Thiết kế Frontend cụm Cổng Cư dân Tài chính ở dạng khung trống chưa điền nội dung cho Sprint 4. | Thiết lập kiến trúc thành phần, sơ đồ chuyển màn hình, bố cục giao diện 3 tab tài chính/tiện ích và tích hợp 9 API `/portal/*` cho `US-35` đồng bộ với [RESIDENT_PORTAL_FINANCE.md](../../../specs/sprint_4/RESIDENT_PORTAL_FINANCE.md) và [openapi.yaml](../../../openapi.yaml). | `US-35` |
