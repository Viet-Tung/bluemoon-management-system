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

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Sơ đồ / Kiến trúc | Tài liệu Thiết kế Frontend cụm Báo cáo Điều hành ở dạng khung trống chưa điền nội dung cho Sprint 4. | Thiết lập kiến trúc thành phần, sơ đồ chuyển màn hình, bố cục tách quyền `BQT` vs `ACCOUNTANT` và tích hợp API cho `US-24`, `US-25`, `US-26`, `US-27` và `US-43` đồng bộ với [REPORTS_DASHBOARD.md](../../../specs/sprint_4/REPORTS_DASHBOARD.md) và [openapi.yaml](../../../openapi.yaml). | `US-24`, `US-25`, `US-26`, `US-27`, `US-43` |
