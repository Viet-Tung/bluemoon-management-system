# Thiết kế Frontend cụm Nhà cung cấp Thu hộ

## Phiên bản hiện tại
`v2.0`

## Nội dung

### Đặc tả nguồn
- Đặc tả tính năng: [SERVICE_PROVIDERS.md](../../../specs/sprint_3/SERVICE_PROVIDERS.md) (`v2.0`)
- Thiết kế Backend tương ứng: [SERVICE_PROVIDERS.md](../backend/SERVICE_PROVIDERS.md) (`v2.0`)
- Hợp đồng API chuẩn: [openapi.yaml](../../../openapi.yaml)

### Kiến trúc thành phần
Cụm Nhà cung cấp Thu hộ ở tầng Frontend gồm màn hình quản lý danh mục, lịch sử thu hộ & đối soát theo tháng (`/service-providers` trong `ServiceProvidersPage.tsx`), phân hệ thu tiền tiện ích tách biệt tại quầy (`UtilityPayment` trên `/cashier` hoặc `/utilities`), và tích hợp chọn nhà cung cấp trong danh mục tiện ích:

```text
frontend/src/
├── App.tsx                                        # /service-providers (RoleRoute(['BQT', 'ACCOUNTANT', 'TREASURER']))
├── components/layout/Sidebar.tsx                  # Mục "Nhà cung cấp & Đối soát thu hộ" (ẩn với ADMIN)
├── types/index.ts                                 # ServiceType, ServiceProvider, UtilityPayment*, ProviderSettlement*
├── api/index.ts                                   # getServiceProviders/create, getUtilityPayments/create/cancel/receiptPdf, getProviderSettlements/create/reconcile
└── pages/
    ├── billing/ServiceProvidersPage.tsx           # Quản lý nhà cung cấp, lịch sử thu hộ TH..., đối soát theo billing_month & xuất XLSX/PDF
    └── cashier/CashierPage.tsx                    # Thao tác thu hộ tách biệt gọi POST /utility-payments & tải PDF TH...
```

### Sơ đồ chuyển màn hình

```mermaid
flowchart LR
    A[Menu Nha cung cap & Thu ho] --> B[RoleRoute BQT ACCOUNTANT TREASURER]
    B --> C[ServiceProvidersPage]
    C --> D[Tab Danh sach NCC - Tao chi cho ACCOUNTANT]
    C --> E[Tab Giao dich Thu ho - TREASURER & ACCOUNTANT]
    E --> E1[Tai PDF bien lai TH / Huy chi cho ACCOUNTANT]
    C --> F[Tab Doi soat theo thang billing_month - BQT xem / ACCOUNTANT tao & chot]
    F --> F1[Xuat bao cao doi soat Excel / PDF]
```

### Bố cục màn hình
- **Phân quyền giao diện**: Tuyến `/service-providers` mở cho `BQT` (chỉ xem & xuất báo cáo đối soát), `ACCOUNTANT` (toàn quyền tạo NCC, tạo & chốt đối soát, hủy giao dịch thu hộ, chỉ thu `BANK_TRANSFER`) và `TREASURER` (xem giao dịch thu hộ, thu tại quầy `CASH`/`BANK_TRANSFER` và tải PDF biên lai `TH...`). Tài khoản `ADMIN` bị chặn khỏi phân hệ này.
- **Màn hình Nhà cung cấp & Đối soát Thu hộ (`ServiceProvidersPage.tsx`)**:
  - Tab Danh sách Nhà cung cấp (`BQT`, `ACCOUNTANT`): Bảng `page_size = 20` hiển thị `ID`, tên nhà cung cấp, loại dịch vụ (`ELECTRIC`, `WATER`, `INTERNET`, `OTHER`), thông tin liên hệ và trạng thái; nút `Thêm nhà cung cấp dịch vụ` chỉ hiển thị với `ACCOUNTANT`.
  - Tab Giao dịch Thu hộ (`TREASURER`, `ACCOUNTANT`): Bộ lọc theo hộ, nhà cung cấp, `billing_month`, trạng thái (`VALID`, `CANCELLED`); bảng `page_size = 20` hiển thị số biên lai `TH...`, nhà cung cấp, tháng, số tiền, hình thức, trạng thái; nút `Tải PDF biên lai` (`BẢN SAO` từ lần 2, vô hiệu nếu đã hủy) và nút `Hủy thu hộ` chỉ hiển thị với `ACCOUNTANT` (hiển thị cảnh báo nếu tháng đã chốt `RECONCILED`).
  - Tab Đối soát theo tháng (`BQT`, `ACCOUNTANT`): Bộ lọc `provider_id`, `billing_month`, `status` (`PENDING`, `RECONCILED`), nút `Tạo bảng đối soát tháng` (`ACCOUNTANT`), hai nút `Xuất Excel` và `Xuất PDF` (`GET /provider-settlements?format=xlsx|pdf`), bảng hiển thị `total_collected`, `amount_remitted`, `amount_to_remit`, `remitted_date`, trạng thái và nút `Ghi nhận nộp lại nhà cung cấp` (`ACCOUNTANT`).
- **Tích hợp thu hộ tại Quầy thu ngân (`CashierPage.tsx`)**: Hiển thị riêng thẻ `Khoản thu hộ tiện ích` theo từng nhà cung cấp (`unpaid_utility_bills`) để Thủ quỹ/Kế toán ghi nhận qua `POST /utility-payments` tách biệt với hóa đơn phí quản lý (`SUM(allocations) == amount`, khóa `CASH` với `ACCOUNTANT`).

