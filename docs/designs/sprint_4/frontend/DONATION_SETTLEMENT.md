# Thiết kế Frontend cụm Quyết toán Quỹ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATION_SETTLEMENT.md](../../../specs/sprint_4/DONATION_SETTLEMENT.md) (`v2.0`)
- Thiết kế Backend tương ứng: [DONATION_SETTLEMENT.md](../backend/DONATION_SETTLEMENT.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Quyết toán Quỹ ở tầng Frontend được tích hợp vào màn hình Báo cáo quyết toán hoặc tab `Quyết toán Quỹ tự nguyện` dành cho `ACCOUNTANT` và `BQT`, gọi trực tiếp `ApiClient` và tiện ích tải tệp nhị phân:

```text
frontend/src/
├── App.tsx                                        # Tuyến báo cáo quyết toán (RoleRoute(['ACCOUNTANT', 'BQT']))
├── utils/format.ts                                # formatVND, triggerBlobDownload
├── types/index.ts                                 # DonationSettlementRow, DonationSettlementReport
├── api/index.ts                                   # getDonationSettlements({ format, campaign_id, from, to })
└── pages/reports/ReportsPage.tsx                  # Tab `donation-settlements` tổng hợp và xuất Excel/PDF mẫu Phường (AC-42.1)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Quyet toan Quy] --> B[RoleRoute ACCOUNTANT BQT]
    B --> C["ReportsPage (tab=donation-settlements)"]
    C --> D[Chon dot van dong / khoang ngay from..to]
    D --> E[Hien thi bang tong hop chi tinh phieu VALID]
    E --> F[Bam Xuat Excel / Xuat PDF mau Phuong]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Chỉ hiển thị menu và cho phép `ACCOUNTANT` cùng `BQT` truy cập tuyến Quyết toán Quỹ (`ADMIN`, `TREASURER`, `RESIDENT` bị chặn).
- **Thanh lọc & hành động**: Bộ chọn đợt vận động (`campaign_id`, tùy chọn lọc riêng đợt đã `CLOSED` hoặc xem toàn bộ), khoảng ngày (`from`, `to`), nút `Áp dụng lọc` và hai nút `Xuất Excel` / `Xuất PDF` biểu mẫu Phường (`AC-42.1`).
- **Thẻ tổng quan & Bảng quyết toán**:
  - Thẻ tổng tiền quyên góp hợp lệ toàn kỳ (`grand_total_collected`).
  - Bảng chi tiết từng đợt: `Mã đợt`, `Tên quỹ vận động`, `Ngày bắt đầu – Ngày kết thúc`, `Trạng thái` (`Đang mở` / `Đã đóng`), `Số hộ đóng góp` (`contributing_households`), `Số phiếu hợp lệ` (`valid_voucher_count`) và `Tổng thu hợp lệ` (`total_collected`).

### Thành phần giao diện
- `ReportsPage` (tab `donation-settlements`): Biểu mẫu lọc đợt/ngày kèm kiểm tra `from <= to`, bảng tổng hợp số liệu khớp phiếu `VALID` và bộ nút tải tệp Excel/PDF chuẩn mẫu Phường.

### Quản lý trạng thái giao diện
- Trạng thái tham số lọc (`campaign_id`, khoảng ngày `from..to`), dữ liệu báo cáo `DonationSettlementReport` từ máy chủ, trạng thái đang tải bảng và trạng thái đang xuất tệp nhị phân `.xlsx`/`.pdf` (hiển thị thông báo lỗi cụ thể nếu khoảng ngày không hợp lệ hoặc mất kết nối).

### Tích hợp API
- Báo cáo tổng hợp JSON (`ACCOUNTANT`, `BQT`): `GET /api/v1/reports/donation-settlements?format=json&campaign_id=...&from=...&to=...`.
- Xuất biểu mẫu Phường (`ACCOUNTANT`, `BQT`): `GET /api/v1/reports/donation-settlements?format=xlsx|pdf&campaign_id=...&from=...&to=...` tải trực tiếp tệp nhị phân về máy người dùng.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-42 / AC-42.1` | `ReportsPage` (`pages/reports/ReportsPage.tsx`, tab `donation-settlements`), `api/index.ts` (`getDonationSettlements`), `types/index.ts` (`DonationSettlementRow`, `DonationSettlementReport`), `App.tsx` (`RoleRoute(['ACCOUNTANT', 'BQT'])`) | Lọc `campaign_id`, `from..to` (kiểm tra `from <= to`); hiển thị `grand_total_collected`, `contributing_households`, `valid_voucher_count`, `total_collected` và nút `Xuất Excel`/`Xuất PDF` mẫu Phường. |
| `US-26 / AC-26.1` (tham chiếu) | `ReportsPage` (tab `donation-settlements`), `utils/format.ts` (`triggerBlobDownload`) | Tải trực tiếp tệp nhị phân `.xlsx`/`.pdf` theo cùng bộ lọc với bảng tổng hợp. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc thành phần FE | Chưa có | Phân rã `App.tsx`, `utils/format.ts`, `types/index.ts`, `api/index.ts`, `pages/reports/ReportsPage.tsx` (tab `donation-settlements`). | `US-42` |
| Phân quyền tuyến | Chưa có | Khóa route bằng `RoleRoute(['ACCOUNTANT', 'BQT'])`; ẩn menu với `ADMIN`, `TREASURER`, `RESIDENT`. | `US-42`, `Ma trận R16/R17` |
| Bố cục & sơ đồ chuyển màn | Chưa có | Thiết kế bộ lọc `campaign_id`/`from..to`, thẻ `grand_total_collected`, bảng chi tiết đợt và nút Xuất Excel/PDF. | `AC-42.1` |
| Trạng thái & tích hợp API | Chưa có | Thiết kế state tải/xuất tệp và gọi `GET /api/v1/reports/donation-settlements` (`json`/`xlsx`/`pdf`). | `AC-42.1`, [openapi.yaml](../../../openapi.yaml) |
