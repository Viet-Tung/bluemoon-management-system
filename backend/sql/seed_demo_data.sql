-- BlueMoon | Chạy trực tiếp sau database/01_schema.sql trên CSDL demo trống.
-- 5 tòa × 20 căn, mỗi tòa có 19 hộ và 1 căn chưa có người ở.
-- Mật khẩu demo: BlueMoon@2026 (admin_bqt, ketoan_01, thuquy_01, cudan_a0301...)
BEGIN;

-- 1. Nhân viên và bảng giá
INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT
    'admin_bqt',
    '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
    'Nguyễn Văn Quản Trị',
    'admin@bluemoon.local',
    '0901234567',
    r.id,
    NULL,
    true,
    false
FROM roles r WHERE r.code = 'ADMIN'
ON CONFLICT (lower(username)) DO NOTHING;

INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT
    'ketoan_01',
    '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
    'Trần Thị Thu Trang',
    'ketoan@bluemoon.local',
    '0912345678',
    r.id,
    NULL,
    true,
    false
FROM roles r WHERE r.code = 'ACCOUNTANT'
ON CONFLICT (lower(username)) DO NOTHING;

INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT
    'thuquy_01',
    '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
    'Lê Hoàng Nam',
    'thuquy@bluemoon.local',
    '0923456789',
    r.id,
    NULL,
    true,
    false
FROM roles r WHERE r.code = 'TREASURER'
ON CONFLICT (lower(username)) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_QUAN_LY', 'Phí quản lý vận hành chung cư', 'MANAGEMENT', 'PER_M2', 'm2', NULL, false, 'MONTHLY', 15, 'ACTIVE', 'Phí quản lý tính theo m2 diện tích căn hộ', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt'
ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_GUI_XEMAY', 'Phí gửi xe máy', 'PARKING', 'PER_VEHICLE', 'xe', 'MOTORBIKE', false, 'MONTHLY', 15, 'ACTIVE', 'Phí trông giữ xe máy theo tháng', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt'
ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_VE_SINH', 'Phí vệ sinh môi trường', 'OTHER', 'PER_HOUSEHOLD', 'hộ', NULL, false, 'MONTHLY', 15, 'ACTIVE', 'Phí thu gom rác sinh hoạt cố định theo hộ', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt'
ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 7000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u
WHERE ft.code = 'PHI_QUAN_LY' AND lower(u.username) = 'admin_bqt'
  AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 70000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u
WHERE ft.code = 'PHI_GUI_XEMAY' AND lower(u.username) = 'admin_bqt'
  AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 30000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u
WHERE ft.code = 'PHI_VE_SINH' AND lower(u.username) = 'admin_bqt'
  AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);
INSERT INTO service_providers (name, service_type, contact, is_active)
SELECT 'EVN Hà Nội', 'ELECTRIC', '19001288', true
WHERE NOT EXISTS (SELECT 1 FROM service_providers WHERE name = 'EVN Hà Nội');

INSERT INTO service_providers (name, service_type, contact, is_active)
SELECT 'Nước sạch Viwaco', 'WATER', '19002929', true
WHERE NOT EXISTS (SELECT 1 FROM service_providers WHERE name = 'Nước sạch Viwaco');

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, provider_id, cycle, due_day, status, description, created_by)
SELECT 'TIEN_DIEN', 'Tiền điện sinh hoạt', 'UTILITY', 'METERED', 'kWh', NULL, true, sp.id, 'MONTHLY', 15, 'ACTIVE', 'Thu hộ tiền điện theo chỉ số công tơ', u.id
FROM users u, service_providers sp
WHERE lower(u.username) = 'admin_bqt' AND sp.name = 'EVN Hà Nội'
ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, provider_id, cycle, due_day, status, description, created_by)
SELECT 'TIEN_NUOC', 'Tiền nước sinh hoạt', 'UTILITY', 'METERED', 'm3', NULL, true, sp.id, 'MONTHLY', 15, 'ACTIVE', 'Thu hộ tiền nước theo đồng hồ nước', u.id
FROM users u, service_providers sp
WHERE lower(u.username) = 'admin_bqt' AND sp.name = 'Nước sạch Viwaco'
ON CONFLICT (code) DO NOTHING;