### Thành phần giao diện
- `ServiceProvidersPage`: Modal tạo nhà cung cấp (`ACCOUNTANT`), modal thu tiền thu hộ / hủy thu hộ kèm lý do (`ACCOUNTANT`), modal tạo bảng đối soát tháng và modal chốt đối soát chuyển trả nhà cung cấp (`ACCOUNTANT`).

### Quản lý trạng thái giao diện
- Trạng thái quản lý nhà cung cấp: danh sách nhà cung cấp phân trang, biểu mẫu tạo mới và thông báo lỗi trùng tên/dịch vụ.
- Trạng thái giao dịch thu hộ: danh sách `UtilityPayment` phân trang theo bộ lọc tháng/nhà cung cấp/hộ/trạng thái, `Idempotency-Key` chống gửi trùng, lý do hủy bắt buộc và trạng thái tải tệp PDF.
- Trạng thái đối soát theo tháng: bộ lọc theo nhà cung cấp/`billing_month`/trạng thái, dữ liệu đối soát (`total_collected`, `amount_remitted`, `amount_to_remit`), trạng thái xuất tệp Excel/PDF và biểu mẫu chốt chuyển trả.

### Tích hợp API
- Nhà cung cấp: `GET /api/v1/service-providers` (`BQT`, `ACCOUNTANT`), `POST /api/v1/service-providers` (`ACCOUNTANT`).
- Giao dịch thu hộ: `GET /api/v1/utility-payments`, `POST /api/v1/utility-payments` (`Idempotency-Key`), `GET /api/v1/utility-payments/{id}/receipt`, `POST /api/v1/utility-payments/{id}/cancel` (`ACCOUNTANT`).
- Đối soát nhà cung cấp: `GET /api/v1/provider-settlements?format=json|xlsx|pdf` (`BQT`, `ACCOUNTANT`), `POST /api/v1/provider-settlements` (`ACCOUNTANT`), `POST /api/v1/provider-settlements/{id}/reconcile` (`ACCOUNTANT`).

## Danh sách chỉnh sửa

> Ghi chú quy chuẩn: trình bày đối xứng theo từng hạng mục thay đổi (`Trước` → `Sau` → `Lý do / Căn cứ`), dùng văn phong mô tả trung tính.

### v1.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Đối soát thu hộ | Chưa có thiết kế giao diện Frontend quản lý nhà cung cấp thu hộ và đối soát theo kỳ. | Thiết lập thiết kế Frontend ban đầu cho cụm Nhà cung cấp Thu hộ gồm màn hình `ServiceProvidersPage.tsx` (2 tab `providers` và `settlements`), tích hợp chọn/gỡ nhà cung cấp trên `FeeCatalogPage.tsx` và cấu hình tuyến `/service-providers` (`ADMIN`, `ACCOUNTANT`) tại `App.tsx` và `Sidebar.tsx`. | Khởi tạo phiên bản |

### v1.1

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Phạm vi kiểm thử | Qua kiểm thử tích hợp trên `FeeCatalogPage.tsx`, phát hiện danh sách chọn hiển thị cả nhà cung cấp ngừng hoạt động, thiếu đặt lại đầy đủ trạng thái biểu mẫu tạo mới và chưa gửi `provider_id: null` khi bỏ chọn nhà cung cấp thu hộ (`BUG_FE_US_39_PROVIDER_RESET_05`). | Lọc chỉ hiển thị `activeProviders` (`is_active = true`) trong danh sách chọn của biểu mẫu khoản thu, đặt lại toàn bộ các trường tạo mới để tránh sót dữ liệu cũ và gửi tường minh `provider_id: null` khi gỡ liên kết. | `BUG_FE_US_39_PROVIDER_RESET_05` |

### v1.2

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Nghiệp vụ hộ / cư dân | Thiết kế Frontend cần được rà soát đối chiếu đầy đủ trạng thái màn hình, kiểm tra nhà cung cấp ngừng hoạt động và tích hợp API trước khi nghiệm thu cuối Sprint 3. | chốt phiên bản tài liệu Thiết kế Frontend cụm Nhà cung cấp Thu hộ cho giai đoạn nghiệm thu cuối Sprint 3. | Đồng bộ theo phiên bản |
| Hợp đồng OpenAPI | — | Xác nhận đồng bộ nhất quán giữa `ServiceProvidersPage.tsx` và `FeeCatalogPage.tsx` với đặc tả `SERVICE_PROVIDERS.md`, thiết kế Backend tương ứng và hợp đồng API `docs/openapi.yaml`. | Đồng bộ theo phiên bản |

### v2.0

| Hạng mục | Trước | Sau | Lý do / Căn cứ |
| :--- | :--- | :--- | :--- |
| Xuất báo cáo | Tuyến `/service-providers` cấp quyền `ADMIN`, bộ lọc đối soát gắn với `billing_period_id`, thiếu giao diện quản lý `utility-payments` (thu hộ, in biên lai PDF `TH...`, hủy), tạo bảng đối soát và xuất Excel/PDF theo `billing_month`, liệt kê tên biến state React cùng số dòng code-first. | chuyển theo *Phương án A* (tách khỏi `billing_periods` sang `billing_month`), bổ sung giao diện giao dịch thu hộ `UtilityPayment`, tải PDF `TH...`, nút hủy chỉ cho `ACCOUNTANT`, tạo & xuất báo cáo đối soát Excel/PDF (`AC-39.2`). | `AC-39.2` |
| Phân quyền (RBAC) | — | Áp dụng RBAC `BQT`/`ACCOUNTANT`/`TREASURER` (chặn `ADMIN`) và gỡ tên biến state/số dòng code-first. | Đồng bộ theo phiên bản |
