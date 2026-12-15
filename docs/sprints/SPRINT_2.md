# Sprint 2 Backlog

## Phiên bản hiện tại
v1.1

## Nội dung

### Phân đoạn Sprint
- **Giai đoạn theo kế hoạch tổng thể**: Sprint 2 (`02/11/2026 - 13/11/2026`, `2 tuần`) theo đúng phân bổ 4 Sprint trong [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).
- **Quy mô cam kết**: `13 User Story – 41 SP` (`US-14`, `US-15`, `US-16`, `US-32`, `US-05`, `US-06`, `US-04`, `US-36`, `US-37`, `US-38`, `US-17`, `US-47`, `US-23`; bảng tổng hợp trong `Plan.pdf` / `PRODUCT_BACKLOG.md` ghi `41 SP`, tổng cộng từng US trong backlog là `42 SP`).
- **Quy trình thực thi lai Waterfall–Agile**: Triển khai nối tiếp Backend (`04/11/2026`, `23–24/11/2026`), sửa lỗi tích hợp PostgreSQL & công thức tính phí (3 đợt BE + 1 đợt FE tới `28/11/2026`), và hoàn tất tài liệu Đặc tả, Thiết kế Backend/Frontend tách biệt, Báo cáo lỗi (4 đợt) cùng Báo cáo kiểm thử Sprint 2.

### Mục tiêu Sprint
Hoàn chỉnh hệ sinh thái nghiệp vụ nòng cốt chuẩn bị cho kỳ thu tiền: tra cứu nhật ký kiểm toán `audit_logs`, quản lý lịch sử đơn giá và chính sách miễn giảm phí, quản lý nhân khẩu cùng import Excel nguyên tử ACID, quản lý phương tiện gửi xe và chỉ số điện nước, động cơ tính phí tổng hợp hàng tháng có khấu trừ số dư có, và thanh tìm kiếm đa thực thể Omnibox.

### Cổng nghiệm thu
- Hoàn thành 100% tiêu chí nghiệm thu của 13 User Story thuộc 5 cụm tính năng trong Sprint 2 (`AUDIT_LOG`, `FEE_RATES_EXEMPTIONS`, `RESIDENTS_SEARCH`, `VEHICLES_UTILITIES`, `BILLING_ENGINE`).
- Toàn bộ 11 bộ kiểm thử tự động Backend Sprint 2 đạt `414 passed` khi chạy từng suite riêng lẻ (`413 passed, 1 failed` khi chạy gộp cả 11 tệp trên cùng phiên SQLite `:memory:` `StaticPool` do `test_us05_residents.py` chèn trùng tên làm lệch ID ở `test_us23_omnibox_search.py::test_search_by_resident_name`); `test_contract_drift.py` (`2 passed`), `npx tsc --noEmit` (`0` lỗi) và `oxlint` (`0` lỗi, `43` cảnh báo) đạt yêu cầu.
- Đạt yêu cầu tích hợp với PostgreSQL 16 (`INET` qua `sanitize_ip_address` và `coerce_ip_to_str`, `EXCLUDE USING gist` trên `fee_rates`, `Computed` trên `utility_readings.consumption`, `CHECK (apartment_area > 0)` trên bảng `invoices` trong `01_schema.sql` và điều kiện lọc `> 0` ở router).
- Khắc phục dứt điểm 4 đợt báo cáo lỗi (`BUG_SPRINT_2_ROUND_1..4.md`), đồng bộ bổ sung tham số lọc mới vào `docs/openapi.yaml` (`df5a494`).

### Danh sách hạng mục

#### S2-TSK-01

