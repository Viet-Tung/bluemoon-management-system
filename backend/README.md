# Backend API Server — Chung cư BlueMoon (FastAPI)

> **Vai trò:** Xử lý nghiệp vụ, kiểm soát phân quyền 5 vai trò RBAC, toàn vẹn giao dịch ACID và cung cấp RESTful API chuẩn [OpenAPI 3.0.3](../docs/openapi.yaml).  
> **Đặc tả, Thiết kế & Tài liệu điều hướng:** [Đặc tả tính năng](../docs/specs/) · [Thiết kế Backend](../docs/designs/) · [Bản đồ tri thức Backend](../docs/backend_spec/README.md) · [Nhật ký ADR](../docs/backend_spec/DECISIONS.md) · [Yêu cầu thay đổi BE](../docs/changes/CHANGE_REQUEST_BACKEND.md)

---

## 1. Ngăn xếp công nghệ cốt lõi

- **Ngôn ngữ & Framework:** Python (`>= 3.10`), FastAPI, Pydantic v2.
- **CSDL & ORM:** PostgreSQL (`15+`), SQLAlchemy 2.x, Alembic.
- **Bảo mật & Tài chính:** `bcrypt` (`rounds >= 12`), JWT (`HS256`), `Idempotency-Key`, Nhật ký thao tác bất biến (`audit_logs`).
- **Tệp & Kiểm thử:** `openpyxl` / `pandas` (Excel), `reportlab` (PDF tiếng Việt có dấu), `pytest` / `httpx`.

---

## 2. Cấu trúc thư mục `backend/`

> Chỉ mô tả phân cấp thư mục và mục đích; danh sách chi tiết mô-đun và endpoint tra cứu tại [docs/backend_spec/README.md](../docs/backend_spec/README.md) và [docs/openapi.yaml](../docs/openapi.yaml).

```text
backend/
├── app/                # Mã nguồn ứng dụng FastAPI chính
│   ├── core/           # Cấu hình môi trường, kết nối CSDL ACID, bảo mật JWT/bcrypt và RBAC 5 vai trò
│   ├── models/         # Định nghĩa ORM khớp lược đồ PostgreSQL (database/01_schema.sql)
│   ├── schemas/        # Kiểm chuẩn dữ liệu vào/ra (Pydantic) khớp OpenAPI
│   ├── services/       # Xử lý nghiệp vụ dùng chung, tính toán tài chính, xuất PDF/Excel và sao lưu
│   └── routers/        # Các nhóm REST API endpoints gắn dưới tiền tố /api/v1
├── sql/                # Dữ liệu mẫu và kịch bản SQL khởi tạo/nạp thử nghiệm
├── tests/              # Bộ kiểm thử tự động pytest (Unit, Integration & đối khớp OpenAPI)
├── backups/            # Lưu trữ cục bộ khi chạy sao lưu (không theo dõi trên Git)
└── scripts/            # Kịch bản tiện ích nội bộ cho môi trường dev (không theo dõi trên Git)
```

---

## 3. Khởi chạy nhanh (Development & Testing)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env

# Chạy kiểm thử tự động & đối chiếu OpenAPI
.\venv\Scripts\pytest.exe -c pytest.ini tests -q --tb=short

# Khởi động API server dev (Swagger UI: http://localhost:8000/docs)
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
