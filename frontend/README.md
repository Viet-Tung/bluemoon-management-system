# BlueMoon Management System — Frontend

Ứng dụng Web Frontend cho hệ thống quản lý cư dân và thu phí chung cư BlueMoon.

## Tech Stack

- **UI & Ngôn ngữ:** React 19 + TypeScript
- **Build tool & Dev server:** Vite 8 (port `3000`, proxy `/api` → Backend port `8000`)
- **Styling & Icons:** Tailwind CSS v4, Lucide React
- **Routing & State:** React Router v7, React Context (`AuthContext`, `ToastContext`)
- **Linting:** `oxlint`

## Cấu trúc thư mục (`frontend/src/`)

```text
src/
├── api/                 # ApiClient (HTTP/Blob/Idempotency-Key khớp docs/openapi.yaml)
├── components/
│   ├── charts/          # MonthlyRevenueChart (biểu đồ doanh thu 3 luồng SVG)
│   ├── common/          # Button, Input, Badge, Modal, EmptyState, ExcelImportModal
│   └── layout/          # AppShell, Sidebar (RBAC 5 vai trò), Header (Omnibox)
├── context/             # AuthContext, ToastContext
├── pages/
│   ├── admin/           # Users, Audit Logs, Backups (PA B), Change Requests Review
│   ├── apartments/      # Căn hộ & Hộ gia đình
│   ├── auth/            # LoginPage, ChangePasswordModal
│   ├── billing/         # FeeCatalog, FeeExemptions (SoD), Billing, ServiceProviders
│   ├── cashier/         # Quầy thu ngân (BL/TH), Công nợ & UtilityPaymentPanel
│   ├── dashboard/       # Dashboard điều hành
│   ├── donations/       # Quỹ đóng góp tự nguyện (QT)
│   ├── portal/          # Cổng thông tin cư dân (Hồ sơ, Giấy báo, Biên lai, Tiện ích, Quỹ)
│   ├── reports/         # Báo cáo điều hành (Tổng thu 3 luồng, Công nợ, Quyết toán quỹ, Nhân khẩu)
│   ├── residents/       # Nhân khẩu, Tạm trú/Tạm vắng, Báo cáo Công an (DOC-03)
│   ├── utilities/       # Thu hộ tiện ích (chỉ số, gói cước, hóa đơn)
│   └── vehicles/        # Phương tiện gửi xe
├── types/               # TypeScript interfaces khớp schema Backend & OpenAPI
└── utils/               # Formatters, RBAC helpers, household lookup
```

## Lệnh chạy cục bộ

```bash
cd frontend
npm install          # Cài đặt thư viện
npm run dev          # Chạy dev server tại http://localhost:3000
npm run build        # Kiểm tra TypeScript (tsc -b) và build production
npm run lint         # Chạy oxlint
```

## Tài liệu tham chiếu

- **Hợp đồng API (SSOT):** [`docs/openapi.yaml`](../docs/openapi.yaml)
- **Tài liệu thiết kế Frontend (Sprint 1–4):** [`docs/designs/`](../docs/designs/)
- **Yêu cầu nâng cấp & đồng bộ Frontend:** [`docs/changes/CHANGE_REQUEST_FRONTEND.md`](../docs/changes/CHANGE_REQUEST_FRONTEND.md)
