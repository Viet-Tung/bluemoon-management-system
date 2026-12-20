# Bản đồ Tri thức Backend (`docs/backend_spec/`)

## 1. Kiến trúc tri thức & Tài liệu Tham chiếu
- **SSOT Tối thượng (Read-Only):** [Nhóm_18_Epic_User_story.md](../Nh%C3%B3m_18_Epic_User_story.md) | [Plan.pdf](../Plan.pdf) | [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md) (`v3.1`) | [openapi.yaml](../openapi.yaml) (`103` paths / `132` operations) | [01_schema.sql](../../database/01_schema.sql) | [DATABASE_DESIGN.md](../DATABASE_DESIGN.md) | [ARCHITECTURE.md](../ARCHITECTURE.md).
- **Đặc tả & Thiết kế chuẩn (`v2.0` — Spec-First):** [docs/specs/](../specs/) và [docs/designs/](../designs/) (đồng bộ 100% với 4 SSOT cho toàn bộ Sprint 1–4).
- **Yêu cầu Thay đổi & Nợ Kỹ thuật:** [CR-DB-01](../changes/CHANGE_REQUEST_DATABASE.md) | [CR-BE-01](../changes/CHANGE_REQUEST_BACKEND.md) | [CR-FE-01](../changes/CHANGE_REQUEST_FRONTEND.md) | [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md) (`TD-01..TD-07`).
- **Quyết định Kiến trúc (Append-only ADR):** [DECISIONS.md](./DECISIONS.md) (`ADR-001`..`ADR-015`).
- **Kiểm chứng Hợp đồng:** [test_contract_drift.py](../../backend/tests/test_contract_drift.py) đối chiếu FastAPI với [openapi.yaml](../openapi.yaml) và kiểm tra tham chiếu module trong [docs/designs/](../designs/).

## 2. Trạng thái User Stories Backend (Sprint 1–4)

| Sprint & Cụm | User Stories | Router Chính (`backend/app/routers/`) | Trạng thái Đồng bộ Code |
|---|---|---|---|
| Sprint 1 | `US-28`, `US-29`, `US-44`, `US-45`, `US-46`, `US-30`, `US-31` | `auth.py`, `users.py`, `roles.py`, `system.py` | Synced (`CR-BE-02/03`: `PA B`, cron `02:00`, 5 roles) |
| Sprint 1 | `US-01`, `US-02`, `US-03`, `US-12`, `US-13` | `apartments.py`, `households.py`, `fee_types.py` | Synced (`CR-BE-04/05`: `BQT`, 1-step transfer, `is_mandatory`) |
| Sprint 2 | `US-32`, `US-04`, `US-05`, `US-06`, `US-23` | `audit_logs.py`, `import_data.py`, `residents.py`, `search.py` | Synced (`CR-BE-02/04`: `Preview`, `NFR-011`, `FEE_TYPE`) |
| Sprint 2 | `US-14`, `US-15`, `US-16`, `US-36`, `US-37`, `US-38`, `US-17`, `US-47` | `fee_types.py`, `fee_exemptions.py`, `vehicles.py`, `utilities.py`, `billing.py` | Synced (`CR-BE-05/06`: `tier_rates`, 2-step `BQT`, *Phương án A*, `notices`) |
| Sprint 3 | `US-07..11`, `US-33`, `US-34` | `residents.py`, `temporary_stays.py`, `reports.py`, `portal.py` | Synced (`CR-BE-04/07`: `BQT`, `DOC-03`, `evidence`, `403` IDOR) |
| Sprint 3 | `US-18..22`, `US-39`, `US-40`, `US-41` | `cashier.py`, `service_providers.py`, `utilities.py`, `donations.py`, `reports.py` | Synced (`CR-BE-05/06`: SoD kênh/hủy, thu hộ `TH...`, PDF phiếu) |
| Sprint 4 | `US-24..27`, `US-35`, `US-42`, `US-43` | `reports.py`, `portal.py` | Synced (`CR-BE-07`: `132/132` OpenAPI ops) |

## 3. Lệnh vận hành nhanh
- **Test toàn bộ (`pytest`):** `cd backend; .\venv\Scripts\pytest.exe -c pytest.ini tests -q --tb=short`
- **Kiểm tra lệch OpenAPI:** `cd backend; .\venv\Scripts\pytest.exe -c pytest.ini tests/test_contract_drift.py -v`
- **Chạy server dev:** `cd backend; .\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`
- **Demo PostgreSQL:** dùng [01_schema.sql](../../database/01_schema.sql) kèm [backup_restore.sh](../../database/scripts/backup_restore.sh) (`PA B`) và dữ liệu seed chuẩn 5 vai trò.

## 4. Quy ước cốt lõi
- **5 Vai trò RBAC Độc lập (`D-11`):** `ADMIN` (Quản trị kỹ thuật & Audit), `BQT` (Nghiệp vụ dân cư/căn hộ/xe/duyệt), `ACCOUNTANT` (Kế toán/Biểu phí/Tính phí/Hủy/Quyết toán), `TREASURER` (Quầy thu tiền mặt & CK), `RESIDENT` (Cổng cư dân tự phục vụ).
- **Bất biến nghiệp vụ:** Không xóa vật lý (`DELETE FROM` bị cấm; giữ `fee_name` live-join theo `PA 3`/`TD-06`), mọi mutation nhạy cảm ghi `audit_logs`, endpoint giao dịch tài chính bắt buộc `Idempotency-Key`, các edge case `v1.1` quản lý tại [TECHNICAL_DEBT.md](../TECHNICAL_DEBT.md).