-- TIEN_DIEN: 3.000 đ/kWh
INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 3000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u
WHERE ft.code = 'TIEN_DIEN' AND lower(u.username) = 'admin_bqt'
  AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id);

-- TIEN_NUOC: 15.000 đ/m3
INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 15000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u
WHERE ft.code = 'TIEN_NUOC' AND lower(u.username) = 'admin_bqt'
  AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id);

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_GUI_OTO', 'Phí gửi ô tô', 'PARKING', 'PER_VEHICLE', 'xe', 'CAR', false, 'MONTHLY', 15, 'ACTIVE', 'Phí trông giữ ô tô theo tháng', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt' ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_GUI_XEDAP', 'Phí gửi xe đạp', 'PARKING', 'PER_VEHICLE', 'xe', 'BICYCLE', false, 'MONTHLY', 15, 'ACTIVE', 'Phí trông giữ xe đạp theo tháng', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt' ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type, is_pass_through, cycle, due_day, status, description, created_by)
SELECT 'PHI_DICH_VU', 'Phí dịch vụ chung', 'OTHER', 'PER_HOUSEHOLD', 'hộ', NULL, false, 'MONTHLY', 15, 'ACTIVE', 'Phí dịch vụ tiện ích chung (thang máy, bảo vệ, cảnh quan)', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt' ON CONFLICT (code) DO NOTHING;

-- Đơn giá bổ sung
INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 1200000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u WHERE ft.code = 'PHI_GUI_OTO' AND lower(u.username) = 'admin_bqt'
AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 20000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u WHERE ft.code = 'PHI_GUI_XEDAP' AND lower(u.username) = 'admin_bqt'
AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, 150000.00, DATE '2026-01-01', NULL, u.id
FROM fee_types ft, users u WHERE ft.code = 'PHI_DICH_VU' AND lower(u.username) = 'admin_bqt'
AND NOT EXISTS (SELECT 1 FROM fee_rates fr WHERE fr.fee_type_id = ft.id AND fr.effective_to IS NULL);

-- 2. Căn hộ, hộ gia đình và cư trú. Mỗi tầng có 2 căn trong bộ mẫu.
CREATE TEMP TABLE demo_units ON COMMIT DROP AS
SELECT n, code, floor_no, 'H-' || code || '-01' AS hh_code,
       '098600' || lpad(n::text, 4, '0') AS phone,
       lower(code) || '@bluemoon.local' AS email,
       DATE '2025-01-01' + n * 3 AS moved_in
FROM (
    SELECT i + 1 AS n, 3 + (i % 20) / 2 AS floor_no,
           chr(65 + i / 20) || lpad((3 + (i % 20) / 2)::text, 2, '0') || '0' || (1 + i % 2) AS code
    FROM generate_series(0, 99) AS series(i)
) units;

INSERT INTO apartments (code, floor, area_m2, status, note)
SELECT code, floor_no, 52 + n * 13 % 49, CASE WHEN n = 100 THEN 'INACTIVE' ELSE 'ACTIVE' END, 'Căn hộ tầng ' || floor_no
FROM demo_units
ON CONFLICT (code) DO NOTHING;

INSERT INTO households (household_code, status, contact_phone, contact_email)
SELECT hh_code, 'ACTIVE', phone, email FROM demo_units WHERE n % 20 <> 0
ON CONFLICT (household_code) DO NOTHING;

INSERT INTO apartment_occupancies (apartment_id, household_id, start_date)
SELECT a.id, h.id, d.moved_in
FROM demo_units d
JOIN apartments a ON a.code = d.code
JOIN households h ON h.household_code = d.hh_code
WHERE NOT EXISTS (
    SELECT 1 FROM apartment_occupancies o
    WHERE o.apartment_id = a.id OR o.household_id = h.id
);

