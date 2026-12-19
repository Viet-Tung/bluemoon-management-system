# Thiết kế Frontend cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATIONS.md](../../../specs/sprint_3/DONATIONS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [DONATIONS.md](../backend/DONATIONS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Quỹ Đóng góp Tự nguyện ở tầng Frontend gồm màn hình quản trị quyên góp (`/donations` trong `DonationsPage.tsx`) và tab đợt vận động / đóng góp của hộ trên Cổng cư dân (`PortalPage.tsx`):

```text
frontend/src/
├── App.tsx                                    # /donations (RoleRoute(['BQT', 'ACCOUNTANT', 'TREASURER'])) và /portal (RESIDENT)
├── index.css                                  # .print-portal-root phục vụ xem trước in phiếu thu đóng góp
├── utils/householdLookup.ts                   # lookupHouseholdsByKeyword tìm hộ đang hoạt động
├── types/index.ts                             # DonationCampaignStatus ('ACTIVE'|'CLOSED'), DonationCampaign, DonationStatus, Donation
├── api/index.ts                               # getDonationCampaigns/create/close, getDonations/create/receiptPdf/cancel, getPortalDonationCampaigns/Donations/ReceiptPdf
└── pages/
    ├── donations/DonationsPage.tsx            # Quản lý đợt vận động, phiếu thu QT, tải PDF & hủy (phân quyền theo vai trò)
    └── portal/PortalPage.tsx                  # Tab quỹ tự nguyện: tổng hợp đợt công khai + lịch sử & tải PDF của chính hộ mình
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Quy dong gop tu nguyen] --> B[RoleRoute BQT ACCOUNTANT TREASURER]
    B --> C[DonationsPage]
    C --> D[Tab Dot van dong quy - Tao / Dong chi cho ACCOUNTANT]
    C --> E[Tab Phieu thu QT - TREASURER & ACCOUNTANT]
    E --> E1[Tai PDF phieu xac nhan / Huy chi cho ACCOUNTANT]
    F[PortalPage /portal RESIDENT] --> G[Tong hop dot cong khai & Dong gop cua rieng ho + Tai PDF]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Tuyến `/donations` cho phép `BQT` (chỉ xem tab Đợt vận động quỹ), `ACCOUNTANT` (toàn quyền đợt vận động, chỉ nhập đóng góp `BANK_TRANSFER`, hủy phiếu) và `TREASURER` (chỉ xem các đợt `ACTIVE`, nhập đóng góp `CASH`/`BANK_TRANSFER`, tải/in PDF, ẩn nút hủy phiếu `AC-41.5`). Tài khoản `ADMIN` bị chặn khỏi tuyến `/donations`.
- **Màn hình Quỹ đóng góp tự nguyện (`DonationsPage.tsx`)**:
  - Tab Đợt vận động quỹ: Lọc trạng thái (`ALL`, `ACTIVE`, `CLOSED`), bảng `page_size = 20` hiển thị mã đợt, tên đợt, khoảng ngày, `total_collected`, `donation_count`, trạng thái; nút `Tạo đợt vận động` và `Đóng đợt` chỉ hiển thị cho `ACCOUNTANT`.
  - Tab Phiếu thu đóng góp (`ACCOUNTANT`, `TREASURER`): Lọc theo đợt, tìm hộ, trạng thái (`VALID`, `CANCELLED`); bảng `page_size = 20` hiển thị số phiếu `QT...`, đợt, hộ, số tiền, hình thức, thời gian thu, trạng thái, nút `Tải PDF / In phiếu` (`GET /donations/{id}/receipt`, vô hiệu hóa nếu phiếu đã hủy) và nút `Hủy phiếu` (chỉ hiển thị cho `ACCOUNTANT`, bắt buộc nhập `cancel_reason`).
  - Modal ghi nhận ủng hộ: Tích hợp khóa chọn phương thức theo vai trò (khóa `BANK_TRANSFER` cho `ACCOUNTANT`), sinh khóa `Idempotency-Key` chống gửi trùng.
- **Cổng cư dân (`PortalPage.tsx` — tab Đợt vận động quỹ)**:
  - Danh sách thẻ tổng hợp các đợt vận động công khai (`ACTIVE`/`CLOSED`) với `total_collected` và `donation_count` (`AC-41.3`).
  - Bảng lịch sử đóng góp quỹ tự nguyện của **chính hộ đang đăng nhập** (`GET /portal/donations`) kèm nút `Tải phiếu PDF` (`GET /portal/donations/{id}/receipt`, `AC-41.6`), ẩn hoàn toàn đóng góp của các hộ khác.

### Thành phần giao diện
- `DonationsPage`: Biểu mẫu tạo đợt, ghi nhận ủng hộ có khóa phương thức theo vai trò, modal hủy phiếu kèm lý do bắt buộc và trình xem/tải PDF phiếu xác nhận `QT...`.
- `PortalPage` (khối Quỹ tự nguyện): Khối thẻ tổng hợp công khai kết hợp bảng phiếu đóng góp riêng của hộ và nút tải PDF chính chủ.

### Quản lý trạng thái giao diện
- Trạng thái quản lý đợt vận động: danh sách đợt phân trang theo bộ lọc, dữ liệu biểu mẫu tạo đợt và trạng thái đóng đợt.
- Trạng thái quản lý phiếu thu đóng góp: danh sách phiếu phân trang, bộ lọc đợt/hộ/trạng thái, chọn hộ đang hoạt động, `Idempotency-Key` theo phiên gửi, lý do hủy phiếu bắt buộc và trạng thái tải tệp PDF.
- Trạng thái Cổng cư dân: danh sách đợt công khai, danh sách phiếu đóng góp của riêng hộ và trạng thái tải tệp PDF xác nhận.

### Tích hợp API
- Nhân sự (`/donations`): `GET /api/v1/donation-campaigns` (`BQT`, `ACCOUNTANT`, `TREASURER`), `POST /api/v1/donation-campaigns` (`ACCOUNTANT`), `POST /api/v1/donation-campaigns/{id}/close` (`ACCOUNTANT`), `GET /api/v1/donations`, `POST /api/v1/donations`, `GET /api/v1/donations/{id}/receipt`, `POST /api/v1/donations/{id}/cancel` (`ACCOUNTANT`).
- Cư dân (`/portal`, `RESIDENT`): `GET /api/v1/portal/donation-campaigns`, `GET /api/v1/portal/donations`, `GET /api/v1/portal/donations/{id}/receipt`.

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-40` / `AC-40.1` | `DonationsPage.tsx` (tab Đợt vận động quỹ), `create` campaign | Nút tạo đợt chỉ hiển thị cho `ACCOUNTANT` |
| `US-40` / `AC-40.2` | `DonationsPage.tsx` (modal ghi nhận ủng hộ) | Chỉ cho ghi nhận vào đợt `ACTIVE` chưa hết hạn |
| `US-40` / `AC-40.3` | `DonationsPage.tsx` (tab Đợt vận động quỹ), `close` campaign | Nút `Đóng đợt` chỉ hiển thị cho `ACCOUNTANT` |
| `US-41` / `AC-41.1` | `DonationsPage.tsx` (modal ghi nhận ủng hộ), `Idempotency-Key` | Khóa `BANK_TRANSFER` cho `ACCOUNTANT`; `TREASURER` chọn cả `CASH` |
| `US-41` / `AC-41.2` | `DonationsPage.tsx` (tab Phiếu thu đóng góp), `receiptPdf` | Tải/in PDF `QT...`, vô hiệu hóa nếu phiếu đã hủy |
| `US-41` / `AC-41.3` | `PortalPage.tsx` (tab Đợt vận động quỹ) | Tổng hợp công khai và lịch sử đóng góp của riêng hộ |
| `US-41` / `AC-41.4` | `DonationsPage.tsx` (modal hủy phiếu), `cancel` donation | `ACCOUNTANT` hủy phiếu kèm `cancel_reason` bắt buộc |
| `US-41` / `AC-41.5` | `DonationsPage.tsx` (tab Phiếu thu đóng góp) | Ẩn nút `Hủy phiếu` đối với `TREASURER` |
| `US-41` / `AC-41.6` | `PortalPage.tsx` (tab Đợt vận động quỹ), `ReceiptPdf` | Nút `Tải phiếu PDF` chính chủ (`GET /portal/donations/{id}/receipt`) |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `DonationsPage.tsx` | Chỉ có bản phác thảo cục bộ chưa kết nối API | Khởi tạo màn hình 2 tab `campaigns`, `donations` kèm in phiếu `QT...` qua `.print-portal-root` | Khởi tạo phiên bản |
| `PortalPage.tsx` & định tuyến | Chưa có tab quỹ trên Portal và route `/donations` | Bổ sung tab `campaigns` công khai trên `PortalPage.tsx` và cấu hình `App.tsx`, `Sidebar.tsx` | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Chốt thiết kế cuối Sprint 3 | Chưa xác nhận đối chiếu cuối kỳ | Chốt tài liệu khớp `DONATIONS.md`, thiết kế BE, `docs/openapi.yaml` và `WL-026` | Nghiệm thu cuối Sprint 3 |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| `RoleRoute` `/donations` | Cấp quyền tuyến `/donations` cho `ADMIN` | Đổi sang `RoleRoute(['BQT', 'ACCOUNTANT', 'TREASURER'])`, chặn `ADMIN` | Đồng bộ SSOT |
| Phân quyền thao tác UI | Chưa tách thao tác `ACCOUNTANT`/`TREASURER`/`BQT` | `ACCOUNTANT` tạo/đóng/hủy & chỉ thu `BANK_TRANSFER`; `TREASURER` ẩn nút hủy; `BQT` chỉ xem | `AC-41.5` |
| Bộ lọc `DRAFT` | Giữ trạng thái `DRAFT` ở tab đợt vận động | Đã gỡ `DRAFT`; chỉ lọc `ALL`, `ACTIVE`, `CLOSED` | Đồng bộ SSOT |
| Tải PDF nhân sự | Chưa tích hợp `/donations/{id}/receipt` | Bổ sung nút `Tải PDF / In phiếu` (vô hiệu khi phiếu hủy) | `AC-41.2` |
| Lịch sử & PDF trên Portal | Chưa tích hợp `/portal/donations` và `/receipt` | Bổ sung bảng đóng góp của hộ và nút `Tải phiếu PDF` chính chủ | `AC-41.3`, `AC-41.6` |
| Biến state & thuật ngữ cũ | Liệt kê tên biến state, số dòng code-first, dùng `hộ gia đình` | Đã gỡ biến state/số dòng code-first và chuẩn hóa `hộ` | Đồng bộ SSOT |