##### User Story liên quan
`US-32`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API `GET /api/v1/audit-logs` (`ADMIN`, lọc `user_id`, `action`, `entity_type`, `from`/`to` chuẩn `timezone.utc`, ép kiểu `INET` qua `coerce_ip_to_str`, sắp xếp `created_at DESC, id DESC`), `82` ca test `test_us32_audit_log.py` và màn hình `/admin/audit-logs` (`AuditLogsPage.tsx`, `PAGE_SIZE = 20`, debounce `300ms`, đồng bộ `<datalist>` `AUDIT_ACTION_OPTIONS`/`AUDIT_ENTITY_OPTIONS`, modal chi tiết JSON) cùng nhãn Việt hóa trạng thái sao lưu trên Dashboard.

##### Trạng thái thực hiện
Hoàn thành (các commit `3feb71b`, `5fd8b3c`, `5a9ce51`, `8746ca4`, `8884b88`, `4180f21`).

#### S2-TSK-02

##### User Story liên quan
`US-14`, `US-15`, `US-16`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API lịch sử đơn giá `GET/POST /api/v1/fee-types/{id:int}/rates` (tự khép đơn giá mở và `db.flush()` trước khi chèn giá mới tránh xung đột `EXCLUDE USING gist`, chống `RATE_OVERLAP`), API chính sách miễn giảm `GET/POST /api/v1/fee-exemptions` và `POST /{id:int}/revoke` (gắn `approved_by` từ JWT, chặn quá mức phí `PER_HOUSEHOLD`, chống `EXEMPTION_OVERLAP`, `ALREADY_REVOKED`, không xóa cứng), khóa ngoại `ServiceProvider` trên `FeeType`, modal lịch sử đơn giá nội tuyến (`ratesModalOpen`) trên `FeeCatalogPage.tsx` và màn hình `/fee-exemptions` (`FeeExemptionsPage.tsx`, `PAGE_SIZE = 20`).

##### Trạng thái thực hiện
Hoàn thành (các commit `0e583a4`, `84f4823`, `e9be116`, `67dd10f`, `1f5b297`, `3b951db`, `ad9f935`).

#### S2-TSK-03

##### User Story liên quan
`US-04`, `US-05`, `US-06`, `US-23`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện CRUD nhân khẩu `/api/v1/households/{household_id:int}/residents` & `/api/v1/residents/{resident_id:int}` (ràng buộc Chủ hộ hoạt động `THUONG_TRU`/`TAM_VANG`, kiểm tra tuổi `>= 14` theo `model_fields_set`, xóa mềm `include_deleted` cho `ADMIN` kèm `reason` tùy chọn), service import Excel `POST /api/v1/import/excel` giao dịch ACID (bắt mọi lỗi dòng `422 IMPORT_FAILED`), API tìm kiếm Omnibox `GET /api/v1/search` chuẩn hóa biển số xe & xếp hạng độ liên quan, cùng màn hình `/residents` (`ResidentsPage.tsx`), `ExcelImportModal.tsx` và thanh Omnibox trên `Header.tsx` (bóc tiền tố khi điều hướng, khóa khi `must_change_password = true`, preview modal cho `TREASURER`).

##### Trạng thái thực hiện
Hoàn thành (các commit `3b1bdb5`, `ebe45f3`, `0fd743a`, `908061d`, `40f3dbb`, `0971acd`, `704945d`, `d8388a6`, `df5a494`, `3b951db`).

#### S2-TSK-04

##### User Story liên quan
`US-36`, `US-37`, `US-38`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện API quản lý phương tiện `/api/v1/vehicles*` (chuẩn hóa biển số bỏ `' '`, `'-'`, `'.'`, hủy đăng ký `INACTIVE` không xóa cứng), API chỉ số điện/nước `/api/v1/utility-readings*` (cột tính toán `Computed` `consumption`, kiểm tra `calc_method` thuộc `METERED`/`PER_INDEX`, chặn `PERIOD_CLOSED` và `PERIOD_HAS_PAYMENTS`), logic gộp phí gửi xe `PER_VEHICLE` theo từng loại xe trong động cơ kỳ thu, cùng màn hình `/vehicles` (`VehiclesPage.tsx`) và tab `utilities` trên `BillingPage.tsx`.

