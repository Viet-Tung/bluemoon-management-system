# Báo cáo lỗi Sprint 4 Đợt 3

## Tester
QA Agent (Kiểm định đồng bộ SSOT phía Frontend — chỉ đọc trên `frontend/src/**`)

## Người nhận
Frontend Developer

## Danh sách lỗi

### BUG_FE_ALL_MISSING_UNIT_COMPONENT_TESTS_01

#### Khái quát lỗi
- **Phân loại:** Khoảng trống kiểm thử (`P1`).
- **Nguồn gốc:** Toàn bộ `frontend/` ([package.json](../../../frontend/package.json), `frontend/src/`).
- **Trạng thái:** **`Closed`** (PR #81, commit `27b4cbc` — đã tái xác minh cục bộ: `tsc -b --noEmit` `0` lỗi, `oxlint` `0` cảnh báo/`0` lỗi, `vitest` **`13/13` tệp / `66/66` ca PASS** không gọi mạng thật; coverage P0 vượt ngưỡng `>= 80%` Stmts / `>= 75%` Branch: `utils/format.ts` `100%/100%`, `utils/rbac.ts` `100%/100%`, `api/index.ts` `99.52%/93.39%`, `AuthContext.tsx` `98.00%/83.33%`, `LoginPage.tsx` `94.73%/89.28%`, `ChangePasswordModal.tsx` `98.64%/84.09%`).
- **Mô tả:** Frontend chưa có framework hoặc bài kiểm thử unit/component nào (`0` tệp `*.test.*` / `*.spec.*`, không có `vitest`/`jest`/`@testing-library/*`, không có script `"test"` trong `package.json`). Hiện tại chỉ có `5` kịch bản Playwright E2E smoke. *(Tài liệu giao việc tạm `FRONTEND_UNIT_TEST_BRIEF.md` đã được lưu trữ sau khi PR #81 nghiệm thu đạt).*

#### Cách tái hiện
1. Kiểm tra `scripts` và `devDependencies` trong `frontend/package.json`.
2. Quét `*.test.*`, `*.spec.*` trong `frontend/src/`.
3. **Kết quả thực tế:** Không có cấu hình test và `0` tệp test.

---

### BUG_FE_US_28_STALE_ACCOUNT_DISABLED_02

#### Khái quát lỗi
- **Phân loại:** Nhánh xử lý mã lỗi lỗi thời (`P2`).
- **Nguồn gốc:** `US-28` (`AC-28.4`, [LoginPage.tsx](../../../frontend/src/pages/auth/LoginPage.tsx#L49)).
- **Trạng thái:** **`Closed`** (PR #81, commit `b6767b0` — đã gỡ nhánh `ACCOUNT_DISABLED`, chỉ giữ `ADMIN_LOCKED` và bổ sung test tại `LoginPage.test.tsx`).
- **Mô tả:** `LoginPage.tsx:49` vẫn kiểm tra `err.code === 'ACCOUNT_DISABLED' || err.code === 'ADMIN_LOCKED'`. Backend và `docs/openapi.yaml` đã chuẩn hóa duy nhất mã `ADMIN_LOCKED` (commit `74b984a`), nên nhánh `ACCOUNT_DISABLED` là dead code gây nhầm lẫn khi bảo trì.

#### Cách tái hiện
1. Mở `frontend/src/pages/auth/LoginPage.tsx:49`.
2. **Mong đợi:** Chỉ kiểm tra `err.code === 'ADMIN_LOCKED'`.
3. **Thực tế:** Còn kiểm tra thêm `'ACCOUNT_DISABLED'`.

---

### BUG_FE_US_01_MISSING_CLIENT_VALIDATION_BOUNDS_03

#### Khái quát lỗi
- **Phân loại:** Lệch kiểm tra biên client so với OpenAPI (`P2`).
- **Nguồn gốc:** `US-01`, `US-16` và các form nhập liệu tại `frontend/src/pages/**`.
- **Trạng thái:** **`Closed`** (PR #81, commit `b6767b0` — đã bổ sung kiểm tra biên `floor ∈ [0, 32767]`, `area_m2 ∈ [0.01, 999999.99]`, `discount_value >= 0.01`, guard ngày `from <= to`, và `maxLength` trên các form chính kèm unit test tại `ApartmentsPage.test.tsx`, `FeeExemptionsPage.test.tsx`, `CashierPage.test.tsx`, `ReportsPage.test.tsx`).
- **Mô tả:** Các biên validation mới đồng bộ trong `docs/openapi.yaml` (commit `fb53200`) và Backend Pydantic chưa được phản ánh đầy đủ ở phía form FE (`0` hit `32767` cho `floor`, `0` hit `999999` cho `area_m2`, `0` hit `maxLength`). Người dùng nhập vượt biên phải chờ Backend trả `400 VALIDATION_ERROR` mới thấy thông báo. *(Lưu ý: `FeeExemptionsPage.tsx:650` đã có `0.01`, và `ChangePasswordModal.tsx:45-48` đã chặn `newPassword === oldPassword`.)*

#### Cách tái hiện
1. Tìm `32767`, `999999`, `maxLength` trong `frontend/src/`.
2. **Mong đợi:** Form căn hộ ràng buộc `floor ∈ [0, 32767]`, `area_m2 ∈ [0.01, 999999.99]`; các ô nhập `Idempotency-Key` / văn bản có giới hạn độ dài tương ứng contract.
3. **Thực tế:** Không có kiểm tra biên trên ở client.

---

### BUG_FE_ALL_OPTIONAL_TOTAL_PAGES_TYPE_04

#### Khái quát lỗi
- **Phân loại:** Lệch kiểu TypeScript so với schema OpenAPI (`P2`).
- **Nguồn gốc:** [types/index.ts](../../../frontend/src/types/index.ts#L193) (`interface Page<T>`).
- **Trạng thái:** **`Closed`** (PR #81, commit `b6767b0` — đã siết `Page<T>.total_pages: number` bắt buộc khớp OpenAPI `PageMeta`).
- **Mô tả:** `Page<T>` khai báo `total_pages?: number` (optional), trong khi `components/schemas/PageMeta` trong `docs/openapi.yaml` bắt buộc `total_pages` và Backend đã trả đủ trên cả `24/24` endpoint phân trang (`BUG-S4-02` đã đóng).

#### Cách tái hiện
1. Mở `frontend/src/types/index.ts:189-196`.
2. **Mong đợi:** `total_pages: number;` (required).
3. **Thực tế:** `total_pages?: number;`.

---

### BUG_FE_ALL_ERROR_CODE_HANDLING_UX_05

#### Khái quát lỗi
- **Phân loại:** Thiếu ánh xạ mã lỗi tường minh (`P2`).
- **Nguồn gốc:** `frontend/src/pages/auth/ChangePasswordModal.tsx`, `frontend/src/pages/**`.
- **Trạng thái:** **`Closed`** (PR #81, commit `b6767b0` — đã ánh xạ tường minh đủ `6/6` mã lỗi tại `ApiClient`, `AuthContext`, `ChangePasswordModal`, `ServiceProvidersPage`, `CashierPage`, `UtilityPaymentPanel`, `DonationsPage` kèm unit test kiểm chứng focus/regen `Idempotency-Key`).
- **Mô tả:** FE chưa có mapping/xử lý tường minh theo `err.code` cho `WRONG_OLD_PASSWORD`, `SAME_AS_OLD_PASSWORD`, `PASSWORD_CHANGE_REQUIRED`, `DUPLICATE_PROVIDER`, `CAMPAIGN_CLOSED`, `IDEMPOTENCY_KEY_REUSED` (đang phụ thuộc hoàn toàn vào `err.message` thô từ BE).

#### Cách tái hiện
1. Tìm các mã lỗi trên trong `frontend/src/`.
2. **Mong đợi:** Ánh xạ rõ các mã lỗi nghiệp vụ quan trọng (vd focus đúng trường `old_password`/`new_password`, hoặc thông báo khóa/tạo key mới cho `IDEMPOTENCY_KEY_REUSED`).
3. **Thực tế:** `0` hit cho cả `6` mã trên trong `frontend/src/`.

---

### BUG_FE_ALL_OXLINT_REACT_EFFECT_WARNINGS_06

#### Khái quát lỗi
- **Phân loại:** Chất lượng mã nguồn / hiệu năng render (`P2`).
- **Nguồn gốc:** `AuthContext.tsx`, `DashboardPage.tsx`, `VehiclesPage.tsx`, `TemporaryStaysPage.tsx`, `CashierPage.tsx` và các tệp khác.
- **Trạng thái:** **`Closed`** (PR #81, commit `b6767b0` — đã tách `useAuth.ts`/`useToast.ts` và xử lý toàn bộ `react(set-state-in-effect)`; tái xác minh `npm run lint`: **`Found 0 warnings and 0 errors`** trên `63` tệp).
- **Mô tả:** `npm run lint` (`oxlint`) báo `0` lỗi nhưng còn **`61` cảnh báo** trên `45` tệp (phần lớn `react(set-state-in-effect)` và `react(only-export-components)`), khiến React Compiler bỏ qua tối ưu các component liên quan.

#### Cách tái hiện
1. Chạy `cd frontend; npm run lint`.
2. **Kết quả thực tế:** `Found 61 warnings and 0 errors.`

---

### BUG_FE_US_44_JWT_LOCALSTORAGE_RISK_07

#### Khái quát lỗi
- **Phân loại:** Rủi ro bảo mật lưu trữ token / Nợ kỹ thuật (`P2`).
- **Nguồn gốc:** `US-44` ([api/index.ts](../../../frontend/src/api/index.ts#L84-L121)).
- **Trạng thái:** **`Deferred (TD-08 / v1.1)`** (đã ghi nhận tại [TECHNICAL_DEBT.md](../../TECHNICAL_DEBT.md) cho lộ trình chuyển sang `HttpOnly` cookie + CSP ở `v1.1`).
- **Mô tả:** `ApiClient` lưu JWT trong `localStorage` (`bluemoon_token`). Nếu phát sinh lỗ hổng XSS, token có thể bị đọc trực tiếp; khuyến nghị cân nhắc chuyển sang `HttpOnly; Secure; SameSite` cookie ở bản tiếp theo hoặc bổ sung ghi chú nợ kỹ thuật + CSP nghiêm ngặt.

#### Cách tái hiện
1. Mở `frontend/src/api/index.ts:84-121`.
2. **Thực tế:** `localStorage.getItem('bluemoon_token')` / `localStorage.setItem('bluemoon_token', token)`.
