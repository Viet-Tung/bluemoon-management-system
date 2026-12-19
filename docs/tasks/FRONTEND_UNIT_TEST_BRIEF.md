# Yêu cầu triển khai Unit & Component Test cho Frontend (`frontend/`)

> **Lưu tạm thời (giao việc FE):** tài liệu trung chuyển gửi thành viên Frontend triển khai; có thể gỡ bỏ sau khi PR `feat/frontend-unit-tests` hoàn tất.

- **Phạm vi:** `frontend/**` (người thực hiện: Frontend Developers).
- **Mục tiêu:** Bổ sung tầng unit & component test cho Frontend (hiện tại `0` file `*.test.*` / `*.spec.*`, chỉ mới có `5` bài Playwright E2E smoke).
- **Liên kết lỗi liên quan:** [BUG_SPRINT_4_ROUND_3.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_3.md) (`BUG_FE_ALL_MISSING_UNIT_COMPONENT_TESTS_01`).

---

## 1. Công cụ & Cấu hình tối thiểu
- Cài `devDependencies` trong `frontend/`:
  - `vitest`
  - `jsdom`
  - `@testing-library/react`
  - `@testing-library/jest-dom`
  - `@testing-library/user-event`
  - `@vitest/coverage-v8` (đo coverage `C0/C1` cho `src/`)
- Thêm vào `frontend/package.json`:
  ```json
  "scripts": {
    "test": "vitest run",
    "test:watch": "vitest",
    "test:coverage": "vitest run --coverage"
  }
  ```
- Cấu hình `vitest.config.ts` (hoặc khối `test` trong `vite.config.ts`): `environment: 'jsdom'`, `globals: false` (import tường minh `describe/it/expect/vi`), `setupFiles: './src/test/setup.ts'`.
- Quy ước đặt file: `*.test.ts` / `*.test.tsx` cạnh module nguồn hoặc trong `src/__tests__/`.

---

## 2. Danh sách hạng mục test bắt buộc (ưu tiên từ cao xuống thấp)

| Ưu tiên | Module / Component | Ca kiểm thử cần phủ | Tham chiếu AC / BUG |
| :-: | :--- | :--- | :--- |
| **P0** | `src/utils/format.ts` (và các helper chuẩn hóa) | Format tiền VNĐ (`0`, số dương, số âm, làm tròn), format ngày `YYYY-MM-DD`/`DD/MM/YYYY`, escape/xử lý giá trị `null/undefined`, `triggerBlobDownload` (mock URL/anchor). | `US-17`, `US-26`, `US-42` |
| **P0** | `src/api/index.ts` (`ApiClient`) | Đính header `Authorization: Bearer <token>`; đính `Idempotency-Key` trên `POST /payments`, `POST /utility-payments`, `POST /donations`; parse lỗi chuẩn `{code, message, details}`; gọi callback `onUnauthorized` khi `401`; **không** xóa phiên khi `403`/`423`; xử lý tải blob + đọc header `X-Receipt-Print-Count`. | `AC-19.7`, `AC-44.2`, `NFR-006` |
| **P0** | `src/App.tsx` (`RoleRoute`, `RoleHomeRedirect`) & `src/context/AuthContext.tsx` | Ma trận `5` vai trò (`ADMIN`, `BQT`, `ACCOUNTANT`, `TREASURER`, `RESIDENT`): redirect đúng trang mặc định; chặn truy cập chéo vai trò (vd `ACCOUNTANT` vào `/residents`, `/temporary-stays`, `/police-report`; `RESIDENT` vào `/cashier`; non-`ADMIN` vào `/admin/*`); `must_change_password = true` chặn gọi API nền. | `AC-28.1`, `AC-29.1`, `AC-33.2`, `AC-44.2` |
| **P1** | `src/pages/auth/LoginPage.tsx` | Submit rỗng báo lỗi client; `401 INVALID_CREDENTIALS`; `423 ACCOUNT_LOCKED` bật trạng thái `locked`; `403 ADMIN_LOCKED` bật trạng thái `disabled` (sau khi bỏ dead branch `ACCOUNT_DISABLED`); đăng nhập thành công điều hướng đúng theo role. | `AC-28.1..28.5`, `BUG_FE_US_28_STALE_ACCOUNT_DISABLED_02` |
| **P1** | `src/pages/auth/ChangePasswordModal.tsx` | Kiểm tra client: thiếu `old_password`, `< 8` ký tự, thiếu hoa/thường/số, `newPassword === oldPassword`, `confirmPassword` lệch; khi `isFirstLogin = true` không cho đóng modal (`preventClose`) và gọi `refreshUser()` sau khi đổi thành công; xử lý lỗi BE (`400 WRONG_OLD_PASSWORD`, `400 SAME_AS_OLD_PASSWORD`). | `AC-29.1..29.3`, `BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05` |
| **P1** | Validation biểu mẫu trọng điểm (`ApartmentsPage`, `FeeExemptionsPage`, `CashierPage`, `DonationsPage`) | Biên `floor ∈ [0, 32767]`, `area_m2 ∈ [0.01, 999999.99]`, `discount_value >= 0.01` (`PERCENT <= 100`), `from <= to` trên bộ lọc ngày; hiển thị xác nhận `DEBT_CONFIRMATION_REQUIRED` (`ApartmentsPage`) và `OVERPAYMENT_CONFIRMATION_REQUIRED` (`CashierPage`). | `AC-01.1`, `AC-03.1`, `AC-16.1`, `AC-19.5`, `BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03` |
| **P2** | `ServiceProvidersPage.tsx`, `DonationsPage.tsx`, `ResidentsPage.tsx`, `ReportsPage.tsx` | Ẩn/hiện tab & nút theo vai trò (`BQT` read-only vs `ACCOUNTANT` ghi vs `TREASURER` chỉ thu hộ/đợt `ACTIVE`); hiển thị đúng nhãn `DA_QUA_DOI` và trạng thái xóa mềm `is_deleted`. | `AC-05.1`, `AC-39.1`, `AC-40.2`, `AC-42.1` |

---

## 3. Ràng buộc chất lượng (Definition of Done)
- Không gọi mạng thật — mock `fetch` hoặc dùng MSW.
- Không sửa logic Backend hoặc `docs/openapi.yaml`; mọi test bám đúng `docs/openapi.yaml` và `docs/specs/**`.
- Mỗi file test gắn tham chiếu `AC-xx.y` trong mô tả `describe` / `it`.
- Ngưỡng tối thiểu đề xuất cho các module P0 (`utils/format.ts`, `api/index.ts`, `AuthContext.tsx`, `LoginPage.tsx`, `ChangePasswordModal.tsx`): **`>= 80%` statement coverage** và **`>= 75%` branch coverage**.
- Đạt xanh đồng thời cả 4 lệnh trong `frontend/`:
  ```powershell
  npx tsc --noEmit
  npm run lint
  npm test
  npm run test:coverage
  ```
- Xử lý đồng thời các mục `P2` trong [BUG_SPRINT_4_ROUND_3.md](../bugs/sprint_4/BUG_SPRINT_4_ROUND_3.md) (bỏ dead branch `ACCOUNT_DISABLED`, siết `Page<T>.total_pages: number`, bổ sung kiểm tra biên form, dọn dần `61` cảnh báo `oxlint`).
- Mở PR riêng trên nhánh `feat/frontend-unit-tests` (base `develop`, không dùng chung nhánh với Backend).
