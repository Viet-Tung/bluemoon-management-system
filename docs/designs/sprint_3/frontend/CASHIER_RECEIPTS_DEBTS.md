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

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-18` / `AC-18.1` | `CashierPage.tsx` (tab Quầy thu ngân), `cashierSearch` (`GET /api/v1/cashier/search`) | Ô tìm kiếm nhanh hộ gợi ý trong `<= 1` giây |
| `US-18` / `AC-18.2` | `CashierPage.tsx` (tab Quầy thu ngân), `CashierHousehold`, `DebtItem` | Hiển thị nợ phí, Số dư có và `unpaid_utility_bills` tách biệt |
| `US-19` / `AC-19.1` | `CashierPage.tsx`, `createPayment` (`POST /api/v1/payments`) | Cập nhật khoản nộp đủ `PAID` và modal kết quả |
| `US-19` / `AC-19.2` | `CashierPage.tsx` (chế độ `Chọn khoản gạch nợ`) | Gửi `allocations` theo từng khoản cụ thể |
| `US-19` / `AC-19.3` | `CashierPage.tsx` (biểu mẫu thu tiền) | Chặn/hiển thị lỗi khi `amount <= 0` |
| `US-19` / `AC-19.4` | `CashierPage.tsx` (tab Quầy thu ngân), `Header.tsx` | Chọn hộ nhanh và hoàn tất thao tác trên cùng màn hình |
| `US-19` / `AC-19.5` | `CashierPage.tsx` (hộp thoại xác nhận nộp vượt), `createPayment` | Gửi `confirm_overpayment` khi `amount > tổng nợ` |
| `US-19` / `AC-19.6` | `CashierPage.tsx` (chế độ `Tự động (Kỳ cũ trước)`) | Gạch nợ FIFO khi không chọn khoản thủ công |
| `US-19` / `AC-19.7` | `CashierPage.tsx` (biểu mẫu thu tiền) | `ACCOUNTANT` ghi nhận `BANK_TRANSFER` kèm ghi chú bắt buộc |
| `US-19` / `AC-19.8` | `CashierPage.tsx` (biểu mẫu thu tiền) | Khóa lựa chọn `CASH` đối với `ACCOUNTANT` |
| `US-20` / `AC-20.1` | `CashierPage.tsx` (tab Lịch sử Biên lai), `downloadPaymentReceipt` | Tải/in biên lai PDF `BL...` (`GET /api/v1/payments/{id}/receipt`) |
| `US-20` / `AC-20.2` | `CashierPage.tsx` (tab Lịch sử Biên lai) | Gắn `(Bản sao)` khi `print_count >= 2`; vô hiệu hóa in biên lai đã hủy |
| `US-21` / `AC-21.1` | `CashierPage.tsx` (tab Theo dõi Công nợ), `getDebtReport` | Lọc kỳ/khoản/trạng thái, nút `Xuất Excel` / `Xuất PDF` |
| `US-21` / `AC-21.2` | `CashierPage.tsx` (tab Theo dõi Công nợ), `DebtRow` | Lọc `overdue_only` và đánh dấu dòng quá hạn kèm `days_overdue` |
| `US-22` / `AC-22.1` | `CashierPage.tsx` (modal hủy biên lai), `cancelPayment` | Chỉ `ACCOUNTANT` hủy qua `POST /api/v1/payments/{id}/cancel` |
| `US-22` / `AC-22.2` | `App.tsx` (`RoleRoute`), `Sidebar.tsx`, `CashierPage.tsx` | Ẩn nút hủy với `TREASURER`; chặn `ADMIN`/`BQT` khỏi hủy |
| `US-22` / `AC-22.3` | `CashierPage.tsx` (modal hủy biên lai) | Bắt buộc nhập `cancel_reason` trước khi gửi hủy |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `CashierPage.tsx` | Chỉ có bản phác thảo cục bộ chưa kết nối API | Khởi tạo thiết kế với 3 tab `counter`, `receipts`, `debts` | Khởi tạo phiên bản |
| `utils/format.ts`, `utils/householdLookup.ts`, `ApiClient` | Chưa có thiết kế tiện ích và phương thức gọi API thu ngân | Bổ sung `utils/format.ts`, `utils/householdLookup.ts` và tích hợp `ApiClient` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nhãn `(Bản sao)` | Hiển thị `(Bản sao)` ngay khi `p.print_count >= 1` | Đổi điều kiện sang `p.print_count > 1` (từ lần in thứ 2) | `BUG_FE_US_20_PRINT_COPY_BADGE_01` |
| `allocationMode` | Giữ nguyên `allocationMode` lệch khi `unpaid_items = 0` | Đặt lại `allocationMode = 'auto'` khi `unpaid_items.length === 0` | `BUG_FE_US_20_PRINT_COPY_BADGE_01` |
| `selectedHouseholdRef` / `preferredHidRef` | Thiếu tham chiếu giữ hộ ổn định khi tải lại | Bổ sung `preferredHidRef` và `selectedHouseholdRef` giữ ngữ cảnh hộ | `BUG_FE_US_20_PRINT_COPY_BADGE_01` |
| `Header.tsx` (Omnibox `TREASURER`) | Nút xem nhanh mở nhầm căn hộ chưa gắn hộ | Kiểm tra `household_id` trước khi hiện `Mở tại Quầy thu ngân` | `BUG_FE_US_23_TREASURER_PREVIEW_04` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `refreshKw` sau hủy biên lai | Ưu tiên `debouncedSearch` trước mã căn hộ/mã hộ | Đổi thứ tự `apartment_code \|\| household_code \|\| debouncedSearch \|\| head_name` | `BUG_FE_US_18_CANCEL_SYNC_KW_02` |
| Chốt nghiệm thu Sprint 3 | Chưa xác nhận đồng bộ cuối kỳ | Chốt tài liệu khớp `CASHIER_RECEIPTS_DEBTS.md`, thiết kế BE và `docs/openapi.yaml` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| RBAC tuyến `/cashier` | Cấp quyền `ADMIN` trên tab Biên lai, Hủy và Công nợ | Chặn `ADMIN`, mở Công nợ cho `BQT` và `ACCOUNTANT` | Đồng bộ SSOT |
| Quyền hủy biên lai | Hiển thị nút hủy vượt phạm vi vai trò | Giới hạn nút `Hủy biên lai` chỉ cho `ACCOUNTANT` | Đồng bộ SSOT |
| Kênh thu `ACCOUNTANT` | Chưa khóa `BANK_TRANSFER` đối với `ACCOUNTANT` | Khóa chọn `CASH`, chỉ cho `ACCOUNTANT` chọn `BANK_TRANSFER` | Đồng bộ SSOT |
| Xác nhận nộp thừa | Chưa có hộp thoại `confirm_overpayment` | Bổ sung hộp thoại xác nhận nộp vượt phải nộp | `AC-19.5` |
| Biên lai đã hủy | Chưa vô hiệu hóa nút in PDF biên lai đã hủy | Vô hiệu hóa in PDF đối với biên lai `CANCELLED` | `AC-20.2` |
| Bộ lọc & xuất báo cáo nợ | Thiếu lọc `fee_type_id`, `overdue_only`, `status` và nút xuất tệp | Bổ sung 3 bộ lọc cùng nút `Xuất Excel` / `Xuất PDF` | `AC-21.1`, `AC-21.2` |
| Biến state & thuật ngữ cũ | Liệt kê biến state React, số dòng code-first, dùng `hộ gia đình` | Đã gỡ biến state/số dòng code-first và chuẩn hóa thuật ngữ SSOT | Đồng bộ SSOT |
