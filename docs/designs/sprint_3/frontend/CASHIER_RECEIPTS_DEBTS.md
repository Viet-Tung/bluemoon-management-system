# Thiết kế Frontend cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [CASHIER_RECEIPTS_DEBTS.md](../../../specs/sprint_3/CASHIER_RECEIPTS_DEBTS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [CASHIER_RECEIPTS_DEBTS.md](../backend/CASHIER_RECEIPTS_DEBTS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Nghiệp vụ quầy thu ngân, lịch sử biên lai PDF, hủy biên lai (`ACCOUNTANT`) và theo dõi/xuất báo cáo công nợ đặt trong `CashierPage.tsx` (`/cashier`) và tuyến báo cáo công nợ (`/reports/debt` hoặc tab công nợ cho `BQT` & `ACCOUNTANT`), dùng chung tiện ích định dạng/tải nhị phân tại `utils/format.ts` và tra cứu hộ tại `utils/householdLookup.ts`:

```text
frontend/src/
├── App.tsx                                    # /cashier (RoleRoute(['TREASURER', 'ACCOUNTANT'])), báo cáo nợ (['BQT', 'ACCOUNTANT'])
├── components/layout/Sidebar.tsx              # Điều hướng Quầy thu ngân (TREASURER, ACCOUNTANT) & Công nợ (BQT, ACCOUNTANT)
├── components/layout/Header.tsx               # Nút "Mở tại Quầy thu ngân" trên xem nhanh của TREASURER
├── utils/
│   ├── format.ts                              # generateIdempotencyKey, triggerBlobDownload, formatVND, formatDateTimeVN
│   └── householdLookup.ts                     # lookupHouseholdsByKeyword (tìm hộ cho lọc biên lai)
├── types/index.ts                             # CashierHousehold, DebtItem, Payment, CreditEntry, DebtReport, DebtRow
├── api/index.ts                               # cashierSearch, getPayments, createPayment, cancelPayment, downloadPaymentReceipt, getDebtReport
└── pages/cashier/CashierPage.tsx              # Giao diện Quầy thu ngân, Lịch sử Biên lai và Theo dõi Công nợ (theo vai trò)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[TREASURER / ACCOUNTANT] --> B[Quay thu ngan & Lich su Bien lai]
    B --> C[Tab Quay thu ngan - Kênh CASH chi cho TREASURER]
    B --> D[Tab Lich su Bien lai - In PDF / ACCOUNTANT Huy]
    E[BQT / ACCOUNTANT] --> F[Tab / Man hinh Theo doi Cong no + Xuat XLSX/PDF]
    C --> C1[Xac nhan nop thua -> 201 Payment]
    F -- ACCOUNTANT bam Thu tien --> C
```

### Bố cục màn hình
- **Phân quyền giao diện**: Chặn **`ADMIN`** khỏi toàn bộ tuyến Quầy thu ngân, Biên lai và Công nợ. `TREASURER` dùng tab Quầy thu (`CASH`/`BANK_TRANSFER`) và Lịch sử Biên lai (xem/tải PDF, ẩn nút hủy và ẩn báo cáo công nợ). `ACCOUNTANT` dùng được đủ 3 khu vực nhưng tại Quầy thu chỉ chọn được `BANK_TRANSFER` kèm ghi chú bắt buộc và có độc quyền nút `Hủy biên lai`. `BQT` chỉ xem/xuất tại khu vực Công nợ (và xem Số dư có của hộ).
- **Tab Quầy thu ngân (`TREASURER`, `ACCOUNTANT`)**:
  - Ô tìm kiếm nhanh hộ (`<= 1` giây, hỗ trợ đồng bộ từ Omnibox hoặc nút `Thu tiền` ở danh sách công nợ).
  - Bảng danh sách khoản phí chưa nộp đủ (`UNPAID`, `PARTIAL`, `OVERDUE` kèm `due_date`, `days_overdue`), chế độ gạch nợ `Tự động (Kỳ cũ trước)` hoặc `Chọn khoản gạch nợ` (`allocations`), hiển thị tổng nợ phí quản lý, Số dư có (mở modal Sổ dư có) và khối tham chiếu thu hộ tiện ích tách biệt (`unpaid_utility_bills`, nộp riêng tại phân hệ thu hộ).
  - Biểu mẫu thu tiền (khóa chọn `CASH` với `ACCOUNTANT`), sinh UUID `Idempotency-Key`, và hộp thoại xác nhận khi số tiền nộp vượt tổng nợ (`confirm_overpayment`, `AC-19.5`).
