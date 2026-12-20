# Hệ thống Quản lý Cư dân & Thu phí Chung cư BlueMoon

> **Dự án môn học:** Nhập môn Công nghệ Phần mềm — Trường CNTT&TT, Đại học Bách Khoa Hà Nội (Nhóm 18, mô hình Peer-to-Peer).  
> **Phạm vi v1.0:** Quy mô ~1.000 căn hộ, ~5.000 nhân khẩu (`10` Epics, `31` Features, `47` User Stories — `150` SP, `5` vai trò RBAC độc lập).

---

## 1. Thành viên phát triển (Peer-to-Peer)

| Mã TV | Họ và tên | Vai trò |
| :---: | :--- | :--- |
| **TV1** | Lê Trường Giang | Backend Developer |
| **TV2** | Nguyễn Việt Tùng | Backend Developer |
| **TV3** | Nguyễn Thanh Hải | Frontend Developer |
| **TV4** | Lê Nguyễn Nhật Huy | Frontend Developer |
| **TV5** | Vũ Trung Kiên | Database & API Contract Specialist |

---

## 2. Cấu trúc thư mục kho mã nguồn

> Cây thư mục chỉ liệt kê phân cấp thư mục và mục đích sử dụng để tránh lỗi thời; chi tiết từng mô-đun và danh sách endpoint tra cứu tại tài liệu chuyên trách bên dưới.

```text
bluemoon-management-system/
├── backend/              # API Server Python FastAPI (nghiệp vụ, RBAC, PDF/Excel, pytest)
├── frontend/             # Web UI React + TypeScript + Vite
├── database/             # Lược đồ PostgreSQL, script migration, sao lưu/phục hồi & kiểm thử DB
├── docs/                 # Bộ SSOT, Đặc tả (specs/), Thiết kế (designs/), Yêu cầu thay đổi (changes/) & kiểm thử
├── .github/              # Biểu mẫu Issue và Pull Request chuẩn nhóm
├── compose.yaml          # Khởi tạo PostgreSQL container phục vụ phát triển & kiểm thử
├── .env.example          # Mẫu biến môi trường cục bộ
├── CONTRIBUTING.md       # Quy trình Git Flow, quy ước commit và Peer Review
└── README.md             # Tài liệu tổng quan dự án này
```

---

## 3. Tài liệu chuẩn (Single Source of Truth)

- **Kế hoạch & Backlog:** [Plan.pdf](docs/Plan.pdf) · [PRODUCT_BACKLOG.md](docs/PRODUCT_BACKLOG.md) (`v3.1`) · [Nhóm_18_Epic_User_story.md](docs/Nh%C3%B3m_18_Epic_User_story.md)
- **Hợp đồng API & Thiết kế CSDL:** [openapi.yaml](docs/openapi.yaml) · [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) · [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Đặc tả, Thiết kế & Nợ kỹ thuật:** [docs/specs/](docs/specs/) · [docs/designs/](docs/designs/) · [TECHNICAL_DEBT.md](docs/TECHNICAL_DEBT.md)
- **Hồ sơ thay đổi & Quy trình:** [CHANGE_REQUEST_DATABASE.md](docs/changes/CHANGE_REQUEST_DATABASE.md) · [CHANGE_REQUEST_BACKEND.md](docs/changes/CHANGE_REQUEST_BACKEND.md) · [CHANGE_REQUEST_FRONTEND.md](docs/changes/CHANGE_REQUEST_FRONTEND.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

---

## 4. Khởi chạy nhanh (Quick Start)

- **Yêu cầu môi trường:** Python `>= 3.10`, Node.js `>= 18`, PostgreSQL `>= 15+` (hoặc Docker Compose).
- **Khởi động PostgreSQL & Xem chi tiết từng phân hệ:**

```bash
cp .env.example .env          # Cập nhật thông tin PostgreSQL local (không commit .env)
docker compose up -d postgres # Khởi tạo PostgreSQL từ database/01_schema.sql
```

  - Hướng dẫn chi tiết Backend (`venv`, `pytest`, `uvicorn`): xem [backend/README.md](backend/README.md).
  - Hướng dẫn chi tiết CSDL (`seed`, `backup_restore`, `test_postgres`): xem [database/README.md](database/README.md).
  - Hướng dẫn chi tiết Frontend (`npm install`, `npm run dev`): xem [frontend/README.md](frontend/README.md).

### Tài khoản thử nghiệm mặc định (Theo Seed 5 vai trò RBAC)

| Vai trò | Tên đăng nhập | Mật khẩu mặc định | Thẩm quyền chính |
| :--- | :--- | :--- | :--- |
| **Quản trị kỹ thuật (`ADMIN`)** | `admin_bqt` | `BlueMoon@2026` | Tài khoản nhân sự, phân quyền, nhật ký, sao lưu & phục hồi |
| **Ban Quản Trị (`BQT`)** | `bqt_01` | `BlueMoon@2026` | Căn hộ, hộ, nhân khẩu, cư trú, xe, duyệt đề nghị/miễn giảm, báo cáo |
| **Kế toán (`ACCOUNTANT`)** | `ketoan_01` | `BlueMoon@2026` | Khoản thu, đơn giá, kỳ thu, thu CK, hủy chứng từ, đối soát & báo cáo |
| **Thủ quỹ (`TREASURER`)** | `thuquy_01` | `BlueMoon@2026` | Thu tiền mặt/CK tại quầy, in biên lai, thu hộ tiện ích & quỹ tự nguyện |
| **Cư dân (`RESIDENT`)** | `cudan_B1204` | `BlueMoon@2026` | Cổng cư dân xem thông tin, công nợ, tải biên lai & gửi đề nghị của hộ |