##### Trạng thái thực hiện
Hoàn thành (các commit `a9a69e4`, `48e4091`, `1a1ef22`, `e9be116`, `b6aa5a4`, `4aafbcf`, `67dd10f`, `df5a494`).

#### S2-TSK-05

##### User Story liên quan
`US-17`, `US-47`

##### Vai trò thực hiện
Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Hoàn thiện vòng đời kỳ thu `/api/v1/billing-periods*`, động cơ `generate_invoices` tính đủ 5 nguồn phí (`PER_VEHICLE`, `PER_M2`, `PER_HOUSEHOLD`, `PER_PERSON`, `UtilityReading`) theo chu kỳ (`MONTHLY`, `QUARTERLY`, `YEARLY`), snapshot đơn giá/diện tích, cộng `previous_debt`, đối trừ số dư có và ghi sổ `HouseholdCreditLedger (APPLIED)`, hỗ trợ chạy lại idempotent trước khi có thanh toán, API `/api/v1/invoices*`, cùng màn hình `/billing` (`BillingPage.tsx`) và mẫu in giấy báo phí qua `createPortal` `.print-portal-root`.

##### Trạng thái thực hiện
Hoàn thành (các commit `b262422`, `4017018`, `b6aa5a4`, `67dd10f`, `df5a494`).

#### S2-TSK-06

##### User Story liên quan
`US-14`, `US-15`, `US-16`, `US-32`, `US-05`, `US-06`, `US-04`, `US-36`, `US-37`, `US-38`, `US-17`, `US-47`, `US-23`

##### Vai trò thực hiện
QA Agent, Backend Developer, Frontend Developer

##### Đầu ra cần đạt
Thực thi 11 bộ kiểm thử Backend (`414 passed` khi chạy từng suite riêng lẻ; `413 passed, 1 failed` khi chạy gộp cùng phiên SQLite), rà soát hợp đồng OpenAPI (`test_contract_drift.py`: `2 passed`), kiểm tra tĩnh Frontend (`tsc`, `oxlint`), xử lý 4 đợt báo cáo lỗi (`BUG_SPRINT_2_ROUND_1..4.md`) và chốt báo cáo kiểm thử `TEST_SPRINT_2.md`.

##### Trạng thái thực hiện
Hoàn thành.

## Danh sách chỉnh sửa

### v1.0

#### Nội dung cũ
Chưa có Sprint 2 Backlog chi tiết tách riêng theo cấu trúc 4 Sprint của `Plan.pdf`.

#### Nội dung mới
Khởi tạo Sprint 2 Backlog cho `13 User Story – 41 SP` (`02/11/2026 - 13/11/2026`) bám sát [Plan.pdf](../Plan.pdf) và [PRODUCT_BACKLOG.md](../PRODUCT_BACKLOG.md).

### v1.1

#### Nội dung cũ
Chưa phản ánh đầy đủ lịch sử commit triển khai, 4 đợt sửa lỗi tích hợp (`5a9ce51`, `908061d`, `e9be116`, `b6aa5a4`, `5b5cbe7`, `704945d`, `8884b88`, `d8388a6`, `4180f21`), đồng bộ `openapi.yaml` (`df5a494`) và các cập nhật liên quan từ Sprint 3 (`3b951db`, `ad9f935`).

#### Nội dung mới
Cập nhật đầy đủ mã commit, đầu ra thực tế, phạm vi giới hạn in từng giấy báo phí tại Frontend (`US-47`), phạm vi Omnibox 4 thực thể (`US-23`), ghi nhận chính xác kết quả chạy tách/gộp kiểm thử Sprint 2 (`414` riêng lẻ / `413 passed, 1 failed` khi chạy gộp) và bổ sung kiểm tra tĩnh Frontend + `test_contract_drift.py`.
