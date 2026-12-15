# Thiết kế Frontend cụm Quỹ Đóng góp Tự nguyện

## Phiên bản hiện tại
v1.1

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [DONATIONS.md](../../../specs/sprint_3/DONATIONS.md) (`v1.2`)
- Thiết kế Backend tương ứng: [DONATIONS.md](../backend/DONATIONS.md) (`v1.2`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Quỹ Đóng góp Tự nguyện ở tầng Frontend gồm màn hình quản trị quyên góp cho nhân sự (`/donations` trong `DonationsPage.tsx`) và tab xem tổng hợp đợt vận động cho cư dân trong `PortalPage.tsx`:

```text
frontend/src/
├── App.tsx                                    # /donations (ADMIN, ACCOUNTANT, TREASURER) và /portal (RESIDENT)
├── index.css                                  # .print-portal-root dùng để in phiếu thu đóng góp QT...
├── utils/householdLookup.ts                   # lookupHouseholdsByKeyword tìm hộ trong modal tạo/lọc đóng góp
├── types/index.ts                             # DonationCampaignStatus, DonationCampaign, DonationStatus, Donation
├── api/index.ts                               # getDonationCampaigns/create/close, getDonations/create/cancel, getPortalDonationCampaigns
└── pages/
    ├── donations/DonationsPage.tsx            # Quản lý đợt vận động, phiếu thu QT & in phiếu (1.515 dòng)
    └── portal/PortalPage.tsx                  # Tab 'campaigns' chỉ hiển thị tổng hợp các đợt công khai cho cư dân
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Quy dong gop tu nguyen] --> B[RoleRoute ADMIN ACCOUNTANT TREASURER]
    B --> C[DonationsPage]
    C --> D[Tab Dot van dong quy -> Modal Tao / Nut Dong dot]
    C --> E[Tab Phieu thu dong gop -> Modal Ghi nhan QT / Huy / Xem & In phieu]
    F[PortalPage /portal RESIDENT] --> G[Tab Dot van dong quy campaigns - Chi xem tong hop]
```

### Bố cục màn hình
- **Màn hình Quỹ đóng góp tự nguyện (`DonationsPage.tsx`)**:
  - Tab `campaigns` (`Đợt vận động quỹ`): Lọc trạng thái (`ALL`, `DRAFT`, `ACTIVE`, `CLOSED`), bảng phân trang `PAGE_SIZE = 20` hiển thị mã đợt, tên đợt, khoảng ngày, tổng tiền quyên góp (`total_collected`), số lượt đóng góp (`donation_count`), trạng thái và nút `Đóng đợt` (khi `status !== 'CLOSED'`); nút `Tạo đợt vận động`.
  - Tab `donations` (`Phiếu thu đóng góp`): Bộ lọc theo đợt (`filterCampaignId`), tìm kiếm hộ (`filterHhSearchQuery` dùng `lookupHouseholdsByKeyword`) và trạng thái (`ALL`, `VALID`, `CANCELLED`); bảng `PAGE_SIZE = 20` hiển thị số phiếu `QT...`, đợt vận động, hộ gia đình, số tiền, hình thức, thời gian thu, trạng thái, nút `Xem & In phiếu` và nút `Hủy phiếu`.
- **Phiếu thu đóng góp in trình duyệt (`printVoucher`)**: Mở `Modal` xem phiếu và kết xuất đồng thời vào `createPortal(..., document.body)` (`.print-portal-root`) để in bằng `window.print()`.
- **Góc nhìn cư dân trên `PortalPage.tsx` (tab `campaigns` — `Đợt vận động quỹ`)**: Hiển thị lưới thẻ 2 cột liệt kê các đợt vận động công khai (`ACTIVE`/`CLOSED`) cùng `total_collected` và `donation_count`, không hiển thị phiếu chi tiết của từng hộ.

### Thành phần giao diện
- `DonationsPage`: 4 `Modal` gồm `Tạo đợt vận động quỹ tự nguyện`, `Ghi nhận phiếu thu đóng góp tự nguyện`, `Hủy phiếu thu {voucher_no}` và `Phiếu thu đóng góp tự nguyện {voucher_no}` (hỗ trợ `window.print()`).

### Quản lý trạng thái giao diện
- **`DonationsPage`**: `activeTab` (`'campaigns' | 'donations'`), `allCampaigns`, `campaigns` (`campaignTotal`, `campaignPage`, `campaignStatusFilter`), `donations` (`donationTotal`, `donationPage`, `filterCampaignId`, `filterHouseholdId`, `filterDonationStatus`), state tìm hộ ở bộ lọc & modal (`lookupHouseholdsByKeyword`), `cancelModalDonation`, `cancelReason`, `printVoucher`.

### Tích hợp API
- Nhân sự (`/donations`): `ApiClient.getDonationCampaigns`, `createDonationCampaign`, `closeDonationCampaign`, `getDonations`, `createDonation`, `cancelDonation`.
- Cư dân (`/portal`): `ApiClient.getPortalDonationCampaigns({ page, page_size: 20 })` gọi `GET /api/v1/portal/donation-campaigns`.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có giao diện chính thức cho quản lý quỹ đóng góp tự nguyện (bản mẫu `1bb669f` đã bị dọn ở `fb3a1f4`).

#### Nội dung mới
Commits `b57e9d4`, `140d0b3` (`07/12/2026`) và `2ce5c37` xây dựng hoàn chỉnh `DonationsPage.tsx`, tab `campaigns` trong `PortalPage.tsx` và gắn route phân quyền tại `App.tsx`/`Sidebar.tsx`.

### v1.1

#### Nội dung cũ
Cần chốt đồng bộ tài liệu thiết kế Frontend khớp `HEAD`.

#### Nội dung mới
Hoàn tất rà soát và đồng bộ Thiết kế Frontend cụm Quỹ Đóng góp Tự nguyện khớp 100% mã nguồn `HEAD`.