CREATE TEMP TABLE demo_families ON COMMIT DROP AS
SELECT d.*, h.id AS hh_id, a.id AS apt_id, a.area_m2,
       (ARRAY['Nguyễn','Trần','Phạm','Lê','Vũ','Đỗ','Hoàng'])[1 + n % 7] AS surname
FROM demo_units d
JOIN households h ON h.household_code = d.hh_code
JOIN apartments a ON a.code = d.code
JOIN apartment_occupancies o ON o.household_id = h.id AND o.apartment_id = a.id
WHERE o.end_date IS NULL;

-- Mỗi hộ có 1–4 người. Mã định danh giả cố định theo hộ và thứ tự thành viên.
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone,
                       email, relationship_to_head, is_head, residence_status)
SELECT hh_id, CASE member
           WHEN 1 THEN surname || ' ' || (ARRAY['Minh Anh','Đức Hải','Quang Huy','Tuấn Kiệt','Gia Bảo','Hoàng Sơn'])[1+n%6]
           WHEN 2 THEN (ARRAY['Lê Thu Hà','Vũ Mai Lan','Trần Kim Anh','Phạm Ngọc Linh','Đỗ Thảo Vy'])[1+n%5]
           WHEN 3 THEN surname || ' Ngọc ' || (ARRAY['Hân','Mai','Trâm'])[1+n%3]
           ELSE surname || ' Minh ' || (ARRAY['Khang','Quân','Đạt'])[1+n%3]
       END,
       (ARRAY[DATE '1978-01-01', DATE '1980-01-01', DATE '2013-01-01', DATE '2018-01-01'])[member]
           + n * 53 % 1800,
       CASE WHEN member IN (2,3) THEN 'NU' ELSE 'NAM' END,
       '079' || lpad((10*n + member)::text, 9, '0'),
       CASE WHEN member = 1 THEN d.phone END, CASE WHEN member = 1 THEN d.email END,
       (ARRAY['Chủ hộ','Vợ','Con','Con'])[member], member = 1, 'THUONG_TRU'
FROM demo_families d
CROSS JOIN LATERAL generate_series(1, 1 + n % 4) AS members(member)
ON CONFLICT DO NOTHING;

INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT 'cudan_' || lower(d.code), '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
       r.full_name, d.email, d.phone, roles.id, d.hh_id, true, false
FROM demo_families d
JOIN residents r ON r.household_id = d.hh_id AND r.is_head AND NOT r.is_deleted
JOIN roles ON roles.code = 'RESIDENT'
ON CONFLICT DO NOTHING;

INSERT INTO vehicles (household_id, plate_number, vehicle_type, brand, color, status, registered_date)
SELECT hh_id, prefix || (60000 + n), kind, model, color, 'ACTIVE', moved_in
FROM demo_families
CROSS JOIN (VALUES ('29K1-', 'MOTORBIKE', 'Honda Vision', 'Đỏ'),
                   ('30K-', 'CAR', 'Toyota Vios', 'Trắng'),
                   ('XD-', 'BICYCLE', 'Giant', 'Xanh')) v(prefix, kind, model, color)
WHERE kind = 'MOTORBIKE' OR (kind = 'CAR' AND n % 3 = 0) OR (kind = 'BICYCLE' AND n % 5 = 0)
ON CONFLICT DO NOTHING;


-- 3. Tạm trú, tạm vắng và miễn giảm
INSERT INTO temporary_residences (household_id, apartment_id, full_name, date_of_birth, gender,
                                  cccd, phone, permanent_address, start_date, end_date, status, created_by)
SELECT hh_id, apt_id, surname || ' Thu Hương', DATE '1994-01-01' + n, 'NU',
       '034195' || (100000+n), '0987' || (100000+n), 'Hải Phòng',
       DATE '2026-10-01', DATE '2026-12-31', 'ACTIVE', u.id
FROM demo_families d JOIN users u ON lower(u.username) = 'admin_bqt'
WHERE n % 9 = 0 AND NOT EXISTS (
    SELECT 1 FROM temporary_residences t WHERE t.cccd = '034195' || (100000+n)
);

