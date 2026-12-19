# BÁO CÁO KIỂM THỬ HỘP TRẮNG, ĐỒ THỊ LUỒNG ĐIỀU KHIỂN (CFG) & ĐỘ PHỦ MÃ NGUỒN

> **Ghi chú đối chiếu:** Số liệu gốc ghi nhận ở mốc `PG18` (`a2a4afb`). Kết quả tái xác minh mới nhất trên Docker `postgres:16` (`4997a15`): `pytest --pg` `1.225/1.225` (sau tinh gọn test, `C0 = 94.69%`, `backup_service 95%`), IPC `01/01b/02/04 PASS`, Locust `1.709 reqs / 0 lỗi / p95 = 290ms`, Playwright E2E `5/5 PASS` (`71.87s`). Phán quyết UAT chính thức xem tại `docs/tests/ACCEPTANCE_TEST.md`.

## Phiên bản hiện tại
`v1.0`

---

## Nội dung

### 1. Thông tin chung & Mục tiêu Kiểm thử Hộp trắng

- **Người thực hiện (QA độc lập):** QA Agent
- **Ngày lập:** `2026-12-18`
- **Môi trường đo kiểm chuẩn:** Python `3.13.12`, FastAPI Backend (`backend/app`, `78` tệp, `9.292` câu lệnh, `2.646` nhánh thực thi), CSDL **PostgreSQL 18** (`bluemoon_test_run` nạp trực tiếp từ [01_schema.sql](../../../database/01_schema.sql) gồm `33` bảng, `5` views, `17` triggers, `13` functions).
- **Công cụ kiểm thử hộp trắng:**
  - `radon cc` (`6.0.1`) — đo độ phức tạp chu trình McCabe mở rộng ($V(G)$) trên toàn bộ `484` hàm/phương thức.
  - `pytest-cov` (`7.1.0`) / `coverage.py` (`--cov=app --cov-branch`) — đo chính xác độ phủ câu lệnh ($C_0$) và độ phủ nhánh ($C_1$).
  - `Hypothesis` (`6.176.1`) — kiểm thử tính chất bất biến (Property-based Testing) với `3.140` mẫu sinh ngẫu nhiên mỗi lượt chạy.
- **Bộ kiểm thử hộp trắng & bất biến được bổ sung:**
  - [test_unit_whitebox_branches.py](../../../backend/tests/test_unit_whitebox_branches.py): `25` bài kiểm thử đơn vị phủ nhánh và đường đi cơ sở (CFG Basis Path) cho `11` module có lỗ hổng phủ nhánh hoặc $V(G)$ cao.
  - [test_property_financial_invariants.py](../../../backend/tests/test_property_financial_invariants.py): `17` bài kiểm thử tính chất bất biến (`@given`) cho `5` nhóm bất biến tài chính & nghiệp vụ cốt lõi.

#### Tóm tắt kết quả đạt được (PostgreSQL 18)

| Chỉ số kiểm thử hộp trắng | Mốc nền (Baseline) | Sau bổ sung Hộp trắng & Bất biến | Chênh lệch ($\Delta$) | Đánh giá mục tiêu |
| :--- | :---: | :---: | :---: | :---: |
| **Độ phủ câu lệnh ($C_0$)** | `90.23%` (`8.364 / 9.270`) | **`94.73%`** (`8.802 / 9.292`) | **`+4.50 pp`** (`+438` lệnh) | Đạt xuất sắc ($\ge 90\%$) |
| **Độ phủ nhánh ($C_1$)** | `74.68%` (`1.973 / 2.642`) | **`83.41%`** (`2.207 / 2.646`) | **`+8.73 pp`** (`+234` nhánh) | Đạt mục tiêu (`80–85%`) |
| **Độ phủ tổng hợp (`coverage.py`)** | `86.78%` | **`92.22%`** | **`+5.44 pp`** | Cải thiện mạnh |
| **Phủ nhánh khả thi 4 hàm CFG trọng điểm** | `13.2% – 92.9%` | **`100.0%`** *(3 hàm 100%, 1 hàm 100% nhánh khả thi)* | Đạt trọn bộ Basis Path | Đạt |
| **Bất biến `Hypothesis` (PG18 & SQLite)** | Chưa có | **`17/17 PASS`** (`3.140` mẫu/CSDL, `0` phản ví dụ) | `+3.140` ca sinh tự động | Đạt |

---

### 2. Phân tích Độ phức tạp Chu trình (`radon cc` — Cyclomatic Complexity)

#### 2.1. Phân bố độ phức tạp trên toàn bộ `484` hàm/phương thức Backend

| Hạng Radon | Khoảng $V(G)$ | Số hàm/phương thức | Tỷ trọng | Mức rủi ro bảo trì & kiểm thử |
| :---: | :---: | :---: | :---: | :--- |
| **A** | `1 – 5` | `347` | `71.7%` | Thấp — cấu trúc đơn giản |
| **B** | `6 – 10` | `70` | `14.5%` | Thấp–trung bình |
| **C** | `11 – 20` | `46` | `9.5%` | Trung bình — cần kiểm soát đủ nhánh biên |
| **D** | `21 – 30` | `12` | `2.5%` | Cao — bắt buộc kiểm thử phủ nhánh hộp trắng |
| **E** | `31 – 40` | `3` | `0.6%` | Rất cao — rủi ro sót nhánh ngoại lệ lớn |
| **F** | `> 40` | `6` | `1.2%` | Đặc biệt cao — ưu tiên phủ nhánh & bất biến |
| **Tổng** | — | **`484`** | **`100.0%`** | **`21` hàm hạng D–F cần giám sát chặt** |

#### 2.2. Top `16` hàm có độ phức tạp chu trình $V(G)$ cao nhất Backend

