# Thiết kế Frontend cụm Báo cáo Điều hành

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [REPORTS_DASHBOARD.md](../../../specs/sprint_4/REPORTS_DASHBOARD.md) (`v2.0`)
- Thiết kế Backend tương ứng: [REPORTS_DASHBOARD.md](../backend/REPORTS_DASHBOARD.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Báo cáo Điều hành ở tầng Frontend đặt tại Trang chủ điều hành (`DashboardPage.tsx` tại `/dashboard`) và màn hình Báo cáo tổng hợp (`ReportsPage.tsx` tại `/reports`), thực hiện phân tách hiển thị theo vai trò `BQT` và `ACCOUNTANT`:

```text
frontend/src/
├── App.tsx                                    # /dashboard (RoleRoute(['BQT', 'ACCOUNTANT'])), /reports (RoleRoute(['BQT', 'ACCOUNTANT']))
├── components/layout/Sidebar.tsx              # Điều hướng Trang chủ điều hành & Báo cáo theo 5 vai trò
├── utils/format.ts                            # formatVND, triggerBlobDownload
├── types/index.ts                             # Dashboard, RevenueReport, RevenueRow, DebtReport, DemographicsReport
├── api/index.ts                               # getDashboard, getRevenueReport, getDebtReport, getDemographicsReport
└── pages/
    ├── dashboard/DashboardPage.tsx            # KPI thu phí, biểu đồ theo tháng + khối dân cư/cảnh báo riêng BQT
    └── reports/ReportsPage.tsx                # 3 tab: Tổng thu (3 luồng) & Tiến độ kỳ | Công nợ | Cơ cấu nhân khẩu (chỉ BQT)
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Dang nhap BQT / ACCOUNTANT] --> B[DashboardPage /dashboard]
    B --> B1[Chon ky thu -> Tai KPI & bieu do trong <= 2s]
    B --> B2[Khoi dan cu & Canh bao <= 15 ngay / Qua han - Chi BQT]
    A --> C[ReportsPage /reports]
    C --> D[Tab Tong thu 3 luong & Tien do ky -> Xuat XLSX/PDF]
    C --> E[Tab Cong no -> Xuat XLSX/PDF]
    C --> F[Tab Co cau Nhan khau - Chi BQT -> Xuat XLSX/PDF]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Tuyến `/dashboard` và `/reports` mở cho `BQT` và `ACCOUNTANT` (`ADMIN`, `TREASURER`, `RESIDENT` bị chặn; riêng `ADMIN` điều hướng mặc định vào màn hình Quản trị tài khoản/Nhật ký theo `D-11`). Tab và mục gọi `Cơ cấu nhân khẩu` chỉ hiển thị với **`BQT`**.
- **Trang chủ điều hành (`DashboardPage.tsx`)**:
  - Bộ lọc kỳ thu (`billing_period_id`): cho phép chuyển kỳ nhanh để cập nhật số liệu trong tối đa `2` giây (`AC-43.1`).
  - Khu vực Tài chính (hiển thị cho cả `BQT` và `ACCOUNTANT`): 4 thẻ KPI (`Phải thu kỳ hiện tại`, `Đã thu kỳ hiện tại`, `Tỷ lệ hoàn thành thu %`, `Tổng công nợ`) kèm biểu đồ cột/đường thu nhập theo tháng (`monthly_revenue`).
  - Khu vực Cư trú & Điều hành (chỉ hiển thị với **`BQT`** — ẩn hoàn toàn khối này đối với `ACCOUNTANT` theo `AC-43.3`): thẻ `Tổng số hộ`, `Tổng nhân khẩu`, `Đề nghị chỉnh sửa chờ duyệt`, cùng bảng cảnh báo tạm trú/tạm vắng sắp hết hạn (`<= 15` ngày) và đã quá hạn (`is_overdue = true` kèm nhãn đỏ và số ngày quá hạn `days_overdue`, `AC-09.1`, `AC-09.2`).
- **Màn hình Báo cáo (`ReportsPage.tsx`)**:
  - Tab **Báo cáo thu phí & Thống kê kỳ** (`US-24`, `US-25`, `US-26`): Bộ lọc `from..to`, `group_by`, và `billing_period_id`; hiển thị 3 thẻ tổng thu tách biệt (`Phí quản lý dịch vụ`, `Thu hộ tiện ích`, `Quỹ tự nguyện`), khối thống kê kỳ (`Số hộ đã nộp đủ`, `Nộp một phần`, `Chưa nộp`, `Tỷ lệ hoàn thành %` theo `AC-17.1`), bảng chi tiết và nút `Xuất Excel` / `Xuất PDF`.
  - Tab **Báo cáo công nợ** (`US-21`, `US-26`): Bảng tổng hợp hộ nợ quá hạn kèm `Xuất Excel` / `Xuất PDF`.
  - Tab **Thống kê nhân khẩu** (`US-27`, chỉ `BQT`): Biểu đồ/bảng phân bổ theo giới tính và 4 nhóm tuổi (`0-5`, `6-17`, `18-59`, `60+`) chỉ tính thường trú hiện tại, kèm nút `Xuất Excel` / `Xuất PDF`.

### Thành phần giao diện
- `DashboardPage`: Tổ chức thẻ KPI tài chính, biểu đồ doanh thu trực quan theo tháng và danh sách cảnh báo cư trú tương tác nhanh cho `BQT`.
- `ReportsPage`: Điều hướng tab theo vai trò, bảng tổng hợp dữ liệu tách 3 luồng thu và bộ nút tải báo cáo `.xlsx`/`.pdf` có dấu tiếng Việt chuẩn (`<= 3` giây theo `NFR-005`).

### Quản lý trạng thái giao diện
- Trạng thái Trang chủ điều hành: kỳ thu đang chọn, dữ liệu `Dashboard` tải từ máy chủ, trạng thái tải biểu đồ và điều kiện ẩn khối cư trú khi vai trò hiện tại là `ACCOUNTANT`.
- Trạng thái Báo cáo: tab đang mở, tham số lọc (`from`, `to`, `billing_period_id`, `group_by`), dữ liệu báo cáo JSON tương ứng và trạng thái xuất tệp nhị phân Excel/PDF.

### Tích hợp API
- Trang chủ điều hành: `GET /api/v1/dashboard?billing_period_id=...` (`BQT`, `ACCOUNTANT`).
- Báo cáo thu phí & tiến độ kỳ: `GET /api/v1/reports/revenue?format=json|xlsx|pdf&from=...&to=...&group_by=...&billing_period_id=...` (`BQT`, `ACCOUNTANT`).
- Báo cáo công nợ: `GET /api/v1/reports/debt?format=json|xlsx|pdf...` (`BQT`, `ACCOUNTANT`).
- Thống kê cơ cấu nhân khẩu: `GET /api/v1/reports/demographics?format=json|xlsx|pdf` (`BQT` — không gọi API này khi phiên thuộc `ACCOUNTANT`).

## Truy vết Tiêu chí nghiệm thu (AC Traceability)

| US / AC | Thành phần thiết kế | Ghi chú |
| :--- | :--- | :--- |
| `US-24 / AC-24.1` | `ReportsPage` (Tab Báo cáo thu phí & Thống kê kỳ), `api/index.ts` (`getRevenueReport`), `types/index.ts` (`RevenueReport`, `RevenueRow`) | Lọc `from..to`, `group_by`; hiển thị 3 thẻ tổng thu tách biệt (`Phí quản lý dịch vụ`, `Thu hộ tiện ích`, `Quỹ tự nguyện`). |
| `US-25 / AC-25.1` | `ReportsPage` (Tab Báo cáo thu phí & Thống kê kỳ), `api/index.ts` (`getRevenueReport`) | Lọc `billing_period_id`; hiển thị số hộ nộp đủ, nộp một phần, chưa nộp và tỷ lệ hoàn thành %. |
| `US-26 / AC-26.1` | `ReportsPage` (3 tab báo cáo), `utils/format.ts` (`triggerBlobDownload`) | Tải tệp `.xlsx`/`.pdf` (`<= 3` giây theo `NFR-005`) cho báo cáo thu phí, công nợ và nhân khẩu. |
| `US-27 / AC-27.1` | `ReportsPage` (Tab Thống kê nhân khẩu), `Sidebar.tsx`, `api/index.ts` (`getDemographicsReport`), `types/index.ts` (`DemographicsReport`) | Chỉ hiển thị và gọi API khi vai trò là `BQT`; phân bổ giới tính và 4 nhóm tuổi (`0-5`, `6-17`, `18-59`, `60+`). |
| `US-43 / AC-43.1` | `DashboardPage` (`/dashboard`), `api/index.ts` (`getDashboard`), `types/index.ts` (`Dashboard`) | Bộ lọc `billing_period_id`, 4 thẻ KPI tài chính và biểu đồ `monthly_revenue` (`<= 2` giây). |
| `US-43 / AC-43.2` | `DashboardPage` (Khu vực Cư trú & Điều hành) | Chỉ hiển thị với `BQT`: `Tổng số hộ`, `Tổng nhân khẩu`, `Đề nghị chỉnh sửa chờ duyệt` và bảng cảnh báo cư trú. |
| `US-43 / AC-43.3` | `DashboardPage`, `App.tsx` (`RoleRoute(['BQT', 'ACCOUNTANT'])`) | Ẩn khối Cư trú & Điều hành khi phiên hiện tại thuộc `ACCOUNTANT`. |
| `US-17 / AC-17.1` (tham chiếu) | `ReportsPage` (Tab Báo cáo thu phí & Thống kê kỳ) | Hiển thị tỷ lệ hoàn thành thu % khớp quy ước `AC-17.1`. |
| `US-09 / AC-09.1` (tham chiếu) | `DashboardPage` (bảng cảnh báo tạm trú/tạm vắng) | Hiển thị tạm trú/tạm vắng sắp hết hạn `<= 15` ngày cho `BQT`. |
| `US-09 / AC-09.2` (tham chiếu) | `DashboardPage` (bảng cảnh báo tạm trú/tạm vắng) | Hiển thị nhãn đỏ `is_overdue = true` kèm số ngày quá hạn `days_overdue` cho `BQT`. |

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Kiến trúc thành phần FE | Chưa có | Phân rã `App.tsx`, `Sidebar.tsx`, `DashboardPage.tsx`, `ReportsPage.tsx`, `api/index.ts`, `types/index.ts`, `utils/format.ts`. | `US-24`, `US-25`, `US-26`, `US-27`, `US-43` |
| Phân quyền giao diện | Chưa có | Khóa `/dashboard`, `/reports` cho `BQT`/`ACCOUNTANT`; điều hướng `ADMIN` về quản trị; chỉ hiện tab nhân khẩu cho `BQT`. | `D-11`, `AC-27.1`, `AC-43.3` |
| `DashboardPage` (`/dashboard`) | Chưa có | Thiết kế chọn `billing_period_id`, 4 thẻ KPI, biểu đồ `monthly_revenue` và khối cư trú/cảnh báo riêng `BQT`. | `AC-43.1`, `AC-43.2`, `AC-43.3`, `AC-09.1`, `AC-09.2` |
| `ReportsPage` (`/reports`) | Chưa có | Thiết kế 3 tab Tổng thu (3 luồng) & tiến độ kỳ, Công nợ và Thống kê nhân khẩu kèm Xuất Excel/PDF. | `AC-24.1`, `AC-25.1`, `AC-26.1`, `AC-27.1` |
| Tích hợp API & trạng thái | Chưa có | Thiết kế state lọc/xuất tệp và gọi `getDashboard`, `getRevenueReport`, `getDebtReport`, `getDemographicsReport`. | [openapi.yaml](../../../openapi.yaml), `NFR-005` |