INSERT INTO temporary_absences (resident_id, start_date, end_date, destination, reason, status, created_by)
SELECT r.id, DATE '2026-11-01', DATE '2026-12-31', 'Đà Nẵng', 'Đi công tác', 'ACTIVE', u.id
FROM demo_families d JOIN residents r ON r.household_id = d.hh_id AND r.is_head AND NOT r.is_deleted
JOIN users u ON lower(u.username) = 'admin_bqt'
WHERE n % 11 = 0 AND NOT EXISTS (
    SELECT 1 FROM temporary_absences t WHERE t.resident_id = r.id AND t.start_date = DATE '2026-11-01'
);

INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason,
                            decision_no, approved_by, valid_from, valid_to, status)
SELECT hh_id, ft.id, 'PERCENT', 50, 'Hỗ trợ phí quản lý', 'QD-2026-' || n,
       u.id, DATE '2026-01-01', DATE '2026-12-31', 'ACTIVE'
FROM demo_families d JOIN fee_types ft ON ft.code = 'PHI_QUAN_LY'
JOIN users u ON lower(u.username) = 'admin_bqt'
WHERE n % 7 = 0 AND NOT EXISTS (
    SELECT 1 FROM fee_exemptions e WHERE e.household_id = d.hh_id AND e.fee_type_id = ft.id
);

-- 4. Kỳ thu tháng 10 và dự thảo tháng 11
INSERT INTO billing_periods (period_month, name, due_date, status, generated_at, created_by)
SELECT DATE '2026-10-01', 'Kỳ thu phí tháng 10/2026', DATE '2026-10-20', 'OPEN',
       TIMESTAMPTZ '2026-10-02 09:00:00+07', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (period_month) DO NOTHING;

INSERT INTO billing_periods (period_month, name, due_date, status, created_by)
SELECT DATE '2026-11-01', 'Kỳ thu phí tháng 11/2026', DATE '2026-11-20', 'DRAFT', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (period_month) DO NOTHING;

-- 5. Chỉ số và giấy báo tháng 10/2026 theo đơn giá có hiệu lực.
INSERT INTO utility_readings (household_id, fee_type_id, billing_period_id, previous_index,
                              current_index, unit_price, amount, recorded_by)
SELECT hh_id, ft.id, bp.id, prev, prev + usage_qty, fr.unit_price, usage_qty * fr.unit_price, u.id
FROM demo_families d
CROSS JOIN LATERAL (VALUES ('TIEN_DIEN', 500+n*17, 80+n*23%270),
                           ('TIEN_NUOC', 100+n*3, 5+n*7%19)) t(fee_code, prev, usage_qty)
JOIN fee_types ft ON ft.code = t.fee_code
JOIN billing_periods bp ON bp.period_month = DATE '2026-10-01'
JOIN fee_rates fr ON fr.fee_type_id = ft.id AND fr.effective_from <= bp.period_month
                 AND (fr.effective_to IS NULL OR fr.effective_to >= bp.period_month)
JOIN users u ON lower(u.username) = 'ketoan_01'
ON CONFLICT DO NOTHING;

-- Tính tổng từ chi tiết. Chỉ tạo chi tiết và biên lai cho giấy báo vừa thêm.
CREATE TEMP TABLE demo_lines ON COMMIT DROP AS
SELECT d.hh_id, bp.id AS period_id, ft.id AS fee_id, ft.name, q.qty, fr.unit_price,
       q.qty * fr.unit_price AS amount,
       q.qty * fr.unit_price * coalesce(e.discount_value, 0) / 100 AS discount