- **Tab Lịch sử Biên lai (`TREASURER`, `ACCOUNTANT`)**: Bộ lọc trạng thái (`VALID`, `CANCELLED`), hộ, khoảng ngày; bảng `page_size = 20` hiển thị số biên lai `BL...`, nhãn `(Bản sao)` khi `print_count >= 2`, nút `Xem chi tiết`, nút `Xuất / In biên lai PDF` (vô hiệu hóa với biên lai đã hủy) và nút `Hủy biên lai` (chỉ `ACCOUNTANT`, bắt buộc `cancel_reason`).
- **Tab / Màn hình Theo dõi Công nợ (`BQT`, `ACCOUNTANT`)**: Bộ lọc `billing_period_id`, `fee_type_id`, `status` (`UNPAID`, `PARTIAL`, `OVERDUE`) và chỉ quá hạn (`overdue_only`), đánh dấu nổi bật dòng quá hạn kèm `days_overdue`, hai nút `Xuất Excel` / `Xuất PDF` (`GET /reports/debt?format=xlsx|pdf`), cùng nút `Thu tiền` chuyển nhanh về Quầy thu (`ACCOUNTANT`).

### Thành phần giao diện
- `CashierPage`: 4 modal nghiệp vụ gồm kết quả thu tiền thành công (kèm tải PDF ngay), chi tiết biên lai, xác nhận hủy biên lai bắt buộc nhập lý do (`ACCOUNTANT`) và xem sổ cái Số dư có của hộ.

### Quản lý trạng thái giao diện
- Trạng thái Quầy thu ngân: danh sách hộ gợi ý, hộ đang chọn, chế độ phân bổ tự động/thủ công, số tiền/phương thức/ghi chú, hộp thoại xác nhận thanh toán vượt phải nộp và mã `Idempotency-Key` làm mới sau mỗi giao dịch thành công.
- Trạng thái Biên lai & Công nợ: danh sách biên lai phân trang, trạng thái tải PDF, lý do hủy biên lai, dữ liệu sổ Số dư có, bộ lọc báo cáo công nợ (gồm `fee_type_id`, `overdue_only`, `status`) và trạng thái xuất Excel/PDF.

