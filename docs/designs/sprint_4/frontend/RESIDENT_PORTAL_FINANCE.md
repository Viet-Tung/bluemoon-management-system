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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-35 / AC-35.1` | `PortalPage` (Tab Công nợ & Giấy báo phí, Modal Chi tiết giấy báo phí), `api/index.ts` (`getPortalInvoices/Detail/NoticePdf`), `types/index.ts` (`InvoiceDetail`) | Hiển thị `apartment_area`, từng khoản thu, miễn giảm, nợ cũ, Số dư có và nút `Tải PDF`. |
| `US-35 / AC-35.2` | `PortalPage` (Tab Công nợ & Giấy báo phí), `types/index.ts` (`PortalInvoicePage`) | Làm mới `total_debt`, `credit_balance` và badge `Đã nộp đủ` trong `<= 2` giây khi mở tab. |
| `US-35 / AC-35.3` | `PortalPage` (Tab Công nợ & Giấy báo phí), `types/index.ts` (`PortalInvoicePage`) | Hiển thị badge chuẩn `D-09` (`Chưa nộp`, `Nộp một phần`, `Quá hạn`, `Đã nộp đủ`) và số tiền còn thiếu. |
| `US-35 / AC-35.4` | `PortalPage` (Tab Lịch sử nộp tiền), `api/index.ts` (`getPortalPayments/ReceiptPdf`), `utils/format.ts` (`triggerBlobDownload`) | Khóa nút tải nếu biên lai đã hủy; tải PDF biên lai `DOC-02` (có đánh dấu `BẢN SAO` từ lần 2). |
| `US-35 / AC-35.5` | `PortalPage` (Tab Tiện ích & Thu hộ), `api/index.ts` (`getPortalUtilityReadings/Bills/Payments/ReceiptPdf`), `types/index.ts` (`UtilityReading`, `UtilityBill`, `UtilityPayment`) | Lọc `billing_month`, `status`; hiển thị bậc thang `tier_breakdown`, gói Internet `package_name` và tải PDF biên lai `TH...`. |
| `US-33 / AC-33.2` (tham chiếu) | `App.tsx` (`RoleRoute(['RESIDENT'])`), `PortalPage` | Không gửi hoặc nhận `household_id` từ trình duyệt; dữ liệu gắn với token đăng nhập. |
| `US-44 / AC-44.2` (tham chiếu) | `App.tsx` (`RoleRoute(['RESIDENT'])`), `PortalPage` | Không truyền `household_id` từ phía client, cô lập phiên truy cập tài chính hộ cư dân. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc thành phần FE | Chưa có | Phân rã `App.tsx`, `utils/format.ts`, `types/index.ts`, `api/index.ts` và mở rộng `PortalPage.tsx`. | `US-35` |
| Phân quyền & cô lập hộ | Chưa có | Khóa `/portal` bằng `RoleRoute(['RESIDENT'])`, không truyền `household_id` từ trình duyệt. | `AC-33.2`, `AC-44.2` |
| Tab Công nợ & Giấy báo phí | Chưa có | Thiết kế thẻ `total_debt`/`credit_balance`, bảng phân trang badge `D-09`, modal công thức và tải PDF. | `AC-35.1`, `AC-35.2`, `AC-35.3` |
| Tab Lịch sử nộp tiền | Chưa có | Thiết kế bảng biên lai `BL...` kèm nút tải PDF `DOC-02` (vô hiệu hóa khi biên lai đã hủy). | `AC-35.4` |
| Tab Tiện ích & Thu hộ | Chưa có | Thiết kế bảng chỉ số điện/nước, hóa đơn bậc thang/Internet và tải PDF biên lai `TH...`. | `AC-35.5` |
| Tích hợp 9 API `/portal/*` | Chưa có | Thiết kế state tải dữ liệu/PDF và kết nối 9 endpoint giấy báo, thu phí và tiện ích thu hộ. | `US-35`, [openapi.yaml](../../../openapi.yaml) |