FROM demo_families d
JOIN billing_periods bp ON bp.period_month = DATE '2026-10-01'
CROSS JOIN LATERAL (
    SELECT 'PHI_QUAN_LY' AS code, d.area_m2 AS qty
    UNION ALL SELECT 'PHI_DICH_VU', 1
    UNION ALL SELECT 'PHI_VE_SINH', 1
    UNION ALL
    SELECT f.code, count(*) FROM vehicles v JOIN fee_types f ON f.vehicle_type = v.vehicle_type
    WHERE v.household_id = d.hh_id AND v.status = 'ACTIVE' AND f.fee_group = 'PARKING'
    GROUP BY f.code
    UNION ALL
    SELECT f.code, ur.current_index - ur.previous_index
    FROM utility_readings ur JOIN fee_types f ON f.id = ur.fee_type_id
    WHERE ur.household_id = d.hh_id AND ur.billing_period_id = bp.id
) q
JOIN fee_types ft ON ft.code = q.code
JOIN fee_rates fr ON fr.fee_type_id = ft.id AND fr.effective_from <= bp.period_month
                 AND (fr.effective_to IS NULL OR fr.effective_to >= bp.period_month)
LEFT JOIN fee_exemptions e ON e.household_id = d.hh_id AND e.fee_type_id = ft.id
    AND e.status = 'ACTIVE' AND e.discount_type = 'PERCENT'
    AND bp.period_month BETWEEN e.valid_from AND coalesce(e.valid_to, 'infinity'::date);

CREATE TEMP TABLE demo_invoices ON COMMIT DROP AS
WITH added AS (
    INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount,
                          discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
    SELECT period_id, d.hh_id, apt_id, area_m2, sum(amount), sum(discount), 0, 0, sum(amount - discount),
           CASE WHEN n % 2 = 0 THEN sum(amount - discount) WHEN n % 3 = 0 THEN sum(amount - discount) / 2 ELSE 0 END,
           CASE WHEN n % 2 = 0 THEN 'PAID' WHEN n % 3 = 0 THEN 'PARTIAL' ELSE 'UNPAID' END
    FROM demo_families d JOIN demo_lines l USING (hh_id)
    GROUP BY period_id, d.hh_id, apt_id, area_m2, n
    ON CONFLICT (billing_period_id, household_id) DO NOTHING
    RETURNING id, household_id, paid_amount, status
)
SELECT * FROM added;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount,
                           discount_amount, net_amount, paid_amount, description)
SELECT i.id, fee_id, qty, unit_price, amount, discount, amount - discount,
       CASE WHEN i.status = 'PAID' THEN amount - discount WHEN i.status = 'PARTIAL' THEN (amount - discount) / 2 ELSE 0 END, l.name
FROM demo_invoices i JOIN demo_lines l ON l.hh_id = i.household_id;

WITH receipts AS (
    INSERT INTO payments (household_id, paid_at, amount, allocated_amount, credit_amount, method, collected_by, status)
    SELECT i.household_id, TIMESTAMPTZ '2026-10-12 09:00:00+07', paid_amount, paid_amount, 0, 'CASH', u.id, 'VALID'
    FROM demo_invoices i JOIN users u ON lower(u.username) = 'thuquy_01'
    WHERE paid_amount > 0
    RETURNING id, household_id
)
INSERT INTO payment_allocations (payment_id, invoice_item_id, amount)
SELECT p.id, item.id, item.paid_amount
FROM receipts p JOIN demo_invoices i USING (household_id)
JOIN invoice_items item ON item.invoice_id = i.id;

-- 6. Quyên góp
INSERT INTO donation_campaigns (code, name, description, start_date, end_date, status, created_by)
SELECT 'QUY_VI_NGUOI_NGHEO_2026', 'Quỹ Vì người nghèo năm 2026',
       'Đợt vận động quyên góp Quỹ Vì người nghèo do UBMTTQ Phường phát động, từ 01/10 đến 31/12/2026.',
       DATE '2026-10-01', DATE '2026-12-31', 'ACTIVE', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt'
ON CONFLICT (code) DO NOTHING;

INSERT INTO donation_campaigns (code, name, description, start_date, end_date, status, created_by)
SELECT 'QUY_KHUYEN_HOC_2026', 'Quỹ Khuyến học năm 2026',
       'Quỹ khuyến học nhằm hỗ trợ học sinh có hoàn cảnh khó khăn trong chung cư.',
       DATE '2026-09-01', DATE '2026-11-30', 'ACTIVE', u.id