### Tích hợp API
- Quầy thu (`TREASURER`, `ACCOUNTANT`): `GET /api/v1/cashier/search`, `POST /api/v1/payments` (kèm `Idempotency-Key` & `confirm_overpayment`), `GET /api/v1/households/{id}/credit` (`BQT`, `ACCOUNTANT`, `TREASURER`).
- Biên lai: `GET /api/v1/payments`, `GET /api/v1/payments/{id}`, `GET /api/v1/payments/{id}/receipt` (`TREASURER`, `ACCOUNTANT`), `POST /api/v1/payments/{id}/cancel` (`ACCOUNTANT`).
- Công nợ (`BQT`, `ACCOUNTANT`): `GET /api/v1/reports/debt?format=json|xlsx|pdf&billing_period_id=...&fee_type_id=...&overdue_only=...&status=...`.

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Thay đổi #1 | Chưa có thiết kế màn hình Quầy thu ngân chính thức; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API. | Thiết lập thiết kế Frontend ban đầu cho cụm Thu ngân, Biên lai Điện tử và Công nợ gồm màn hình `CashierPage.tsx` (3 tab `counter`, `receipts`, `debts`), các tiện ích `utils/format.ts` và `utils/householdLookup.ts`, cùng các phương thức tích hợp trong `ApiClient`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp Frontend, phát hiện các lỗi: hiển thị sai nhãn `(Bản sao)` ngay từ lần in đầu tiên (`p.print_count >= 1`), giữ nguyên `allocationMode` lệch khi `unpaid_items = 0`, thiếu tham chiếu giữ hộ ổn định (`selectedHouseholdRef`/`preferredHidRef`) và nút xem nhanh Omnibox cho `TREASURER` mở nhầm căn hộ chưa gắn hộ (`BUG_FE_US_20_PRINT_COPY_BADGE_01`, `BUG_FE_US_23_TREASURER_PREVIEW_04`). | Điều chỉnh điều kiện hiển thị nhãn bản sao thành `p.print_count > 1` để chỉ gắn `(Bản sao)` từ lần in thứ 2 trở đi, đồng bộ với logic đánh dấu PDF ở Backend. | `BUG_FE_US_20_PRINT_COPY_BADGE_01`, `BUG_FE_US_23_TREASURER_PREVIEW_04` |
| Nghiệp vụ hộ / cư dân | — | Đặt lại `allocationMode = 'auto'` khi `unpaid_items.length === 0` để tránh kẹt chế độ chọn khoản thủ công khi hết nợ, đồng thời dùng `preferredHidRef` và `selectedHouseholdRef` để giữ đúng ngữ cảnh hộ đang chọn qua các lần tải lại. | Đồng bộ theo phiên bản |
| Nghiệp vụ hộ / cư dân | — | Bổ sung kiểm tra `household_id` trước khi hiển thị nút `Mở tại Quầy thu ngân` trên `Header.tsx` nhằm tránh điều hướng đến căn hộ không có hộ đang cư trú. | Đồng bộ theo phiên bản |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp luồng hủy biên lai trên `CashierPage.tsx`, phát hiện thao tác tải lại công nợ sau khi hủy ưu tiên từ khóa `debouncedSearch` trước mã căn hộ/mã hộ, có thể nạp nhầm hộ khác nếu từ khóa tìm kiếm đang mở rộng (`BUG_FE_US_18_CANCEL_SYNC_KW_02`). | Cập nhật thứ tự ưu tiên từ khóa làm mới công nợ thành `refreshKw = activeHh.apartment_code \|\| activeHh.household_code \|\| debouncedSearch \|\| activeHh.head_name \|\| ''` để tải lại chính xác hộ vừa hủy biên lai. | `BUG_FE_US_18_CANCEL_SYNC_KW_02` |
| Hợp đồng OpenAPI | — | chốt phiên bản tài liệu Thiết kế Frontend cụm Thu ngân Biên lai Công nợ cho giai đoạn nghiệm thu cuối Sprint 3, xác nhận đồng bộ với đặc tả `CASHIER_RECEIPTS_DEBTS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phân quyền (RBAC) | Tuyến `/cashier` cấp quyền cho `ADMIN` ở tab Biên lai, Hủy biên lai và Công nợ; không khóa `BANK_TRANSFER` với `ACCOUNTANT`; chưa tích hợp xác nhận nộp thừa (`confirm_overpayment`), lọc `fee_type_id`/`overdue_only`/`status` & nút xuất Excel/PDF công nợ và liệt kê biến state React/số dòng code-first, dùng cụm `hộ gia đình`. | Điều chỉnh phân quyền UI theo SoD 5 vai trò (chặn `ADMIN`, mở công nợ cho `BQT` & `ACCOUNTANT`, giới hạn hủy biên lai chỉ `ACCOUNTANT` và kênh `BANK_TRANSFER` cho `ACCOUNTANT`). | Đồng bộ theo phiên bản |
| Xuất báo cáo | — | Bổ sung hộp xác nhận nộp thừa (`AC-19.5`), vô hiệu hóa in PDF biên lai đã hủy, bộ lọc & nút xuất Excel/PDF báo cáo công nợ (`AC-21.1`, `AC-21.2`), chuẩn hóa thuật ngữ SSOT và gỡ biến state/số dòng code-first. | `AC-19.5`, `AC-21.1`, `AC-21.2` |