| STT | Hàm / Phương thức | Tệp nguồn (dòng) | $V(G)$ (Hạng) | Nghiệp vụ / US | Biện pháp kiểm thử hộp trắng áp dụng |
| :-: | :--- | :--- | :-: | :--- | :--- |
| `1` | `_parse_and_validate_excel` | [import_service.py](../../../backend/app/services/import_service.py#L65-L421) | `108` (`F`) | Import Excel cư dân (`US-04`) | Bổ sung phủ nhánh lỗi từng cột, dòng trắng, trùng căn/hộ (`C1: 75.0% → 95.0%`) |
| `2` | `_validate_and_normalize_proposed_data` | [portal.py](../../../backend/app/routers/portal.py#L228-L534) | `95` (`F`) | Portal đề nghị sửa hồ sơ (`US-34`) | Kiểm tra hợp đồng schema + lên kế hoạch Bảng quyết định Hộp đen |
| `3` | `build_revenue_report` | [revenue_report.py](../../../backend/app/services/revenue_report.py#L219-L566) | `87` (`F`) | Báo cáo doanh thu 3 dòng tiền (`US-24..26`) | Bổ sung phủ nhánh đủ 4 chế độ `group_by`, lọc kỳ/ngày, xuất XLSX/PDF (`C1: 53.0% → 92.5%`) |
| `4` | `generate_invoices` | [billing.py](../../../backend/app/routers/billing.py#L220-L608) | `58` (`F`) | Lập kỳ thu & tính phí (`US-17, 37`) | Chứng minh bất biến miễn giảm, khấu trừ credit FIFO bằng `Hypothesis` |
| `5` | `create_payment` | [cashier.py](../../../backend/app/routers/cashier.py#L576-L888) | `49` (`F`) | Quầy thu & gạch nợ FIFO (`US-19`) | Chứng minh bảo toàn công nợ FIFO bằng `Hypothesis` trên PG18 |
| `6` | `global_search` | [search.py](../../../backend/app/routers/search.py#L65-L295) | `47` (`F`) | Tìm kiếm toàn hệ thống (`US-23`) | Bất biến chuẩn hóa tiếng Việt (`normalize_vietnamese_text`) |
| `7` | `create_utility_payment` | [utilities.py](../../../backend/app/routers/utilities.py#L905-L1102) | `40` (`E`) | Thu hộ tiện ích (`US-39`) | Bổ sung phủ nhánh lỗi 400/404/409, idempotency replay & hủy (`C1: 68.2% → 90.3%`) |
| `8` | `build_debt_report` | [debt_report.py](../../../backend/app/services/debt_report.py#L70-L191) | `35` (`E`) | Báo cáo công nợ quá hạn (`US-21`) | Bất biến `resolve_invoice_status_and_overdue` (`200` mẫu) |
| `9` | `approve_change_request` | [portal.py](../../../backend/app/routers/portal.py#L1511-L1743) | `32` (`E`) | Duyệt đề nghị sửa đổi (`US-34`) | Kiểm tra trạng thái & hợp đồng Schema |
| `10` | `update_fee_type` | [fee_types.py](../../../backend/app/routers/fee_types.py#L246-L377) | `30` (`D`) | Cập nhật danh mục phí (`US-13`) | Phủ ở bộ Hộp đen Bảng quyết định & BVA |
| `11` | `build_residency_report` | [residency_report.py](../../../backend/app/services/residency_report.py#L104-L223) | `30` (`D`) | Báo cáo cư trú công an (`US-11`) | Phủ ở bộ Hộp đen & xuất Excel đối chiếu |
| `12` | `update_resident` | [residents.py](../../../backend/app/routers/residents.py#L348-L455) | `29` (`D`) | Cập nhật nhân khẩu (`US-06`) | Kiểm thử CFG hàm lõi `validate_d08_cccd` (`100%` $C_0, C_1$) |
| `13` | `_build_invoice_notice_story` | [receipt_pdf.py](../../../backend/app/services/receipt_pdf.py#L668-L819) | `28` (`D`) | Tạo PDF giấy báo phí (`US-47`) | Đã có bộ kiểm thử đơn vị PDF (`test_unit_receipt_pdf.py`) |
| `14` | `render_payment_receipt_pdf` | [receipt_pdf.py](../../../backend/app/services/receipt_pdf.py#L193-L600) | `27` (`D`) | In biên lai PDF (`US-20`) | Đã có bộ kiểm thử đơn vị PDF & watermark `BẢN SAO` |
| `15` | `build_tabular_pdf` | [report_export.py](../../../backend/app/services/report_export.py#L167-L313) | `27` (`D`) | Xuất PDF báo cáo (`US-26, 42`) | Phủ thêm qua nhánh xuất PDF doanh thu & quyết toán (`94%` cover) |
| `16` | `execute_pg_restore_job` | [backup_service.py](../../../backend/app/services/backup_service.py#L326-L493) | `25` (`D`) | Phục hồi CSDL an toàn PA B (`US-45`) | **Hàm CFG trọng điểm — phủ `100%` (`90/90` dòng, `24/24` nhánh)** |

---

### 3. Đồ thị Luồng Điều khiển (CFG) & Kiểm thử Đường đi Cơ sở (Basis Path Testing)

Bốn hàm trọng yếu đại diện cho 4 phân hệ rủi ro cao nhất (Tính tiền bậc thang tiện ích, Quy tắc CCCD D-08, Thống kê tỷ lệ thu kỳ, và Phục hồi CSDL an toàn) được xây dựng **Đồ thị Luồng Điều khiển (CFG)** đơn đầu vào / đơn đầu ra (`START` → `END`), kiểm chứng công thức McCabe:

$$V_{\text{CFG}}(G) = E - N + 2 = P + 1$$

trong đó $N$ là số đỉnh, $E$ là số cạnh, $P$ là số đỉnh quyết định nhị phân (bậc ra $= 2$), đồng thời giải trình phần cộng thêm của các biểu thức ngắn mạch (`and`/`or`/toán tử 3 ngôi nội dòng) để khớp tuyệt đối với chỉ số McCabe mở rộng $V_{\text{radon}}(G)$ do `radon cc` báo cáo.

---

#### 3.1. CFG 1 — `compute_tiered_utility_charge` ([utility_service.py](../../../backend/app/services/utility_service.py#L16-L83))

- **Nghiệp vụ:** Tính tiền điện/nước theo biểu giá bậc thang lũy tiến (`US-38`, `AC-38.3`, `D-15`), hỗ trợ cả ngưỡng liên tiếp (`0..50, 50..100`) và ngưỡng rời rạc (`0..50, 51..100`), bảo đảm `tier_breakdown` không bao giờ rỗng.
- **Thông số đồ thị:** $N = 18$, $E = 24$, $P = 7$ đỉnh quyết định (`D1..D7`).
  - $V_{\text{CFG}}(G) = E - N + 2 = 24 - 18 + 2 = 8 = P + 1$.
  - Cộng thêm `4` điều kiện con nội dòng (`and` dòng 45, `and` dòng 57, toán tử 3 ngôi dòng 62 và dòng 76) $\Rightarrow V_{\text{radon}}(G) = 8 + 4 = 12$ (Hạng `C`).
- **Độ phủ đạt được:** **`26/26` câu lệnh (`100.0%` $C_0$)**, **`10/10` nhánh (`100.0%` $C_1$)**.

```mermaid
flowchart TD
    S["START: Sắp xếp tier_rates (L25)"] --> D1{"D1 (L26): not ordered?"}
    D1 -->|True| E1["E1 (L27): raise 409 TARIFF_NOT_CONFIGURED"]
    E1 --> END(["END"])
    D1 -->|False| B1["B1 (L33-35): Khởi tạo breakdown, total, prev_upper"]
    B1 --> D2{"D2 (L37): Còn tier trong ordered?"}
    D2 -->|True| D3{"D3 (L45): idx > 0 và raw_from == prev_upper + 1?"}
    D3 -->|True| B2["B2 (L44): effective_start = prev_upper"]
    D3 -->|False| B3["B3 (L46): effective_start = raw_from"]
    B2 --> D4{"D4 (L49): raw_to is not None?"}
    B3 --> D4
    D4 -->|True| B4["B4 (L50-52): qty = max(0, min(q, upper) - start); cập nhật prev_upper"]
    D4 -->|False| B5["B5 (L54): qty = max(0, q - start)"]
    B4 --> D5{"D5 (L57): qty_in_tier > 0?"}
    B5 --> D5
    D5 -->|True| B6["B6 (L58-68): Thêm dòng breakdown; cộng dồn total_amount"]
    D5 -->|False| D6{"D6 (L57b): idx == 0 và consumption == 0?"}
    D6 -->|True| B6
    D6 -->|False| D2
    B6 --> D2
    D2 -->|False| D7{"D7 (L70): not breakdown?"}
    D7 -->|True| B7["B7 (L71-81): Thêm dòng dự phòng tier đầu (qty=0, amount=0)"]
    D7 -->|False| B8["B8 (L83): return (breakdown, total_amount)"]
    B7 --> B8
    B8 --> END
```

| Đường đi cơ sở | Chuỗi đỉnh CFG | Dữ liệu đầu vào đại diện | Kết quả kỳ vọng | Ánh xạ ca kiểm thử (`test_unit_whitebox_branches.py`) |
| :-: | :--- | :--- | :--- | :--- |
| **BP-1.1** | `S→D1(T)→E1→END` | `tier_rates = []` | Ném `AppAPIException(409, TARIFF_NOT_CONFIGURED)` | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.2** | `S→D1(F)→B1→D2(T)→D3(F)→B3→D4(T)→B4→D5(F)→D6(T)→B6→D2(F)→D7(F)→B8→END` | `q = 0`, biểu giá 2 bậc `[0..50], [50..None]` | `total = 0`, `len(breakdown) == 1` | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.3** | `...→D3(F)→B3→D4(T)→B4→D5(T)→B6→D2(T)→D3(T)→B2→D4(F)→B5→D5(T)→B6→D2(F)→D7(F)→B8→END` | `q = 75`, ngưỡng rời rạc `[0..50], [51..None]` | `50*1000 + 25*2000 = 100.000`, `2` dòng | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.4** | `...→D4(T)→B4→D5(T)→B6→D2(T)→D3(F)→B3→D4(F)→B5→D5(F)→D6(F)→D2(F)→D7(F)→B8→END` | `q = 30`, ngưỡng liên tiếp `[0..50], [50..None]` | Chỉ tính bậc 1 (`qty=30`), bỏ qua bậc 2 (`qty=0`) | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.5** | `...→D3(F)→B3→D4(F)→B5→D5(T)→B6→D2(F)→D7(F)→B8→END` | `q = 10`, biểu giá 1 bậc mở `[0..None]` | `raw_to is None` ngay ở bậc đầu | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.6** | `...→D3(F)→B3→D4(T)→B4→D5(F)→D6(F)→D2(F)→D7(T)→B7→B8→END` | `q = 5`, bậc đầu bắt đầu từ `from_qty = 10`, `to_qty = 50` | `breakdown` rỗng sau vòng lặp $\Rightarrow$ kích hoạt nhánh fallback `L70` | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.7** | Nhánh `L76` (`first["to_qty"] is None`) trong `B7` | `q = 5`, bậc đầu `[10..None]` | Fallback `L70` với `to_qty = None` | `TestUtilityServiceWhitebox::test_compute_tiered_utility_charge_all_cfg_basis_paths` |
| **BP-1.8** | Nhánh sắp xếp ngược `ordered` (`S`) | `tier_rates` đảo ngược thứ tự `[tier 2, tier 1]` | Tự sắp đúng `tier_order`, ra kết quả đồng nhất | `TestTieredUtilityInvariants::test_permutation_invariance_of_tier_input_order` |

---

#### 3.2. CFG 2 — `validate_d08_cccd` ([validators.py](../../../backend/app/services/validators.py#L64-L116))

- **Nghiệp vụ:** Thực thi quy tắc `D-08` (`AC-05.3`, `AC-08.1`): chặn ngày sinh tương lai, bắt buộc CCCD `9–12` chữ số với công dân từ đủ `14` tuổi trở lên, và cho phép trẻ `< 14` tuổi vắng CCCD khi có lý do hợp lệ (`no_cccd_reason`).
- **Thông số đồ thị:** $N = 16$, $E = 21$, $P = 6$ đỉnh quyết định (`D1..D6`).
  - $V_{\text{CFG}}(G) = E - N + 2 = 21 - 16 + 2 = 7 = P + 1$.
  - Cộng thêm `5` toán tử logic ngắn mạch nội dòng (`and` L79, `and`/`or` L88, `and`/`and` L109) $\Rightarrow V_{\text{radon}}(G) = 7 + 5 = 12$ (Hạng `C`).
- **Độ phủ đạt được:** **`17/17` câu lệnh (`100.0%` $C_0$)**, **`12/12` nhánh (`100.0%` $C_1$)**.

```mermaid
flowchart TD
    S["START (L76-77): normalize_cccd_or_raise & clean_optional_str"] --> D1{"D1 (L79): dob != None và dob > today?"}
    D1 -->|True| R1["R1 (L80): raise 400 (ngày sinh tương lai)"]
    R1 --> END(["END"])
    D1 -->|False| D2{"D2 (L87): dob is None?"}
    D2 -->|True| D3{"D3 (L88): not cccd và (not req_reason hoặc not reason)?"}
    D3 -->|True| R2["R2 (L89): raise 400 (thiếu CCCD và lý do)"]
    D3 -->|False| R3["R3 (L95): return (cccd, reason)"]
    R2 --> END
    R3 --> END
    D2 -->|False| B1["B1 (L97): age = calculate_age(dob)"]
    B1 --> D4{"D4 (L98): age >= 14?"}
    D4 -->|True| D5{"D5 (L99): not cccd?"}
    D5 -->|True| R4["R4 (L100): raise 400 (từ 14 tuổi thiếu CCCD)"]
    D5 -->|False| R5["R5 (L106): return (cccd, reason)"]
    R4 --> END
    R5 --> END
    D4 -->|False| D6{"D6 (L109): not cccd và req_reason và not reason?"}
    D6 -->|True| R6["R6 (L110): raise 400 (trẻ <14 thiếu lý do)"]
    D6 -->|False| R7["R7 (L116): return (cccd, reason)"]
    R6 --> END
    R7 --> END
```

| Đường đi cơ sở | Chuỗi đỉnh CFG | Dữ liệu đầu vào đại diện | Kết quả kỳ vọng | Ánh xạ ca kiểm thử |
| :-: | :--- | :--- | :--- | :--- |
| **BP-2.1** | `S→D1(T)→R1→END` | `dob = today + 1 ngày`, `cccd = None` | Ném `400 VALIDATION_ERROR` (ngày sinh tương lai) | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |
| **BP-2.2** | `S→D1(F)→D2(T)→D3(T)→R2→END` | `dob = None`, `cccd = None`, `reason = ""` | Ném `400 VALIDATION_ERROR` (thiếu CCCD & lý do) | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |
| **BP-2.3** | `S→D1(F)→D2(T)→D3(F)→R3→END` | `dob = None`, `cccd = None`, `reason = "Tạm trú"`, `req_reason = True` | Trả `(None, "Tạm trú")` | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |
| **BP-2.4** | `S→D1(F)→D2(F)→B1→D4(T)→D5(T)→R4→END` | `age == 14` (đúng sinh nhật 14 tuổi), `cccd = None`, `reason = "Chưa làm"` | Ném `400 VALIDATION_ERROR` (đủ 14 tuổi bắt buộc CCCD) | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` & `Hypothesis` |
| **BP-2.5** | `S→D1(F)→D2(F)→B1→D4(T)→D5(F)→R5→END` | `age >= 14`, `cccd = "001090001234"` | Trả `("001090001234", None)` | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |
| **BP-2.6** | `S→D1(F)→D2(F)→B1→D4(F)→D6(T)→R6→END` | `age == 13`, `cccd = None`, `reason = "   "`, `req_reason = True` | Ném `400 VALIDATION_ERROR` (trẻ <14 thiếu lý do) | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |
| **BP-2.7** | `S→D1(F)→D2(F)→B1→D4(F)→D6(F)→R7→END` | `age == 13`, `cccd = None`, `reason = "Trẻ em dưới 14 tuổi"` (hoặc `req_reason = False`) | Trả `(None, "Trẻ em dưới 14 tuổi")` | `TestValidatorsWhitebox::test_validate_d08_cccd_all_cfg_basis_paths` |

---

#### 3.3. CFG 3 — `compute_period_collection_stats` ([revenue_report.py](../../../backend/app/services/revenue_report.py#L57-L134))

- **Nghiệp vụ:** Tổng hợp phải thu (`receivable`), thực thu (`collected`), công nợ (`total_debt`), phân loại 3 nhóm hộ (`paid / partial / unpaid`) và tỷ lệ hoàn thành kỳ thu (`collection_rate_pct`, `AC-17.1`, `US-25`).
- **Thông số đồ thị:** $N = 21$, $E = 28$, $P = 8$ đỉnh quyết định (`D1..D8`).
  - $V_{\text{CFG}}(G) = E - N + 2 = 28 - 21 + 2 = 9 = P + 1$.
  - Cộng thêm `5` biểu thức nội dòng (`list comprehension` L74, 2 toán tử `or` L101, `or` L110, `and` L120) $\Rightarrow V_{\text{radon}}(G) = 9 + 5 = 14$ (Hạng `C`).
- **Độ phủ đạt được:** **`45/46` câu lệnh (`97.8%` $C_0$, `100%` câu lệnh khả thi)**, **`15/16` nhánh (`93.8%` $C_1$, `100%` nhánh khả thi)**.
- **Phát hiện hộp trắng quan trọng (Đường đi bất khả thi — Infeasible Path):** Nhánh `D8(False) → B9 (L123: rate = 0.0)` là **nhánh phòng thủ bất khả thi về mặt toán học** vì:
  1. Nếu `not invoices`, hàm đã kết thúc sớm tại `D1(True) → R0 (L62–72)` nên khi đi tới `D8 (L120)`, `invoices` luôn khác rỗng.
  2. Khi đi vào nhánh `elif` ở `L120`, điều kiện `rec_int > 0` đã sai $\Rightarrow \text{rec\_int} = 0$. Mà theo công thức dòng `86–91`, $\text{rec} = \max(0, \text{net} - \text{credit\_covered}) = 0 \implies \text{effective\_outstanding} = \max(0, \text{net} - \text{credit\_covered} - \text{cash\_paid}) = 0 \implies \text{debt\_int} \equiv 0$. Do đó `invoices and debt_int == 0` luôn nhận giá trị `True`.

```mermaid
flowchart TD
    S["START (L59-61): Truy vấn danh sách Invoice của period.id"] --> D1{"D1 (L62): not invoices?"}
    D1 -->|True| R0["R0 (L63-72): Trả về 0 toàn bộ (rate=0.0)"]
    R0 --> END(["END"])
    D1 -->|False| B1["B1 (L74-80): Gọi compute_item_credit_breakdowns"]
    B1 --> D2{"D2 (L82): Còn bd trong breakdowns?"}
    D2 -->|True| D3{"D3 (L83): bd.billing_period_id != period.id?"}
    D3 -->|True| D2
    D3 -->|False| B2["B2 (L85-91): Cộng dồn inv_receivable, inv_collected, inv_credit, inv_outstanding"]
    B2 --> D2
    D2 -->|False| D4{"D4 (L100): Còn inv trong invoices?"}
    D4 -->|True| D5{"D5 (L108): out <= 0?"}
    D5 -->|True| B3["B3 (L109): paid_cnt += 1"]
    D5 -->|False| D6{"D6 (L110): col > 0 hoặc cred > 0?"}
    D6 -->|True| B4["B4 (L111): partial_cnt += 1"]
    D6 -->|False| B5["B5 (L113): unpaid_cnt += 1"]
    B3 --> D4
    B4 --> D4
    B5 --> D4
    D4 -->|False| B6["B6 (L115-117): Làm tròn rec_int, col_int, debt_int"]
    B6 --> D7{"D7 (L118): rec_int > 0?"}
    D7 -->|True| B7["B7 (L119): rate = min(100.0, round(col*100/rec, 2))"]
    D7 -->|False| D8{"D8 (L120): invoices và debt_int == 0?"}
    D8 -->|True| B8["B8 (L121): rate = 100.0"]
    D8 -->|False| B9["B9 (L123): rate = 0.0 (INFEASIBLE)"]
    B7 --> R1["R1 (L125-134): return PeriodCollectionStats"]
    B8 --> R1
    B9 --> R1
    R1 --> END
```

| Đường đi cơ sở | Chuỗi đỉnh CFG trọng yếu | Trạng thái | Kịch bản kiểm thử tương ứng |
| :-: | :--- | :-: | :--- |
| **BP-3.1** | `S→D1(T)→R0→END` | **Khả thi — Đã phủ** | Kỳ thu trống `bp3` chưa lập hóa đơn (`rate = 0.0`) |
| **BP-3.2** | `S→D1(F)→B1→D2(T)→D3(T)→D2(F)...` | **Khả thi — Đã phủ** | Hộ có hóa đơn ở cả `bp1` và `bp2`, `breakdowns` chứa dòng thuộc kỳ khác bị bỏ qua tại `L83` |
| **BP-3.3** | `...→D2(T)→D3(F)→B2→D2(F)...` | **Khả thi — Đã phủ** | Cộng dồn dòng phí thuộc đúng `period.id` |
| **BP-3.4** | `...→D4(T)→D5(T)→B3→D4(F)...` | **Khả thi — Đã phủ** | Hộ `hh1` đã nộp đủ (`out == 0` $\Rightarrow$ `paid_cnt += 1`) |
| **BP-3.5** | `...→D4(T)→D5(F)→D6(T)→B4→D4(F)...` | **Khả thi — Đã phủ** | Hộ `hh2` nộp một phần `40.000/100.000` (`partial_cnt += 1`) |
| **BP-3.6** | `...→D4(T)→D5(F)→D6(F)→B5→D4(F)...` | **Khả thi — Đã phủ** | Hộ `hh3` chưa nộp (`unpaid_cnt += 1`) |
| **BP-3.7** | `...→B6→D7(T)→B7→R1→END` | **Khả thi — Đã phủ** | Kỳ `bp1` có `rec_int = 300.000 > 0` $\Rightarrow$ tính tỷ lệ phần trăm có chặn trần `100.0` |
| **BP-3.8** | `...→B6→D7(F)→D8(T)→B8→R1→END` | **Khả thi — Đã phủ** | Kỳ `bp2` có hóa đơn miễn giảm 100% (`rec_int == 0, debt_int == 0`) $\Rightarrow$ `rate = 100.0` |
| **BP-3.9** | `...→B6→D7(F)→D8(F)→B9→R1→END` | **Bất khả thi (Infeasible)** | Chứng minh toán học ở trên: `invoices` luôn khác rỗng sau `L62` và `rec_int == 0` kéo theo `debt_int == 0` |

---

#### 3.4. CFG 4 — `execute_pg_restore_job` ([backup_service.py](../../../backend/app/services/backup_service.py#L326-L493))

- **Nghiệp vụ:** Thực thi phục hồi bán tự động an toàn Phương án B (`US-45`, `AC-45.3`): kiểm định mã băm `.sha256`, kiểm tra mục lục `pg_restore --list`, tạo CSDL đích tách biệt (`createdb --template=template0`, tuyệt đối không ghi đè CSDL đang chạy), phục hồi `--single-transaction`, đồng bộ `sync_document_counters` chống trùng số biên lai, và ghi `AuditLog`.
- **Thông số đồ thị:** $N = 28$, $E = 40$, $P = 13$ đỉnh quyết định cấu trúc (`D1..D13`).
  - $V_{\text{CFG}}(G) = E - N + 2 = 40 - 28 + 2 = 14 = P + 1$.
  - Cộng thêm `11` toán tử ngắn mạch `or` nội dòng (L338, L352, L362, L392, L397, 2×L418, 2×L443, 2×L473) $\Rightarrow V_{\text{radon}}(G) = 14 + 11 = 25$ (Hạng `D`).
- **Độ phủ đạt được:** **`90/90` câu lệnh (`100.0%` $C_0$)**, **`24/24` nhánh (`100.0%` $C_1$)** — nâng toàn bộ `backup_service.py` từ `31.6%` $C_0$ / `13.2%` $C_1$ lên **`97.5%` $C_0$ / `86.8%` $C_1$**.

```mermaid
flowchart TD
    S["START (L335-337): Mở SessionLocal; đọc restore_job"] --> D1{"D1 (L338): not restore_job hoặc not source_backup_id?"}
    D1 -->|True| FIN["FIN (L493): finally db.close()"]
    D1 -->|False| D2{"D2 (L342): not source_job?"}
    D2 -->|True| F1["F1 (L343-347): FAILED (không thấy bản nguồn)"]
    F1 --> FIN
    D2 -->|False| D3{"D3 (L353): not archive_raw?"}
    D3 -->|True| F2["F2 (L354-358): FAILED (chưa có đường dẫn)"]
    F2 --> FIN
    D3 -->|False| D4{"D4 (L362): Thiếu tệp .dump hoặc .sha256?"}
    D4 -->|True| F3["F3 (L363-367): FAILED (thiếu tệp sao lưu)"]
    F3 --> FIN
    D4 -->|False| D5{"D5 (L371): actual_sha != expected_sha?"}
    D5 -->|True| F4["F4 (L372-376): FAILED (sai SHA-256)"]
    F4 --> FIN
    D5 -->|False| D6{"D6 (L380): pg['password'] khác rỗng?"}
    D6 -->|True| B1["B1 (L381): Gán env PGPASSWORD"]
    D6 -->|False| D7{"D7 (L390): pg_restore --list != 0?"}
    B1 --> D7
    D7 -->|True| F5["F5 (L391-395): FAILED (archive lỗi)"]
    F5 --> FIN
    D7 -->|False| D8{"D8 (L398): target_db không khớp regex an toàn?"}
    D8 -->|True| B2["B2 (L399): Chuẩn hóa về bluemoon_restored_id"]
    D8 -->|False| D9{"D9 (L416): createdb != 0?"}
    B2 --> D9
    D9 -->|True| F6["F6 (L417-421): FAILED (createdb lỗi)"]
    F6 --> FIN
    D9 -->|False| D10{"D10 (L441): pg_restore != 0?"}
    D10 -->|True| F7["F7 (L442-446): FAILED (pg_restore lỗi)"]
    F7 --> FIN
    D10 -->|False| D11{"D11 (L471): psql sync_counters != 0?"}
    D11 -->|True| F8["F8 (L472-476): FAILED (sync counter lỗi)"]
    F8 --> FIN
    D11 -->|False| D12{"D12 (L484): Phát sinh ngoại lệ bất ngờ (except)?"}
    D12 -->|False| OK["OK (L478-483): SUCCEEDED + commit"]
    OK --> FIN
    D12 -->|True| D13{"D13 (L487): Nạp lại restore_job tồn tại?"}
    D13 -->|True| F9["F9 (L488-491): FAILED (ghi nhận exc) + commit"]
    D13 -->|False| FIN
    F9 --> FIN
    FIN --> END(["END"])
```

| Đường đi cơ sở | Cổng rẽ nhánh kích hoạt | Kịch bản kiểm thử trong `TestBackupServiceWhitebox::test_execute_pg_restore_job_all_12_cfg_basis_paths` | Kết quả xác minh |
| :-: | :--- | :--- | :--- |
| **BP-4.1** | `D1(True)` | `restore_job_id = 999999` và `source_backup_id = None` | Thoát an toàn, không lỗi |
| **BP-4.2** | `D2(True)` | Proxy session giả lập bản sao lưu nguồn bị xóa (`source_job = None`) | `status == "FAILED"`, báo không tìm thấy nguồn |
| **BP-4.3** | `D3(True)` | Bản sao lưu nguồn có `storage_location = file_path = None` | `status == "FAILED"`, báo thiếu đường dẫn |
| **BP-4.4** | `D4(True)` | Đường dẫn trỏ tới tệp `.dump` không tồn tại trên đĩa | `status == "FAILED"`, báo thiếu `.dump`/`.sha256` |
| **BP-4.5** | `D5(True)` | Tệp `.sha256` chứa mã băm giả mạo (`"0" * 64`) | `status == "FAILED"`, dừng khẩn cấp vì lệch SHA-256 |
| **BP-4.6** | `D6(True) → D7(True)` | `PGPASSWORD` có giá trị; `pg_restore --list` trả mã `1` | `status == "FAILED"`, lưu `stderr` lỗi mục lục |
| **BP-4.7** | `D8(True) → D9(True)` | `storage_location = "INVALID-DB-NAME;DROP"`; `createdb` trả mã `1` | Tự chuẩn hóa tên DB an toàn, ghi `FAILED (createdb err)` |
| **BP-4.8** | `D8(False) → D10(True)` | `target_db` hợp lệ; `pg_restore --exit-on-error` trả mã `1` | `status == "FAILED"`, ghi `restore err` |
| **BP-4.9** | `D11(True)` | `psql` chạy `sync_document_counters` trả mã `1` | `status == "FAILED"`, ghi `sync err` |
| **BP-4.10** | `D12(True) → D13(True)` | `subprocess.run` ném `OSError("subprocess crash")` | Rollback, nạp lại `restore_job`, cập nhật `FAILED` |
| **BP-4.11** | `D12(True) → D13(False)` | Phiên `_VanishingSession` lỗi ngay lần `scalar()` đầu và trả `None` sau rollback | Rollback an toàn, đóng kết nối không văng ngoại lệ |
| **BP-4.12** | `D6(False) → ... → D12(False) → OK` | `pg["password"] = ""` và toàn bộ tiến trình con trả `0` | `status == "SUCCEEDED"`, `storage_location == "bluemoon_restored_ok"` |
| **BP-4.13** | Nhánh phụ `D1` (tồn tại job, thiếu `source_backup_id`) | `BackupJob(RESTORE, source_backup_id=None)` | Nhánh phải ngắn mạch `or` dòng 338, thoát an toàn |
| **BP-4.14** | Nhánh phụ `D8(False) → D9(False) → D10(False) → D11(False)` | Toàn tuyến phục hồi sạch với tên DB hợp lệ & có `PGPASSWORD` | Khép kín 100% nhánh cạnh đồ thị (`24/24` nhánh) |

---

### 4. Kết quả Kiểm thử Tính chất Bất biến (`Hypothesis` — Property-based Testing)

Bộ [test_property_financial_invariants.py](../../../backend/tests/test_property_financial_invariants.py) thực thi **`17` bài kiểm thử tính chất (`@given`)** sinh tự động **`3.140` bộ dữ liệu đầu vào ngẫu nhiên** trên cả **SQLite** (`2.56s`) và **PostgreSQL 18** (`9.04s`, dùng `SAVEPOINT` lồng nhau để kiểm định trực tiếp trên trigger & ràng buộc `CHECK`/`UNIQUE` thực tế).

| Nhóm bất biến | Hàm / Schema kiểm chứng | Số bài `@given` | Mẫu sinh / lượt | Phản ví dụ (Counterexample) | Các bất biến toán học & nghiệp vụ đã chứng minh |
| :--- | :--- | :-: | :-: | :-: | :--- |
| **1. Biểu giá tiện ích bậc thang** (`US-38`, `D-15`) | `compute_tiered_utility_charge` | `4` | `700` | `0` | • $\text{len}(\text{breakdown}) \ge 1$, $\text{total} = \sum \text{amount}_i \ge 0$.<br>• $\sum q_i = q$ (sai số $<10^{-6}$); $q=0 \Rightarrow \text{total}=0$.<br>• Đơn điệu không giảm: $q_1 \le q_2 \Rightarrow f(q_1) \le f(q_2)$.<br>• Bất biến hoán vị thứ tự danh sách bậc đầu vào.<br>• Tương đương tuyệt đối giữa ngưỡng liên tiếp và ngưỡng rời rạc. |
| **2. Khấu trừ Số dư có FIFO & Quá hạn** (`US-17`, `US-19`) | `compute_item_credit_breakdowns`, `resolve_invoice_status_and_overdue` | `2` | `250` | `0` | • Bảo toàn từng dòng phí trên CSDL thật: $\text{effective\_paid} + \text{effective\_outstanding} = \text{net\_amount}$.<br>• $0 \le \text{credit\_covered} \le \text{net} - \text{cash}$; tổng $\text{credit\_covered} \le \sum \text{credit\_applied}$.<br>• Bảo toàn thứ tự FIFO: kỳ sau không nhận credit khi kỳ cũ còn dư nợ.<br>• `PAID` luôn có `overdue_days = 0`; `today > due_date` luôn ra `OVERDUE`. |
| **3. Miễn giảm & Tỷ lệ thu kỳ** (`US-15`, `US-17`, `US-21`) | `ExemptionCreate`, `compute_period_collection_stats` | `2` | `240` | `0` | • Miễn giảm theo `%` hay `AMOUNT` luôn thỏa $0 \le \text{discount} \le \text{gross}$ và $\text{discount} + \text{net} = \text{gross}$.<br>• $0.0\% \le \text{collection\_rate\_pct} \le 100.0\%$ với mọi tổ hợp nợ/trả/credit.<br>• Phân hoạch đúng số hộ: `paid + partial + unpaid == số hóa đơn kỳ`. |
| **4. Tiền tệ VNĐ & Phân trang** (`schemas/common.py`) | `round_vnd`, `validate_positive_vnd`, `PageMeta` | `4` | `900` | `0` | • $|\text{round\_vnd}(x) - x| \le 0.5$, đối xứng lẻ $\text{round\_vnd}(-x) = -\text{round\_vnd}(x)$, lũy đẳng và đơn điệu.<br>• Chấp nhận mọi số nguyên dương & chuỗi số nguyên dương; bác bỏ số $\le 0$, `bool`, `float`.<br>• Chính xác công thức trần: $(\text{total\_pages}-1)\cdot s < \text{total} \le \text{total\_pages}\cdot s$. |
| **5. Chuẩn hóa & Biên 14 tuổi D-08** (`validators.py`) | `normalize_vietnamese_text`, `canonical_plate`, `calculate_age`, `validate_d08_cccd`, `normalize_cccd_or_raise` | `5` | `1.050` | `0` | • Lũy đẳng $f(f(x)) = f(x)$, sạch dấu tiếng Việt & `đ/Đ`, bất biến hoa/thường.<br>• Biển số chuẩn hóa lũy đẳng, viết hoa, không còn khoảng trắng/`-`/`.`.<br>• `calculate_age` không âm, đơn điệu nghịch theo ngày sinh.<br>• Biên tuổi `14`: `age >= 14` thiếu CCCD luôn trả `400`; `age < 14` yêu cầu `no_cccd_reason`; mọi CCCD sai độ dài (`<9` hoặc `>12`) hoặc có chữ đều trả `400`. |
| **Tổng cộng** | — | **`17`** | **`3.140`** | **`0`** | **100% bất biến giữ vững trên cả SQLite và PostgreSQL 18** |

---

### 5. So sánh Độ phủ Mã nguồn Trước → Sau ($C_0$, $C_1$ trên PostgreSQL 18)

Số liệu đo bằng `pytest-cov` (`--cov=app --cov-branch`) và hợp nhất qua `coverage combine` trên dữ liệu chạy thực tế với PostgreSQL 18 (`9.292` câu lệnh, `2.646` nhánh trên `78` tệp trong `backend/app/`):

#### 5.1. Tổng hợp toàn Backend

| Chỉ tiêu | Baseline (Trước) | Sau Hộp trắng & Bất biến | Tăng trưởng ($\Delta$) |
| :--- | :---: | :---: | :---: |
| **Câu lệnh đã phủ / Tổng câu lệnh ($C_0$)** | `8.364 / 9.270` (`90.23%`) | **`8.802 / 9.292` (`94.73%`)** | **`+4.50 pp`** (`+438` câu lệnh) |
| **Nhánh đã phủ / Tổng nhánh ($C_1$)** | `1.973 / 2.642` (`74.68%`) | **`2.207 / 2.646` (`83.41%`)** | **`+8.73 pp`** (`+234` nhánh) |
| **Độ phủ tổng hợp (`coverage.py`)** | `86.78%` | **`92.22%`** | **`+5.44 pp`** |

#### 5.2. Chi tiết trên `11` module trọng điểm & `2` module hưởng lợi thêm

| STT | Module (`backend/app/...`) | $C_0$ Trước → Sau ($\Delta$) | $C_1$ Trước → Sau ($\Delta$) | Nhánh chưa phủ còn lại |
| :-: | :--- | :---: | :---: | :---: |
| `1` | [services/backup_service.py](../../../backend/app/services/backup_service.py) | `31.6%` → **`97.5%`** (`+65.8 pp`) | `13.2%` → **`86.8%`** (`+73.5 pp`) | `9 / 68` |
| `2` | [routers/system.py](../../../backend/app/routers/system.py) | `69.6%` → **`100.0%`** (`+30.4 pp`) | `33.3%` → **`87.5%`** (`+54.2 pp`) | `3 / 24` |
| `3` | [services/revenue_report.py](../../../backend/app/services/revenue_report.py) | `71.7%` → **`98.9%`** (`+27.2 pp`) | `53.0%` → **`92.5%`** (`+39.6 pp`) | `10 / 134` |
| `4` | [routers/utilities.py](../../../backend/app/routers/utilities.py) | `83.5%` → **`93.1%`** (`+9.6 pp`) | `68.2%` → **`90.3%`** (`+22.1 pp`) | `15 / 154` |
| `5` | [services/import_service.py](../../../backend/app/services/import_service.py) | `86.6%` → **`98.7%`** (`+12.1 pp`) | `75.0%` → **`95.0%`** (`+20.0 pp`) | `8 / 160` |
| `6` | [services/donation_settlement.py](../../../backend/app/services/donation_settlement.py) | `88.7%` → **`100.0%`** (`+11.3 pp`) | `70.8%` → **`100.0%`** (`+29.2 pp`) | `0 / 24` |
| `7` | [services/utility_service.py](../../../backend/app/services/utility_service.py) | `93.8%` → **`100.0%`** (`+6.2 pp`) | `88.5%` → **`100.0%`** (`+11.5 pp`) | `0 / 26` |
| `8` | [services/validators.py](../../../backend/app/services/validators.py) | `97.0%` → **`100.0%`** (`+3.0 pp`) | `92.9%` → **`100.0%`** (`+7.1 pp`) | `0 / 28` |
| `9` | [schemas/common.py](../../../backend/app/schemas/common.py) | `75.0%` → **`100.0%`** (`+25.0 pp`) | `45.5%` → **`95.8%`** (`+50.4 pp`) | `1 / 24` |
| `10` | [schemas/system.py](../../../backend/app/schemas/system.py) | `79.7%` → **`100.0%`** (`+20.3 pp`) | `0.0%` → **`100.0%`** (`+100.0 pp`) | `0 / 8` |
| `11` | [schemas/household.py](../../../backend/app/schemas/household.py) | `86.3%` → **`97.3%`** (`+10.9 pp`) | `40.9%` → **`77.3%`** (`+36.4 pp`) | `10 / 44` |
| `12` | [services/credit_allocation.py](../../../backend/app/services/credit_allocation.py) *(hưởng lợi từ Hypothesis)* | `98.8%` → **`98.8%`** | `93.3%` → **`96.7%`** (`+3.3 pp`) | `1 / 30` |
| `13` | [main.py](../../../backend/app/main.py) *(sau sửa BUG_BE_ALL_NUMERIC_OVERFLOW_500_03/04/05)* | `82.5%` → **`82.5%`** | `75.0%` → **`80.0%`** (`+5.0 pp`) | `2 / 10` |

> **Ghi chú về các nhánh còn lại ngoài phạm vi Hộp trắng:** `439` nhánh chưa phủ còn lại tập trung chủ yếu vào các luồng nghiệp vụ mỏng về đặc tả hộp đen (phân vùng tương đương, biên, bảng quyết định trên `fee_types.py`, `households.py`, `portal.py`, `temporary_stays.py`, `donations.py`) và nhánh đồng thời/đa tiến trình — sẽ tiếp tục được khai thác ở giai đoạn **Kiểm thử Hộp đen** và **Kiểm thử Hệ thống (Product IPC)**.

---

## Danh sách chỉnh sửa

| Phiên bản | Ngày | Người thực hiện | Nội dung thay đổi |
| :---: | :---: | :--- | :--- |
| `v1.0` | `2026-12-18` | QA Agent | Ban hành báo cáo Kiểm thử Hộp trắng, phân tích `radon cc` (`484` hàm), `4` đồ thị CFG kèm bảng đường đi cơ sở Basis Path, kết quả `17` bất biến `Hypothesis` (`3.140` mẫu) và bảng so sánh độ phủ $C_0/C_1$ Trước → Sau trên PostgreSQL 18. |