FROM users u WHERE lower(u.username) = 'admin_bqt'
ON CONFLICT (code) DO NOTHING;

INSERT INTO donations (campaign_id, household_id, amount, donated_at, method, collected_by, status)
SELECT c.id, d.hh_id, 50000 * (1 + n % 5), TIMESTAMPTZ '2026-10-15 10:00:00+07', 'CASH', u.id, 'VALID'
FROM demo_families d
JOIN donation_campaigns c ON c.code = CASE WHEN n % 2 = 0 THEN 'QUY_VI_NGUOI_NGHEO_2026' ELSE 'QUY_KHUYEN_HOC_2026' END
JOIN users u ON lower(u.username) = 'thuquy_01'
WHERE n % 3 = 0 AND NOT EXISTS (
    SELECT 1 FROM donations dn WHERE dn.household_id = d.hh_id AND dn.campaign_id = c.id
);

-- =====================================================================
-- 7. NHẬT KÝ KIỂM TOÁN MẪU (audit_logs)
-- =====================================================================
INSERT INTO audit_logs (user_id, action, entity_type, entity_id, old_value, new_value, reason, ip_address, created_at)
SELECT u.id, action_text, entity, eid, old_val::jsonb, new_val::jsonb, reason_text, '192.168.1.100'::inet, ts::timestamptz
FROM (VALUES
    ('admin_bqt',  'LOGIN',              'User',      NULL, NULL, '{"username":"admin_bqt"}', NULL,                     '2026-10-01 08:00:00+07'),
    ('ketoan_01',  'LOGIN',              'User',      NULL, NULL, '{"username":"ketoan_01"}', NULL,                     '2026-10-02 08:30:00+07'),
    ('ketoan_01',  'CREATE_BILLING',     'BillingPeriod', NULL, NULL, '{"period":"2026-10-01","status":"OPEN"}', 'Tạo kỳ thu tháng 10/2026', '2026-10-02 09:00:00+07'),
    ('thuquy_01',  'LOGIN',              'User',      NULL, NULL, '{"username":"thuquy_01"}', NULL,                     '2026-10-15 10:00:00+07')
) AS t(uname, action_text, entity, eid, old_val, new_val, reason_text, ts)
JOIN users u ON lower(u.username) = t.uname
WHERE NOT EXISTS (
    SELECT 1 FROM audit_logs l
    WHERE l.user_id = u.id AND l.action = t.action_text AND l.created_at = t.ts::timestamptz
);

-- =====================================================================
-- 8. LỊCH SỬ SAO LƯU MẪU (backup_jobs)
-- =====================================================================
INSERT INTO backup_jobs (status, requested_by, requested_at, finished_at, size_bytes, file_path)
SELECT * FROM (VALUES
    ('SUCCEEDED', NULL::bigint, TIMESTAMPTZ '2026-10-01 02:00:00+07', TIMESTAMPTZ '2026-10-01 02:03:15+07', 52428800, '/backups/bluemoon_20261001_020000.sql.gz'),
    ('SUCCEEDED', NULL::bigint, TIMESTAMPTZ '2026-10-15 02:00:00+07', TIMESTAMPTZ '2026-10-15 02:04:22+07', 55574528, '/backups/bluemoon_20261015_020000.sql.gz'),
    ('SUCCEEDED', NULL::bigint, TIMESTAMPTZ '2026-11-01 02:00:00+07', TIMESTAMPTZ '2026-11-01 02:03:50+07', 58720256, '/backups/bluemoon_20261101_020000.sql.gz'),
    ('SUCCEEDED', NULL::bigint, TIMESTAMPTZ '2026-11-15 02:00:00+07', TIMESTAMPTZ '2026-11-15 02:05:10+07', 61865984, '/backups/bluemoon_20261115_020000.sql.gz')
) AS b(status, requested_by, requested_at, finished_at, size_bytes, file_path)
WHERE NOT EXISTS (SELECT 1 FROM backup_jobs j WHERE j.file_path = b.file_path);

-- =====================================================================
COMMIT;
