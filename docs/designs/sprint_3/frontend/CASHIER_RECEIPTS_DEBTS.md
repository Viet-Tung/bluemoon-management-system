# Thiết kế Frontend cụm Thu ngân Biên lai Công nợ

## Phiên bản hiện tại
v1.2

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [CASHIER_RECEIPTS_DEBTS.md](../../../specs/sprint_3/CASHIER_RECEIPTS_DEBTS.md) (`v1.3`)
- Thiết kế Backend tương ứng: [CASHIER_RECEIPTS_DEBTS.md](../backend/CASHIER_RECEIPTS_DEBTS.md) (`v1.3`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Toàn bộ nghiệp vụ thu ngân, tra cứu công nợ, lịch sử biên lai PDF và hủy biên lai sai đặt tập trung trong `CashierPage.tsx` (`/cashier`), kết hợp hàm tiện ích định dạng/tải nhị phân tại `utils/format.ts` và tra cứu hộ tại `utils/householdLookup.ts`:

```text
frontend/src/
├── App.tsx                                    # Route /cashier (RoleRoute(['TREASURER', 'ACCOUNTANT', 'ADMIN']))
├── components/layout/Sidebar.tsx              # Mục "Quầy thu ngân & Công nợ"
├── components/layout/Header.tsx               # Nút "Mở tại Quầy thu ngân" trên modal xem nhanh của TREASURER
├── utils/
│   ├── format.ts                              # generateIdempotencyKey, triggerBlobDownload, formatVND, formatDateTimeVN
│   └── householdLookup.ts                     # lookupHouseholdsByKeyword (tìm hộ cho lọc biên lai)
├── types/index.ts                             # CashierHousehold, DebtItem, Payment, CreditEntry, DebtReport
├── api/index.ts                               # cashierSearch, getPayments, createPayment, cancelPayment, downloadPaymentReceipt, getDebtReport
└── pages/cashier/CashierPage.tsx              # Giao diện 3 tab counter | receipts | debts (2.070 dòng)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Route TREASURER ACCOUNTANT ADMIN] --> B[CashierPage]
    B --> C[Tab Quay thu ngan counter - an voi ADMIN]
    B --> D[Tab Lich su Bien lai receipts]
    B --> E[Tab Theo doi Cong no debts - ADMIN ACCOUNTANT]
    C --> F[Thu tien ACID -> Modal Thu tien thanh cong]
    D --> G[Modal Chi tiet / In PDF / Huy bien lai]
    E -- Bam Thu tien --> C
```

### Bố cục màn hình
- **Tab Quầy thu ngân (`counter`, dành cho `TREASURER` và `ACCOUNTANT`)**:
  - Ô tìm kiếm nhanh hộ (`searchTerm` / `debouncedSearch`) hỗ trợ đồng bộ từ Omnibox (`?q=...&hid=...`) và nút `Thu tiền` ở tab công nợ.
  - Bảng danh sách khoản phí chưa nộp đủ (`unpaid_items`), chọn chế độ gạch nợ `Tự động (Kỳ cũ trước)` hoặc `Chọn khoản gạch nợ` (`selectedAllocMap`), thẻ hiển thị tổng nợ và nút mở `Modal Sổ dư có`, biểu mẫu nhập `payAmount`, `payMethod`, `referenceNo`, `payNote` và hiển thị mã chống trùng `idempotencyKey.slice(0, 8)...`.
- **Tab Lịch sử Biên lai (`receipts`)**: Bộ lọc theo trạng thái (`ALL`, `VALID`, `CANCELLED`), hộ gia đình (`lookupHouseholdsByKeyword`), khoảng ngày (`payFromFilter`, `payToFilter`), bảng phân trang `PAGE_SIZE = 20` kèm nhãn số lần in (`p.print_count > 1 ? ' (Bản sao)' : ''`), các nút `Xem chi tiết`, `Xuất / In biên lai PDF`, và `Hủy biên lai thu sai` (chỉ `ADMIN`, `ACCOUNTANT`).
- **Tab Theo dõi Công nợ (`debts`, dành cho `ADMIN` và `ACCOUNTANT`)**: Bộ lọc kỳ thu (`debtPeriodId`) và từ khóa tìm nhanh client (`debtSearchKw`), bảng hộ nợ đọng từ `getDebtReport({ billing_period_id })` kèm nút `Thu tiền` (nhảy về tab `counter` gắn `preferredHidRef`).

### Thành phần giao diện
- `CashierPage`: 4 `Modal` nghiệp vụ gồm `Thu tiền thành công — {receipt_no}`, `Chi tiết biên lai {receipt_no}`, `Hủy biên lai {receipt_no}` (bắt buộc nhập `cancelReason`) và `Sổ dư có — {label}`.

### Quản lý trạng thái giao diện
- Tab & Tham chiếu: `activeTab` (`'counter' | 'receipts' | 'debts'`), `selectedHousehold`, `selectedHouseholdRef`, `preferredHidRef`, `allocationMode` (`'auto' | 'manual'`), `selectedAllocMap`, `payAmount`, `payMethod`, `idempotencyKey`, `debtSyncError`.
- Biên lai & Công nợ: `payments`, `paymentsTotal`, `paymentsPage` (`PAGE_SIZE = 20`), `downloadingReceiptId`, `cancelTarget`, `cancelReason`, `creditModalData`, `debtReport: DebtReport | null`.

### Tích hợp API
- Quầy thu: `ApiClient.cashierSearch(q)`, `ApiClient.createPayment(payload, idempotencyKey)`, `ApiClient.getHouseholdCredit(householdId)`.
- Biên lai: `ApiClient.getPayments(...)`, `ApiClient.getPayment(id)`, `ApiClient.downloadPaymentReceipt(id)` (nhận `blob` chuyển qua `triggerBlobDownload`), `ApiClient.cancelPayment(id, cancelReason)` (sau khi hủy ưu tiên truy vấn lại `activeHh.apartment_code || activeHh.household_code || debouncedSearch`).
- Công nợ: `ApiClient.getDebtReport({ billing_period_id })`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
- Chưa có thiết kế màn hình Quầy thu ngân chính thức; trước đó chỉ có giao diện phác thảo cục bộ ban đầu chưa kết nối API.

#### Nội dung mới
- Thiết lập thiết kế Frontend ban đầu cho cụm Thu ngân, Biên lai Điện tử và Công nợ gồm màn hình `CashierPage.tsx` (3 tab `counter`, `receipts`, `debts`), các tiện ích `utils/format.ts` và `utils/householdLookup.ts`, cùng các phương thức tích hợp trong `ApiClient`.

### v1.1

#### Nội dung cũ
- Qua kiểm thử tích hợp Frontend, phát hiện các lỗi: hiển thị sai nhãn `(Bản sao)` ngay từ lần in đầu tiên (`p.print_count >= 1`), giữ nguyên `allocationMode` lệch khi `unpaid_items = 0`, thiếu tham chiếu giữ hộ ổn định (`selectedHouseholdRef`/`preferredHidRef`) và nút xem nhanh Omnibox cho `TREASURER` mở nhầm căn hộ chưa gắn hộ (`BUG_FE_US_20_PRINT_COPY_BADGE_01`, `BUG_FE_US_23_TREASURER_PREVIEW_04`).

#### Nội dung mới
- Điều chỉnh điều kiện hiển thị nhãn bản sao thành `p.print_count > 1` để chỉ gắn `(Bản sao)` từ lần in thứ 2 trở đi, đồng bộ với logic đánh dấu PDF ở Backend.
- Đặt lại `allocationMode = 'auto'` khi `unpaid_items.length === 0` để tránh kẹt chế độ chọn khoản thủ công khi hết nợ, đồng thời dùng `preferredHidRef` và `selectedHouseholdRef` để giữ đúng ngữ cảnh hộ đang chọn qua các lần tải lại.
- Bổ sung kiểm tra `household_id` trước khi hiển thị nút `Mở tại Quầy thu ngân` trên `Header.tsx` nhằm tránh điều hướng đến căn hộ không có hộ đang cư trú.

### v1.2

#### Nội dung cũ
- Qua kiểm thử tích hợp luồng hủy biên lai trên `CashierPage.tsx`, phát hiện thao tác tải lại công nợ sau khi hủy ưu tiên từ khóa `debouncedSearch` trước mã căn hộ/mã hộ, có thể nạp nhầm hộ khác nếu từ khóa tìm kiếm đang mở rộng (`BUG_FE_US_18_CANCEL_SYNC_KW_02`).

#### Nội dung mới
- Cập nhật thứ tự ưu tiên từ khóa làm mới công nợ thành `refreshKw = activeHh.apartment_code || activeHh.household_code || debouncedSearch || activeHh.head_name || ''` để tải lại chính xác hộ vừa hủy biên lai.
- Hoàn thiện và đóng băng tài liệu Thiết kế Frontend cụm Thu ngân Biên lai Công nợ cho giai đoạn nghiệm thu cuối Sprint 3, xác nhận đồng bộ với đặc tả `CASHIER_RECEIPTS_DEBTS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`.
