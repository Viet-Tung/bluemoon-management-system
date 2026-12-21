-- =====================================================================
-- DỮ LIỆU MẪU DEMO - Hệ thống Quản lý Chung cư BlueMoon
-- Chạy trực tiếp sau database/01_schema.sql trên DB demo, không cần seed Sprint.
-- Mật khẩu tất cả tài khoản: BlueMoon@2026
-- Quy mô: 100 căn hộ (20 căn mỗi tòa A–E), 94 hộ gia đình.
-- 24 căn có kịch bản riêng + 76 căn sinh tại mục 4b.
-- =====================================================================

BEGIN;

-- Bộ cũ đã phát hành biên lai không có khóa. Không tạo lại giao dịch
-- hoặc sửa lịch sử để ép khớp đơn giá mới.
DO $$
BEGIN
    IF EXISTS (
        SELECT FROM payments p JOIN households h ON h.id = p.household_id
        WHERE p.idempotency_key IS NULL AND (h.household_code, p.paid_at) IN (
            ('H-B1402-01', TIMESTAMPTZ '2026-10-15 10:30:00+07'),
            ('H-C0401-01', TIMESTAMPTZ '2026-10-18 14:00:00+07')
        )
    ) THEN
        RAISE EXCEPTION 'Đã có biên lai demo phiên bản cũ. Hãy nạp bộ mẫu mới vào DB demo riêng.';
    END IF;
END $$;

-- =====================================================================
-- 1. CĂN HỘ CÓ KỊCH BẢN RIÊNG (24 căn, 5 tòa A-E, tầng 3-20)
-- =====================================================================
INSERT INTO apartments (code, address, floor, area_m2, status, note) VALUES
    ('B1204', 'Căn B1204, Chung cư BlueMoon', 12, 85.50, 'ACTIVE', 'Căn góc ban công Đông Nam - Hộ 1 đang ở'),
    ('A0502', 'Căn A0502, Chung cư BlueMoon',  5, 72.00, 'ACTIVE', 'Căn 2 phòng ngủ - Hộ 2 đang ở'),
    ('C0901', 'Căn C0901, Chung cư BlueMoon',  9, 64.25, 'ACTIVE', 'Căn hộ trống phục vụ test tạo hộ / chuyển nhượng'),
    ('D1508', 'Căn D1508, Chung cư BlueMoon', 15, 98.00, 'ACTIVE', 'Căn 3 phòng ngủ tầng 15 - Phục vụ test Sprint 2'),
    ('A0301', 'Căn A0301, Chung cư BlueMoon',  3, 55.00, 'ACTIVE', 'Căn studio 1 phòng ngủ tầng 3'),
    ('A0702', 'Căn A0702, Chung cư BlueMoon',  7, 68.50, 'ACTIVE', 'Căn 2PN hướng Đông'),
    ('A1001', 'Căn A1001, Chung cư BlueMoon', 10, 72.00, 'ACTIVE', 'Căn 2PN ban công rộng'),
    ('A1503', 'Căn A1503, Chung cư BlueMoon', 15, 85.00, 'ACTIVE', 'Căn 3PN hướng Nam'),
    ('B0301', 'Căn B0301, Chung cư BlueMoon',  3, 45.00, 'ACTIVE', 'Căn studio nhỏ tầng 3'),
    ('B0602', 'Căn B0602, Chung cư BlueMoon',  6, 62.00, 'ACTIVE', 'Căn 2PN tầng 6'),
    ('B1101', 'Căn B1101, Chung cư BlueMoon', 11, 78.50, 'ACTIVE', 'Căn 2PN + 1 phòng làm việc'),
    ('B1402', 'Căn B1402, Chung cư BlueMoon', 14, 92.00, 'ACTIVE', 'Căn 3PN penthouse nhỏ'),
    ('C0401', 'Căn C0401, Chung cư BlueMoon',  4, 50.00, 'ACTIVE', 'Căn 1PN tầng 4'),
    ('C0803', 'Căn C0803, Chung cư BlueMoon',  8, 75.00, 'ACTIVE', 'Căn 2PN + 1 tiện ích'),
    ('C1201', 'Căn C1201, Chung cư BlueMoon', 12, 110.00, 'ACTIVE', 'Căn duplex tầng 12'),
    ('C1601', 'Căn C1601, Chung cư BlueMoon', 16, 65.00, 'ACTIVE', 'Căn 2PN view hồ'),
    ('D0501', 'Căn D0501, Chung cư BlueMoon',  5, 58.00, 'ACTIVE', 'Căn 1PN + 1 phòng ngủ nhỏ'),
    ('D0802', 'Căn D0802, Chung cư BlueMoon',  8, 82.00, 'ACTIVE', 'Căn 3PN tầng 8'),
    ('D1201', 'Căn D1201, Chung cư BlueMoon', 12, 95.00, 'ACTIVE', 'Căn 3PN ban công kép'),
    ('E0301', 'Căn E0301, Chung cư BlueMoon',  3, 48.00, 'ACTIVE', 'Căn studio tầng 3 tòa E'),
    ('E0602', 'Căn E0602, Chung cư BlueMoon',  6, 70.00, 'ACTIVE', 'Căn 2PN tầng 6 tòa E'),
    ('E1001', 'Căn E1001, Chung cư BlueMoon', 10, 88.00, 'ACTIVE', 'Căn 3PN tầng 10 tòa E'),
    ('E1501', 'Căn E1501, Chung cư BlueMoon', 15, 120.00, 'ACTIVE', 'Căn penthouse tầng 15 tòa E'),
    ('E2001', 'Căn E2001, Chung cư BlueMoon', 20, 150.00, 'INACTIVE', 'Căn penthouse VIP - đang sửa chữa')
ON CONFLICT (code) DO NOTHING;

-- =====================================================================
-- 2. HỘ GIA ĐÌNH (18 hộ có kịch bản riêng)
-- =====================================================================
INSERT INTO households (household_code, status, contact_phone, contact_email, note) VALUES
    ('H-B1204-01', 'ACTIVE', '0934567890', 'tuan.b1204@bluemoon.local', 'Hộ gia đình mẫu căn B1204'),
    ('H-A0502-01', 'ACTIVE', '0945678901', 'bich.a0502@bluemoon.local', 'Hộ gia đình mẫu căn A0502'),
    ('H-D1508-01', 'ACTIVE', '0956789012', 'hung.d1508@bluemoon.local', 'Hộ gia đình mẫu căn D1508'),
    ('H-A0301-01', 'ACTIVE', '0971111001', 'hoa0301@bluemoon.local',   'Hộ gia đình căn A0301 - Studio'),
    ('H-A0702-01', 'ACTIVE', '0971111002', 'long0702@bluemoon.local',  'Hộ gia đình căn A0702'),
    ('H-A1001-01', 'ACTIVE', '0971111003', 'mai1001@bluemoon.local',   'Hộ gia đình căn A1001'),
    ('H-A1503-01', 'ACTIVE', '0971111004', 'duc1503@bluemoon.local',   'Hộ gia đình căn A1503 - 3PN'),
    ('H-B0301-01', 'ACTIVE', '0971111005', 'thao0301b@bluemoon.local', 'Hộ gia đình căn B0301'),
    ('H-B0602-01', 'ACTIVE', '0971111006', 'minh0602@bluemoon.local',  'Hộ gia đình căn B0602'),
    ('H-B1101-01', 'ACTIVE', '0971111007', 'ha1101@bluemoon.local',    'Hộ gia đình căn B1101'),
    ('H-B1402-01', 'ACTIVE', '0971111008', 'khoa1402@bluemoon.local',  'Hộ gia đình căn B1402 - penthouse'),
    ('H-C0401-01', 'ACTIVE', '0971111009', 'lan0401@bluemoon.local',   'Hộ gia đình căn C0401'),
    ('H-C0803-01', 'ACTIVE', '0971111010', 'hung0803@bluemoon.local',  'Hộ gia đình căn C0803'),
    ('H-C1201-01', 'ACTIVE', '0971111011', 'nam1201@bluemoon.local',   'Hộ gia đình căn C1201 - duplex'),
    ('H-D0501-01', 'ACTIVE', '0971111012', 'vy0501@bluemoon.local',    'Hộ gia đình căn D0501'),
    ('H-D0802-01', 'ACTIVE', '0971111013', 'son0802@bluemoon.local',   'Hộ gia đình căn D0802'),
    ('H-E0602-01', 'ACTIVE', '0971111014', 'thu0602e@bluemoon.local',  'Hộ gia đình căn E0602'),
    ('H-E1001-01', 'ACTIVE', '0971111015', 'quang1001@bluemoon.local', 'Hộ gia đình căn E1001')
ON CONFLICT (household_code) DO NOTHING;

-- =====================================================================
-- 3. GÁN CƯ TRÚ (apartment_occupancies)
-- =====================================================================
-- Chỉ cấp tài khoản và lập giấy báo cho các hộ thuộc bộ mẫu.
CREATE TEMP TABLE demo_units (
    apt_code text PRIMARY KEY, hh_code text UNIQUE, start_dt date, n integer
) ON COMMIT DROP;
INSERT INTO demo_units (apt_code, hh_code, start_dt) VALUES
    ('B1204', 'H-B1204-01', '2026-01-01'),
    ('A0502', 'H-A0502-01', '2026-01-01'),
    ('D1508', 'H-D1508-01', '2026-01-01'),
    ('A0301', 'H-A0301-01', '2025-06-01'),
    ('A0702', 'H-A0702-01', '2025-03-15'),
    ('A1001', 'H-A1001-01', '2025-01-01'),
    ('A1503', 'H-A1503-01', '2024-09-01'),
    ('B0301', 'H-B0301-01', '2025-07-01'),
    ('B0602', 'H-B0602-01', '2025-04-01'),
    ('B1101', 'H-B1101-01', '2024-12-15'),
    ('B1402', 'H-B1402-01', '2024-06-01'),
    ('C0401', 'H-C0401-01', '2025-08-01'),
    ('C0803', 'H-C0803-01', '2025-02-01'),
    ('C1201', 'H-C1201-01', '2024-10-01'),
    ('D0501', 'H-D0501-01', '2025-05-01'),
    ('D0802', 'H-D0802-01', '2025-01-15'),
    ('E0602', 'H-E0602-01', '2025-06-15'),
    ('E1001', 'H-E1001-01', '2024-11-01');
INSERT INTO apartment_occupancies (apartment_id, household_id, start_date, end_date)
SELECT a.id, h.id, t.start_dt, NULL
FROM demo_units t
JOIN apartments a ON a.code = t.apt_code
JOIN households h ON h.household_code = t.hh_code
WHERE NOT EXISTS (
    SELECT 1 FROM apartment_occupancies ao
    WHERE ao.household_id = h.id AND ao.end_date IS NULL
);

-- =====================================================================
-- 4. NHÂN KHẨU (45 người thuộc 18 hộ)
-- =====================================================================

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head)
SELECT h.id, t.full_name, t.dob, t.gender, t.cccd, t.phone, t.email, t.relation, t.is_head
FROM (VALUES
    ('H-B1204-01', 'Phạm Minh Tuấn', DATE '1988-04-12', 'NAM', '001088001204', '0934567890', 'tuan.b1204@bluemoon.local', 'Chủ hộ', true),
    ('H-A0502-01', 'Nguyễn Thị Bích', DATE '1990-08-20', 'NU', '001190000502', '0945678901', 'bich.a0502@bluemoon.local', 'Chủ hộ', true),
    ('H-B1204-01', 'Lê Thị Hương', DATE '1990-07-15', 'NU', '001190001205', '0934567891', 'huong.b1204@bluemoon.local', 'Vợ', false),
    ('H-B1204-01', 'Phạm Gia Bảo', DATE '2018-09-02', 'NAM', NULL, NULL, NULL, 'Con', false),
    ('H-A0502-01', 'Nguyễn Thảo Vy', DATE '2004-11-10', 'NU', '001304000503', '0945678902', NULL, 'Con', false),
    ('H-D1508-01', 'Đỗ Mạnh Hùng', DATE '1985-03-22', 'NAM', '001085001508', '0956789012', 'hung.d1508@bluemoon.local', 'Chủ hộ', true),
    ('H-D1508-01', 'Đỗ Minh Anh', DATE '2016-05-19', 'NU', NULL, NULL, NULL, 'Con', false)
) AS t(hh_code, full_name, dob, gender, cccd, phone, email, relation, is_head)
JOIN households h ON h.household_code = t.hh_code
WHERE NOT EXISTS (
    SELECT FROM residents r WHERE NOT r.is_deleted AND (
        r.cccd = t.cccd OR (t.cccd IS NULL AND r.household_id = h.id
            AND r.full_name = t.full_name AND r.date_of_birth = t.dob)
    )
);

-- H-A0301-01: Chị Hoa sống một mình (studio)
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Thị Hoa', '1995-03-20'::date, 'NU', '001195003001', '0971111001', 'hoa0301@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A0301-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001195003001' AND NOT r.is_deleted);

-- H-A0702-01: Vợ chồng Long + 1 con nhỏ
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Nguyễn Hoàng Long', '1988-11-05'::date, 'NAM', '001188007001', '0971111002', 'long0702@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A0702-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001188007001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Phạm Thị Lan Anh', '1990-05-12'::date, 'NU', '001190007002', '0971111022', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A0702-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001190007002' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Nguyễn Hoàng Minh', '2020-08-15'::date, 'NAM', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A0702-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Nguyễn Hoàng Minh' AND NOT r.is_deleted);

-- H-A1001-01: Chị Mai + mẹ già
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lê Thị Mai', '1985-12-10'::date, 'NU', '001185010001', '0971111003', 'mai1001@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001185010001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Nguyễn Thị Thanh', '1958-02-28'::date, 'NU', '001158010002', '0971111033', NULL, 'Mẹ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001158010002' AND NOT r.is_deleted);

-- H-A1503-01: Gia đình anh Đức - 4 người (vợ chồng + 2 con)
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Vũ Mạnh Đức', '1982-07-20'::date, 'NAM', '001182015001', '0971111004', 'duc1503@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1503-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001182015001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Thanh Hằng', '1984-04-15'::date, 'NU', '001184015002', '0971111044', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1503-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001184015002' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Vũ Thanh Tùng', '2010-09-01'::date, 'NAM', '001210015003', NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1503-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Vũ Thanh Tùng' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Vũ Phương Linh', '2015-11-22'::date, 'NU', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-A1503-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Vũ Phương Linh' AND NOT r.is_deleted);

-- H-B0301-01: Chị Thảo - người ở một mình
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Đinh Phương Thảo', '1993-06-18'::date, 'NU', '001193003005', '0971111005', 'thao0301b@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B0301-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001193003005' AND NOT r.is_deleted);

-- H-B0602-01: Vợ chồng Minh
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Hoàng Văn Minh', '1987-01-25'::date, 'NAM', '001187006001', '0971111006', 'minh0602@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B0602-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001187006001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Nguyễn Thị Hạnh', '1989-10-08'::date, 'NU', '001189006002', '0971111066', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B0602-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001189006002' AND NOT r.is_deleted);

-- H-B1101-01: Anh Hà + em trai
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Bùi Quang Hà', '1991-03-30'::date, 'NAM', '001191011001', '0971111007', 'ha1101@bluemoon.local', 'Chủ hộ', true, 'TAM_VANG'
FROM households h WHERE h.household_code = 'H-B1101-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001191011001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Bùi Quang Huy', '1996-08-14'::date, 'NAM', '001196011002', '0971111077', NULL, 'Em trai', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1101-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001196011002' AND NOT r.is_deleted);

-- H-B1402-01: Gia đình anh Khoa - 5 người (vợ chồng + 2 con + bà ngoại)
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trương Minh Khoa', '1980-05-10'::date, 'NAM', '001180014001', '0971111008', 'khoa1402@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001180014001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Thị Kim Ngân', '1983-09-25'::date, 'NU', '001183014002', '0971111088', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001183014002' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trương Minh Phúc', '2008-12-01'::date, 'NAM', '001208014003', NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Trương Minh Phúc' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trương Thị Bảo Ngọc', '2017-03-14'::date, 'NU', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Trương Thị Bảo Ngọc' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Thị Xuân', '1955-01-20'::date, 'NU', '001155014005', '0971111089', NULL, 'Mẹ vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001155014005' AND NOT r.is_deleted);

-- H-C0401-01: Chị Lan + con gái
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Phạm Thị Lan', '1992-02-14'::date, 'NU', '001192004001', '0971111009', 'lan0401@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C0401-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001192004001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Phạm Khánh Linh', '2019-07-20'::date, 'NU', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C0401-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Phạm Khánh Linh' AND NOT r.is_deleted);

-- H-C0803-01: Anh Hùng + vợ
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Ngô Quốc Hùng', '1986-08-08'::date, 'NAM', '001186008001', '0971111010', 'hung0803@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C0803-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001186008001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Đặng Thị Thu Hà', '1988-12-25'::date, 'NU', '001188008002', '0971111100', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C0803-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001188008002' AND NOT r.is_deleted);

-- H-C1201-01: Gia đình anh Nam - duplex - 3 người
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Thanh Nam', '1979-04-02'::date, 'NAM', '001179012001', '0971111011', 'nam1201@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C1201-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001179012001' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lê Thị Phương', '1981-06-18'::date, 'NU', '001181012002', '0971111111', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-C1201-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001181012002' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Phương Anh', '2006-01-10'::date, 'NU', '001206012003', NULL, NULL, 'Con', false, 'TAM_VANG'
FROM households h WHERE h.household_code = 'H-C1201-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001206012003' AND NOT r.is_deleted);

-- H-D0501-01: Chị Vy sống một mình
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Nguyễn Thảo Vy', '1997-09-15'::date, 'NU', '001197005001', '0971111012', 'vy0501@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-D0501-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001197005001' AND NOT r.is_deleted);

-- H-D0802-01: Anh Sơn + vợ + 1 con
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lê Văn Sơn', '1984-10-30'::date, 'NAM', '001184008003', '0971111013', 'son0802@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-D0802-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001184008003' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Thị Huyền', '1986-03-07'::date, 'NU', '001186008004', '0971111130', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-D0802-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001186008004' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lê Bảo An', '2021-04-18'::date, 'NAM', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-D0802-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Lê Bảo An' AND NOT r.is_deleted);

-- H-E0602-01: Chị Thu + chồng
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Đỗ Thị Thu', '1991-11-11'::date, 'NU', '001191006003', '0971111014', 'thu0602e@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E0602-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001191006003' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Phạm Quốc Việt', '1989-07-04'::date, 'NAM', '001189006004', '0971111140', NULL, 'Chồng', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E0602-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001189006004' AND NOT r.is_deleted);

-- H-E1001-01: Anh Quang + vợ + 2 con + bố
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Minh Quang', '1983-02-15'::date, 'NAM', '001183010003', '0971111015', 'quang1001@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001183010003' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Trần Thị Hồng Nhung', '1985-06-30'::date, 'NU', '001185010004', '0971111150', NULL, 'Vợ', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001185010004' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Minh Khôi', '2012-11-20'::date, 'NAM', '001212010005', NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Lý Minh Khôi' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Ngọc Hân', '2018-05-05'::date, 'NU', NULL, NULL, NULL, 'Con', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.household_id = h.id AND r.full_name = 'Lý Ngọc Hân' AND NOT r.is_deleted);

INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd, phone, email, relationship_to_head, is_head, residence_status)
SELECT h.id, 'Lý Văn Thành', '1955-12-01'::date, 'NAM', '001155010006', '0971111151', NULL, 'Bố', false, 'THUONG_TRU'
FROM households h WHERE h.household_code = 'H-E1001-01'
AND NOT EXISTS (SELECT 1 FROM residents r WHERE r.cccd = '001155010006' AND NOT r.is_deleted);

-- =====================================================================
-- 4b. Bổ sung căn số 05 từ tầng 3 đến 17. Tòa D có thêm tầng 18
-- vì mục 1 có 4 căn tòa D và 5 căn ở mỗi tòa còn lại.
-- Chỉ gán hộ và chủ hộ cho căn vừa tạo để giữ nguyên dữ liệu khi chạy lại.
WITH units AS (
    SELECT tower || lpad(level_no::text, 2, '0') || '05' AS code,
           row_number() OVER (ORDER BY tower, level_no)::int AS n
    FROM (VALUES ('A',17), ('B',17), ('C',17), ('D',18), ('E',17)) AS towers(tower, last_floor)
    CROSS JOIN LATERAL generate_series(3, last_floor) AS floors(level_no)
)
INSERT INTO demo_units
SELECT code, 'H-' || code || '-01', DATE '2025-01-01' + n * 5, n FROM units;

WITH new_apartments AS (
    INSERT INTO apartments (code, address, floor, area_m2)
    SELECT apt_code, 'Căn ' || apt_code || ', Chung cư BlueMoon', substr(apt_code, 2, 2)::int,
           (ARRAY[48.50, 56.00, 63.50, 72.00, 81.50, 92.00])[1 + (n - 1) % 6]
    FROM demo_units WHERE n IS NOT NULL
    ON CONFLICT (code) DO NOTHING
    RETURNING id, code
), new_households AS (
    INSERT INTO households (household_code, contact_phone, contact_email)
    SELECT 'H-' || code || '-01', '097222' || lpad(n::text, 4, '0'),
           lower(code) || '@bluemoon.local'
    FROM new_apartments JOIN demo_units ON apt_code = code
    RETURNING id, household_code, contact_phone, contact_email
), assigned AS (
    SELECT a.id AS apartment_id, h.id AS household_id, h.contact_phone, h.contact_email, u.n, u.start_dt
    FROM new_apartments a JOIN demo_units u ON u.apt_code = a.code
    JOIN new_households h ON h.household_code = 'H-' || a.code || '-01'
), occupied AS (
    INSERT INTO apartment_occupancies (apartment_id, household_id, start_date)
    SELECT apartment_id, household_id, start_dt FROM assigned
)
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd,
                       phone, email, relationship_to_head, is_head)
SELECT household_id,
       (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Đỗ','Bùi','Vũ','Đặng','Phan'])[1 + (n - 1) / 8]
       || ' ' || (ARRAY['Minh Quân','Thu Hà','Đức Anh','Thanh Mai','Hoàng Nam','Ngọc Lan','Quang Huy','Khánh Linh'])[1 + (n - 1) % 8],
       DATE '1975-01-01' + n * 127, CASE WHEN n % 2 = 1 THEN 'NAM' ELSE 'NU' END,
       '99900000' || lpad(n::text, 4, '0'), contact_phone, contact_email, 'Chủ hộ', true
FROM assigned;

-- =====================================================================
-- 5. TÀI KHOẢN DEMO (5 vai trò)
-- =====================================================================
INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT t.username, '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
       t.full_name, t.email, t.phone, r.id, NULL, true, false
FROM (VALUES
    ('admin_01', 'ADMIN', 'Nguyễn Văn Quản Trị', 'admin@bluemoon.local', '0901234567'),
    ('bqt_01', 'BQT', 'Ban quản trị tòa nhà', 'bqt@bluemoon.local', '0901234568'),
    ('ketoan_01', 'ACCOUNTANT', 'Trần Thị Thu Trang', 'ketoan@bluemoon.local', '0912345678'),
    ('thuquy_01', 'TREASURER', 'Lê Hoàng Nam', 'thuquy@bluemoon.local', '0923456789')
) AS t(username, role_code, full_name, email, phone)
JOIN roles r ON r.code = t.role_code
ON CONFLICT (lower(username)) DO NOTHING;

INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT 'cudan_' || lower(t.apt_code), '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
       r.full_name, r.email, r.phone, role.id, h.id, true, false
FROM demo_units t
JOIN households h ON h.household_code = t.hh_code AND h.status = 'ACTIVE'
JOIN residents r ON r.household_id = h.id AND r.is_head AND NOT r.is_deleted
                 AND r.residence_status IN ('THUONG_TRU', 'TAM_VANG')
JOIN roles role ON role.code = 'RESIDENT'
WHERE NOT EXISTS (SELECT FROM users u WHERE u.household_id = h.id);

-- =====================================================================
-- 6. NHÀ CUNG CẤP, KHOẢN THU VÀ LỊCH SỬ ĐƠN GIÁ
-- =====================================================================
INSERT INTO service_providers (name, service_type, contact)
SELECT t.* FROM (VALUES
    ('EVN Hà Nội', 'ELECTRIC', '19001288'),
    ('Nước sạch Viwaco', 'WATER', '19002929'),
    ('BlueMoon Internet', 'INTERNET', '19001001')
) AS t(name, service_type, contact)
ON CONFLICT (lower(btrim(name))) DO NOTHING;

INSERT INTO fee_types (code, name, fee_group, calc_method, unit_label, vehicle_type,
                       is_pass_through, provider_id, due_day, description, created_by)
SELECT t.code, t.name, t.fee_group, t.method, t.unit, t.vehicle_type,
       t.provider IS NOT NULL, sp.id, 15, t.description, u.id
FROM (VALUES
    ('PHI_QUAN_LY', 'Phí quản lý vận hành chung cư', 'MANAGEMENT', 'PER_M2', 'm2', NULL, NULL, 'Phí quản lý tính theo m2 diện tích căn hộ'),
    ('PHI_GUI_XEMAY', 'Phí gửi xe máy', 'PARKING', 'PER_VEHICLE', 'xe', 'MOTORBIKE', NULL, 'Phí trông giữ xe máy theo tháng'),
    ('PHI_VE_SINH', 'Phí vệ sinh môi trường', 'OTHER', 'PER_HOUSEHOLD', 'hộ', NULL, NULL, 'Phí thu gom rác sinh hoạt cố định theo hộ'),
    ('PHI_GUI_OTO', 'Phí gửi xe ô tô', 'PARKING', 'PER_VEHICLE', 'xe', 'CAR', NULL, 'Phí trông giữ xe ô tô theo tháng'),
    ('PHI_GUI_XEDAP', 'Phí gửi xe đạp', 'PARKING', 'PER_VEHICLE', 'xe', 'BICYCLE', NULL, 'Phí trông giữ xe đạp theo tháng'),
    ('TIEN_DIEN', 'Tiền điện sinh hoạt', 'UTILITY', 'METERED', 'kWh', NULL, 'EVN Hà Nội', 'Thu hộ tiền điện theo chỉ số công tơ'),
    ('TIEN_NUOC', 'Tiền nước sinh hoạt', 'UTILITY', 'METERED', 'm3', NULL, 'Nước sạch Viwaco', 'Thu hộ tiền nước theo đồng hồ nước'),
    ('INTERNET', 'Internet cố định', 'UTILITY', 'PER_HOUSEHOLD', 'gói', NULL, 'BlueMoon Internet', 'Thu hộ cước Internet'),
    ('PHI_DICH_VU', 'Phí dịch vụ chung', 'OTHER', 'PER_HOUSEHOLD', 'hộ', NULL, NULL, 'Phí dịch vụ tiện ích chung (thang máy, bảo vệ, cảnh quan)')
) AS t(code, name, fee_group, method, unit, vehicle_type, provider, description)
JOIN users u ON lower(u.username) = 'ketoan_01'
LEFT JOIN service_providers sp ON lower(btrim(sp.name)) = lower(t.provider)
ON CONFLICT (code) DO NOTHING;

INSERT INTO fee_rates (fee_type_id, unit_price, effective_from, effective_to, created_by)
SELECT ft.id, t.price, t.start_dt, t.end_dt, u.id
FROM (VALUES
    ('PHI_QUAN_LY', 7000, DATE '2026-01-01', NULL),
    ('PHI_GUI_XEMAY', 70000, DATE '2026-01-01', NULL),
    ('PHI_VE_SINH', 30000, DATE '2026-01-01', NULL),
    ('PHI_GUI_OTO', 1200000, DATE '2026-01-01', DATE '2026-06-30'),
    ('PHI_GUI_OTO', 1500000, DATE '2026-07-01', NULL),
    ('PHI_GUI_XEDAP', 20000, DATE '2026-01-01', NULL),
    ('INTERNET', 200000, DATE '2026-11-01', NULL),
    ('TIEN_DIEN', 3000, DATE '2026-01-01', NULL),
    ('TIEN_NUOC', 12000, DATE '2026-01-01', NULL),
    ('PHI_DICH_VU', 150000, DATE '2026-01-01', NULL)
) AS t(code, price, start_dt, end_dt)
JOIN fee_types ft ON ft.code = t.code
JOIN users u ON lower(u.username) = 'ketoan_01'
ON CONFLICT DO NOTHING;

-- =====================================================================
-- 7. PHƯƠNG TIỆN (đăng ký xe cho các hộ)
-- =====================================================================
INSERT INTO vehicles (household_id, plate_number, vehicle_type, brand, color, status, registered_date, unregistered_date)
SELECT h.id, t.plate, t.vtype, t.brand, t.color, t.status, t.reg_date, t.end_date
FROM (VALUES
    ('H-B1204-01', '29B1-12345', 'MOTORBIKE', 'Honda Vision', 'Đen', 'ACTIVE', DATE '2026-01-10', NULL),
    ('H-B1204-01', '29B1-67890', 'MOTORBIKE', 'Yamaha Grande', 'Trắng', 'ACTIVE', DATE '2026-02-01', NULL),
    ('H-B1204-01', '30A-55588', 'CAR', 'Mazda CX-5', 'Đỏ', 'ACTIVE', DATE '2026-01-15', NULL),
    ('H-B1204-01', '29B1-00001', 'MOTORBIKE', 'Honda Wave', 'Xanh', 'INACTIVE', DATE '2026-01-05', DATE '2026-03-01'),
    ('H-A0502-01', '29C1-22233', 'MOTORBIKE', 'Honda Lead', 'Bạc', 'ACTIVE', DATE '2026-01-20', NULL),
    ('H-A0502-01', 'XD-A0502-01', 'BICYCLE', 'Giant ATX', 'Xanh dương', 'ACTIVE', DATE '2026-02-10', NULL),
    ('H-D1508-01', '30H-99900', 'CAR', 'Toyota Camry', 'Đen', 'ACTIVE', DATE '2026-03-01', NULL),
    ('H-D1508-01', 'XD-D1508-01', 'BICYCLE', 'Thống Nhất', 'Trắng', 'ACTIVE', DATE '2026-03-05', NULL)
) AS t(hh_code, plate, vtype, brand, color, status, reg_date, end_date)
JOIN households h ON h.household_code = t.hh_code
WHERE NOT EXISTS (SELECT FROM vehicles v WHERE v.plate_number = t.plate);

INSERT INTO vehicles (household_id, plate_number, vehicle_type, brand, color, status, registered_date)
SELECT h.id, plate, vtype, brand, color, 'ACTIVE', reg_date::date
FROM (VALUES
    ('H-A0301-01', '29B1-11101', 'MOTORBIKE', 'Honda Vision', 'Đỏ',     '2025-06-01'),
    ('H-A0702-01', '29B1-22201', 'MOTORBIKE', 'Yamaha NVX',   'Đen',    '2025-03-15'),
    ('H-A0702-01', '30A-22202',  'CAR',       'VinFast VF8',  'Xanh',   '2025-03-15'),
    ('H-A1001-01', '29C1-33301', 'MOTORBIKE', 'Honda SH',     'Trắng',  '2025-01-01'),
    ('H-A1503-01', '30G-44401',  'CAR',       'Toyota Corolla','Bạc',    '2024-09-01'),
    ('H-A1503-01', '29F1-44402', 'MOTORBIKE', 'Honda Lead',   'Hồng',   '2024-09-01'),
    ('H-B0301-01', '29B1-55501', 'MOTORBIKE', 'Yamaha Janus', 'Xanh',   '2025-07-01'),
    ('H-B0602-01', '29D1-66601', 'MOTORBIKE', 'Honda Winner', 'Đen',    '2025-04-01'),
    ('H-B0602-01', 'XD-B0602',   'BICYCLE',   'Giant Escape',  'Xám',    '2025-04-01'),
    ('H-B1101-01', '29B1-77701', 'MOTORBIKE', 'SYM Abela',    'Nâu',    '2024-12-15'),
    ('H-B1402-01', '30H-88801',  'CAR',       'Mazda CX5',    'Đỏ',     '2024-06-01'),
    ('H-B1402-01', '29A1-88802', 'MOTORBIKE', 'Honda AirBlade','Đen',   '2024-06-01'),
    ('H-B1402-01', 'XD-B1402',   'BICYCLE',   'Xe đạp trẻ em', 'Vàng',   '2025-01-01'),
    ('H-C0401-01', '29C1-99901', 'MOTORBIKE', 'Yamaha Grande', 'Trắng', '2025-08-01'),
    ('H-C0803-01', '30K-10001',  'CAR',       'KIA Seltos',   'Trắng',  '2025-02-01'),
    ('H-C0803-01', '29E1-10002', 'MOTORBIKE', 'Honda Wave',   'Xanh',   '2025-02-01'),
    ('H-C1201-01', '30L-11001',  'CAR',       'BMW X3',       'Đen',    '2024-10-01'),
    ('H-C1201-01', '29F1-11002', 'MOTORBIKE', 'Vespa Sprint',  'Xanh',   '2024-10-01'),
    ('H-D0501-01', '29B1-12001', 'MOTORBIKE', 'Honda PCX',    'Đen',    '2025-05-01'),
    ('H-D0802-01', '30A-13001',  'CAR',       'Hyundai Tucson','Trắng', '2025-01-15'),
    ('H-D0802-01', '29G1-13002', 'MOTORBIKE', 'Yamaha Sirius', 'Đỏ',    '2025-01-15'),
    ('H-E0602-01', '29H1-14001', 'MOTORBIKE', 'Honda Vision', 'Xám',    '2025-06-15'),
    ('H-E0602-01', '29H1-14002', 'MOTORBIKE', 'SYM Star SR',  'Đen',    '2025-06-15'),
    ('H-E1001-01', '30M-15001',  'CAR',       'Mercedes C200','Đen',    '2024-11-01'),
    ('H-E1001-01', '29K1-15002', 'MOTORBIKE', 'Honda SH350i', 'Nâu',    '2024-11-01'),
    ('H-E1001-01', 'XD-E1001',   'BICYCLE',   'Thống Nhất',   'Đỏ',     '2025-01-01')
) AS t(hh_code, plate, vtype, brand, color, reg_date)
JOIN households h ON h.household_code = t.hh_code
WHERE NOT EXISTS (SELECT 1 FROM vehicles v WHERE v.plate_number = t.plate);

-- =====================================================================
-- 8. MIỄN GIẢM PHÍ MẪU (fee_exemptions)
-- =====================================================================
INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'PERCENT', 50.00, 'Gia đình chính sách giảm 50% phí quản lý', 'QD-MG-2026-01', u.id, DATE '2026-01-01', NULL, 'ACTIVE'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-B1204-01' AND ft.code = 'PHI_QUAN_LY' AND lower(u.username) = 'bqt_01'
  AND NOT EXISTS (SELECT 1 FROM fee_exemptions fe WHERE fe.decision_no = 'QD-MG-2026-01');

INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'AMOUNT', 20000.00, 'Hỗ trợ giảm phí vệ sinh hàng tháng', 'QD-MG-2026-02', u.id, DATE '2026-01-01', NULL, 'ACTIVE'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-A0502-01' AND ft.code = 'PHI_VE_SINH' AND lower(u.username) = 'bqt_01'
  AND NOT EXISTS (SELECT 1 FROM fee_exemptions fe WHERE fe.decision_no = 'QD-MG-2026-02');

INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'PERCENT', 100.00, 'Miễn phí vệ sinh giai đoạn đầu nhận nhà (đã thu hồi)', 'QD-MG-2026-03', u.id, DATE '2026-01-01', DATE '2026-05-31', 'REVOKED'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-D1508-01' AND ft.code = 'PHI_VE_SINH' AND lower(u.username) = 'bqt_01'
  AND NOT EXISTS (SELECT 1 FROM fee_exemptions fe WHERE fe.decision_no = 'QD-MG-2026-03');

-- Hộ chị Lan (C0401) - mẹ đơn thân, giảm 50% phí quản lý
INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'PERCENT', 50.00, 'Hộ nghèo - mẹ đơn thân nuôi con nhỏ', 'QD-2026-001', u.id, DATE '2026-01-01', DATE '2026-12-31', 'ACTIVE'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-C0401-01' AND ft.code = 'PHI_QUAN_LY' AND lower(u.username) = 'bqt_01'
AND NOT EXISTS (
    SELECT 1 FROM fee_exemptions fe WHERE fe.household_id = h.id AND fe.fee_type_id = ft.id AND fe.status = 'ACTIVE'
);

-- Hộ bà Xuân (B1402) - người cao tuổi, miễn 100% phí vệ sinh
INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'PERCENT', 100.00, 'Hộ có người cao tuổi trên 70 - Miễn phí vệ sinh', 'QD-2026-002', u.id, DATE '2026-01-01', NULL, 'ACTIVE'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-B1402-01' AND ft.code = 'PHI_VE_SINH' AND lower(u.username) = 'bqt_01'
AND NOT EXISTS (
    SELECT 1 FROM fee_exemptions fe WHERE fe.household_id = h.id AND fe.fee_type_id = ft.id AND fe.status = 'ACTIVE'
);

-- Hộ chị Hoa (A0301) - giảm 20.000đ phí dịch vụ
INSERT INTO fee_exemptions (household_id, fee_type_id, discount_type, discount_value, reason, decision_no, approved_by, valid_from, valid_to, status)
SELECT h.id, ft.id, 'AMOUNT', 20000.00, 'Căn studio diện tích nhỏ - Giảm phí dịch vụ', 'QD-2026-003', u.id, DATE '2026-06-01', DATE '2026-12-31', 'ACTIVE'
FROM households h, fee_types ft, users u
WHERE h.household_code = 'H-A0301-01' AND ft.code = 'PHI_DICH_VU' AND lower(u.username) = 'bqt_01'
AND NOT EXISTS (
    SELECT 1 FROM fee_exemptions fe WHERE fe.household_id = h.id AND fe.fee_type_id = ft.id AND fe.status = 'ACTIVE'
);

-- =====================================================================
-- 9. TẠM TRÚ MẪU (temporary_residences)
-- =====================================================================
INSERT INTO temporary_residences (household_id, apartment_id, full_name, date_of_birth, gender, cccd, phone, permanent_address, start_date, end_date, status, note, created_by)
SELECT h.id, a.id,
    'Nguyễn Văn Khách', '1995-05-10'::date, 'NAM', '034195005010', '0988111222',
    'Số 10, Phố Huế, Hai Bà Trưng, Hà Nội',
    DATE '2026-10-01', DATE '2026-12-31', 'ACTIVE',
    'Khách ở nhờ 3 tháng - bạn của chủ hộ', u.id
FROM households h
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
JOIN users u ON lower(u.username) = 'bqt_01'
WHERE h.household_code = 'H-A0702-01'
AND NOT EXISTS (
    SELECT 1 FROM temporary_residences tr WHERE tr.household_id = h.id AND tr.cccd = '034195005010' AND tr.status = 'ACTIVE'
);

-- Tạm trú sắp hết hạn (cảnh báo 15 ngày)
INSERT INTO temporary_residences (household_id, apartment_id, full_name, date_of_birth, gender, cccd, phone, permanent_address, start_date, end_date, status, note, created_by)
SELECT h.id, a.id,
    'Trần Thị Ngọc', '2000-08-20'::date, 'NU', '038200008020', '0977333444',
    'Thị trấn Lâm, Ý Yên, Nam Định',
    DATE '2026-09-01', DATE '2026-12-10', 'ACTIVE',
    'Sinh viên thực tập - sắp hết hạn', u.id
FROM households h
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
JOIN users u ON lower(u.username) = 'bqt_01'
WHERE h.household_code = 'H-B0602-01'
AND NOT EXISTS (
    SELECT 1 FROM temporary_residences tr WHERE tr.household_id = h.id AND tr.cccd = '038200008020' AND tr.status = 'ACTIVE'
);

-- =====================================================================
-- 10. TẠM VẮNG MẪU (temporary_absences)
-- =====================================================================
-- Anh Hà (B1101) đi công tác 2 tháng
INSERT INTO temporary_absences (resident_id, start_date, end_date, destination, reason, status, created_by)
SELECT r.id, DATE '2026-11-01', DATE '2026-12-31',
    'TP. Hồ Chí Minh', 'Đi công tác dài hạn', 'ACTIVE', u.id
FROM residents r
JOIN households h ON h.id = r.household_id
JOIN users u ON lower(u.username) = 'bqt_01'
WHERE h.household_code = 'H-B1101-01' AND r.full_name = 'Bùi Quang Hà' AND NOT r.is_deleted
AND NOT EXISTS (
    SELECT 1 FROM temporary_absences ta WHERE ta.resident_id = r.id AND ta.status = 'ACTIVE'
);

-- Chị Phương Anh (C1201) đi du học - sắp hết hạn tạm vắng
INSERT INTO temporary_absences (resident_id, start_date, end_date, destination, reason, status, created_by)
SELECT r.id, DATE '2026-06-01', DATE '2026-12-15',
    'Tokyo, Nhật Bản', 'Du học trao đổi 1 học kỳ', 'ACTIVE', u.id
FROM residents r
JOIN households h ON h.id = r.household_id
JOIN users u ON lower(u.username) = 'bqt_01'
WHERE h.household_code = 'H-C1201-01' AND r.full_name = 'Trần Phương Anh' AND NOT r.is_deleted
AND NOT EXISTS (
    SELECT 1 FROM temporary_absences ta WHERE ta.resident_id = r.id AND ta.status = 'ACTIVE'
);

-- =====================================================================
-- 11. KỲ THU THÁNG 09 (CLOSED), 10 (OPEN) VÀ 11/2026 (DRAFT)
-- =====================================================================
INSERT INTO billing_periods (period_month, name, due_date, status, generated_at, closed_at, created_by)
SELECT DATE '2026-09-01', 'Kỳ thu phí tháng 09/2026', DATE '2026-09-20', 'CLOSED',
       TIMESTAMPTZ '2026-09-02 09:00:00+07', TIMESTAMPTZ '2026-09-25 17:00:00+07', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (period_month) DO NOTHING;

INSERT INTO billing_periods (period_month, name, due_date, status, generated_at, created_by)
SELECT DATE '2026-10-01', 'Kỳ thu phí tháng 10/2026', DATE '2026-10-20', 'OPEN',
       TIMESTAMPTZ '2026-10-02 09:00:00+07', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (period_month) DO NOTHING;

INSERT INTO billing_periods (period_month, name, due_date, status, created_by)
SELECT DATE '2026-11-01', 'Kỳ thu phí tháng 11/2026', DATE '2026-11-20', 'DRAFT', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (period_month) DO NOTHING;

-- =====================================================================
-- 12. CHỈ SỐ VÀ HÓA ĐƠN ĐIỆN NƯỚC THÁNG 09 VÀ 10/2026
-- =====================================================================
INSERT INTO utility_readings (household_id, fee_type_id, provider_id, billing_month, previous_index, current_index, unit_price, amount, recorded_by)
SELECT h.id, ft.id, ft.provider_id, DATE '2026-09-01', t.prev_idx, t.curr_idx, 3000, (t.curr_idx - t.prev_idx) * 3000, u.id
FROM (VALUES ('H-B1204-01', 1000, 1150), ('H-A0502-01', 500, 620)) AS t(hh_code, prev_idx, curr_idx)
JOIN households h ON h.household_code = t.hh_code
JOIN fee_types ft ON ft.code = 'TIEN_DIEN'
JOIN users u ON lower(u.username) = 'ketoan_01'
ON CONFLICT (household_id, fee_type_id, billing_month) DO NOTHING;

-- Điện kỳ 10/2026 cho các hộ mới
INSERT INTO utility_readings (household_id, fee_type_id, provider_id, billing_month, previous_index, current_index, unit_price, amount, recorded_by)
SELECT h.id, ft.id, ft.provider_id, DATE '2026-10-01', prev_idx, curr_idx, 3000.00, (curr_idx - prev_idx) * 3000.00, u.id
FROM (VALUES
    ('H-A0301-01', 200.00,  280.00),
    ('H-A0702-01', 350.00,  490.00),
    ('H-A1001-01', 500.00,  650.00),
    ('H-A1503-01', 800.00, 1020.00),
    ('H-B0301-01', 100.00,  165.00),
    ('H-B0602-01', 400.00,  540.00),
    ('H-B1101-01', 300.00,  420.00),
    ('H-B1402-01', 900.00, 1180.00),
    ('H-C0401-01', 150.00,  230.00),
    ('H-C0803-01', 600.00,  780.00),
    ('H-C1201-01', 1200.00, 1550.00),
    ('H-D0501-01', 180.00,  260.00),
    ('H-D0802-01', 450.00,  610.00),
    ('H-E0602-01', 320.00,  450.00),
    ('H-E1001-01', 700.00,  950.00)
) AS t(hh_code, prev_idx, curr_idx)
JOIN households h ON h.household_code = t.hh_code
CROSS JOIN fee_types ft
CROSS JOIN (SELECT id FROM users WHERE lower(username) = 'ketoan_01') u
WHERE ft.code = 'TIEN_DIEN'
ON CONFLICT (household_id, fee_type_id, billing_month) DO NOTHING;

-- Nước kỳ 10/2026
INSERT INTO utility_readings (household_id, fee_type_id, provider_id, billing_month, previous_index, current_index, unit_price, amount, recorded_by)
SELECT h.id, ft.id, ft.provider_id, DATE '2026-10-01', prev_idx, curr_idx, 15000.00, (curr_idx - prev_idx) * 15000.00, u.id
FROM (VALUES
    ('H-A0301-01',  50.00,  58.00),
    ('H-A0702-01',  80.00,  95.00),
    ('H-A1001-01', 100.00, 115.00),
    ('H-A1503-01', 120.00, 142.00),
    ('H-B0301-01',  30.00,  36.00),
    ('H-B0602-01',  70.00,  85.00),
    ('H-B1101-01',  60.00,  74.00),
    ('H-B1402-01', 150.00, 178.00),
    ('H-C0401-01',  40.00,  50.00),
    ('H-C0803-01',  90.00, 108.00),
    ('H-C1201-01', 180.00, 215.00),
    ('H-D0501-01',  35.00,  43.00),
    ('H-D0802-01',  85.00, 100.00),
    ('H-E0602-01',  65.00,  78.00),
    ('H-E1001-01', 130.00, 155.00)
) AS t(hh_code, prev_idx, curr_idx)
JOIN households h ON h.household_code = t.hh_code
CROSS JOIN fee_types ft
CROSS JOIN (SELECT id FROM users WHERE lower(username) = 'ketoan_01') u
WHERE ft.code = 'TIEN_NUOC'
ON CONFLICT (household_id, fee_type_id, billing_month) DO NOTHING;

INSERT INTO utility_bills (household_id, provider_id, fee_type_id, service_type, billing_month, reading_id, amount)
SELECT r.household_id, r.provider_id, r.fee_type_id, sp.service_type, r.billing_month, r.id, r.amount
FROM utility_readings r JOIN service_providers sp ON sp.id = r.provider_id
WHERE r.billing_month IN (DATE '2026-09-01', DATE '2026-10-01')
ON CONFLICT DO NOTHING;

-- =====================================================================
-- 13. GIẤY BÁO (invoices) THÁNG 09 VÀ 10/2026
-- =====================================================================

-- Giấy báo kỳ 09/2026 cho H-A0502-01 (UNPAID -> để test cộng dồn previous_debt khi chạy kỳ mới)
-- Căn A0502: 72m2 * 7000 = 504000 (PHI_QUAN_LY) + 30000 - 20000 = 10000 (PHI_VE_SINH)
-- Tổng fee_amount = 534000, discount_amount = 20000, total_due = 514000
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, a.area_m2, 534000.00, 20000.00, 0.00, 0.00, 514000.00, 0.00, 'UNPAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-A0502-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-09-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, 72.000, 7000.00, 504000.00, 0.00, 504000.00, 0.00, '72 m² × 7.000 đ'
FROM invoices inv
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-09-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-A0502-01'
JOIN fee_types ft ON ft.code = 'PHI_QUAN_LY'
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, 1.000, 30000.00, 30000.00, 20000.00, 10000.00, 0.00, '1 hộ × 30.000 đ (giảm 20.000 đ)'
FROM invoices inv
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-09-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-A0502-01'
JOIN fee_types ft ON ft.code = 'PHI_VE_SINH'
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- Kỳ 10: tính các khoản bắt buộc theo đơn giá có hiệu lực, tách hẳn thu hộ.
-- Dùng chung dữ liệu tính phí cho giấy báo và chi tiết. Chỉ ghi dòng cho
-- giấy báo vừa phát hành để lần nạp sau không thay đổi snapshot đã có.
WITH quantities AS (
    SELECT bp.id AS period_id, bp.period_month, h.id AS household_id, h.household_code,
           a.id AS apartment_id, a.area_m2, f.id AS fee_id, f.unit_label, r.unit_price,
           CASE f.calc_method
               WHEN 'PER_M2' THEN a.area_m2
               WHEN 'PER_HOUSEHOLD' THEN 1
               WHEN 'PER_VEHICLE' THEN (
                   SELECT count(*) FROM vehicles v
                   WHERE v.household_id = h.id AND v.vehicle_type = f.vehicle_type AND v.status = 'ACTIVE'
               )
           END AS qty
    FROM demo_units t
    JOIN households h ON h.household_code = t.hh_code AND h.status = 'ACTIVE'
    JOIN apartments a ON a.code = t.apt_code
    JOIN apartment_occupancies o ON o.household_id = h.id AND o.apartment_id = a.id
    JOIN billing_periods bp ON bp.period_month = DATE '2026-10-01'
        AND o.start_date < bp.period_month + INTERVAL '1 month'
        AND (o.end_date IS NULL OR o.end_date >= bp.period_month)
    JOIN fee_types f ON f.is_mandatory AND NOT f.is_pass_through AND f.status = 'ACTIVE'
    JOIN fee_rates r ON r.fee_type_id = f.id AND r.effective_from <= bp.period_month
        AND (r.effective_to IS NULL OR r.effective_to >= bp.period_month)
), priced AS (
    SELECT q.*, round(q.qty * q.unit_price) AS gross FROM quantities q WHERE q.qty > 0
), charges AS (
    SELECT q.*, e.reason,
           CASE e.discount_type
               WHEN 'PERCENT' THEN round(q.gross * e.discount_value / 100)
               WHEN 'AMOUNT' THEN least(q.gross, e.discount_value)
               ELSE 0
           END AS discount
    FROM priced q
    LEFT JOIN fee_exemptions e ON e.household_id = q.household_id AND e.fee_type_id = q.fee_id
        AND e.status = 'ACTIVE' AND e.valid_from <= q.period_month
        AND (e.valid_to IS NULL OR e.valid_to >= q.period_month)
), totals AS (
    SELECT period_id, household_id, apartment_id, area_m2, sum(gross) AS fee, sum(discount) AS discount,
           household_code IN ('H-B1402-01', 'H-C0401-01') AS paid
    FROM charges
    GROUP BY period_id, household_id, apartment_id, area_m2, household_code
), issued AS (
    INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount,
                          discount_amount, previous_debt, total_due, paid_amount, status)
    SELECT t.period_id, t.household_id, t.apartment_id, t.area_m2, t.fee, t.discount,
           coalesce(prev.balance, 0), t.fee - t.discount + coalesce(prev.balance, 0),
           CASE WHEN t.paid THEN t.fee - t.discount ELSE 0 END,
           CASE WHEN t.paid THEN 'PAID' ELSE 'UNPAID' END
    FROM totals t
    LEFT JOIN (
        SELECT i.household_id, sum(ii.net_amount - ii.credit_applied - ii.paid_amount) AS balance
        FROM invoices i JOIN invoice_items ii ON ii.invoice_id = i.id
        JOIN billing_periods bp ON bp.id = i.billing_period_id
        JOIN fee_types f ON f.id = ii.fee_type_id AND f.is_mandatory AND NOT f.is_pass_through
        WHERE bp.period_month < DATE '2026-10-01'
        GROUP BY i.household_id
    ) prev USING (household_id)
    ON CONFLICT (billing_period_id, household_id) DO NOTHING
    RETURNING id, household_id, status
)
INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount,
                           net_amount, paid_amount, description, exemption_reason)
SELECT i.id, c.fee_id, c.qty, c.unit_price, c.gross, c.discount, c.gross - c.discount,
       CASE WHEN i.status = 'PAID' THEN c.gross - c.discount ELSE 0 END,
       concat(c.qty, ' ', c.unit_label, ' × ', c.unit_price, ' đ'), c.reason
FROM issued i JOIN charges c USING (household_id);

-- 14. Biên lai phí bắt buộc. C0401 nộp dư 25.000 đ sau khi thanh toán đủ kỳ 10.
INSERT INTO payments (household_id, paid_at, amount, allocated_amount, credit_amount, method,
                      reference_no, collected_by, idempotency_key, note)
SELECT h.id, t.paid_at, i.paid_amount + t.credit, i.paid_amount, t.credit, t.method,
       t.ref, u.id, t.key, 'Thanh toán phí bắt buộc tháng 10/2026'
FROM (VALUES
    ('H-B1402-01', TIMESTAMPTZ '2026-10-15 10:30:00+07', 'BANK_TRANSFER', 'VCB-2026-10-88801', 0, 'demo-b1402-202610'),
    ('H-C0401-01', TIMESTAMPTZ '2026-10-18 14:00:00+07', 'CASH', NULL, 25000, 'demo-c0401-202610')
) t(code, paid_at, method, ref, credit, key)
JOIN households h ON h.household_code = t.code
JOIN invoices i ON i.household_id = h.id
JOIN billing_periods bp ON bp.id = i.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN users u ON u.username = 'thuquy_01'
WHERE NOT EXISTS (SELECT FROM payments p WHERE p.idempotency_key = t.key);

INSERT INTO payment_allocations (payment_id, invoice_item_id, amount)
SELECT p.id, ii.id, ii.paid_amount
FROM payments p JOIN invoices i ON i.household_id = p.household_id
JOIN billing_periods bp ON bp.id = i.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN invoice_items ii ON ii.invoice_id = i.id
WHERE p.idempotency_key IN ('demo-b1402-202610', 'demo-c0401-202610') AND ii.paid_amount > 0
ON CONFLICT (payment_id, invoice_item_id) DO NOTHING;

INSERT INTO household_credit_ledger (household_id, entry_type, amount, payment_id, created_by, created_at, note)
SELECT p.household_id, 'OVERPAYMENT', p.credit_amount, p.id, p.collected_by, p.paid_at, 'Nộp dư kỳ 10/2026'
FROM payments p
WHERE p.idempotency_key = 'demo-c0401-202610'
  AND NOT EXISTS (SELECT FROM household_credit_ledger WHERE payment_id = p.id AND entry_type = 'OVERPAYMENT');

-- Tách biên lai theo nhà cung cấp. C0401 mới nộp một phần tiền điện.
WITH issued AS (
    INSERT INTO utility_payments (household_id, provider_id, billing_month, paid_at, amount,
                                  method, collected_by, idempotency_key, note)
    SELECT b.household_id, b.provider_id, b.billing_month, p.paid_at,
           CASE WHEN h.household_code = 'H-C0401-01' THEN 75000 ELSE b.amount END,
           p.method, p.collected_by, 'demo-utility-' || b.id, 'Thu hộ tháng 10/2026'
    FROM utility_bills b JOIN households h ON h.id = b.household_id
    JOIN payments p ON p.household_id = h.id AND p.status = 'VALID'
    WHERE b.billing_month = DATE '2026-10-01'
      AND (p.idempotency_key = 'demo-b1402-202610'
        OR (p.idempotency_key = 'demo-c0401-202610' AND b.service_type = 'ELECTRIC'))
      AND NOT EXISTS (SELECT FROM utility_payments WHERE idempotency_key = 'demo-utility-' || b.id)
    RETURNING id, idempotency_key, amount
)
INSERT INTO utility_payment_allocations (utility_payment_id, utility_bill_id, amount)
SELECT p.id, b.id, p.amount FROM issued p JOIN utility_bills b ON p.idempotency_key = 'demo-utility-' || b.id;

-- 15. ĐỢT VẬN ĐỘNG ĐÓNG GÓP TỰ NGUYỆN (donation_campaigns + donations)
-- =====================================================================
INSERT INTO donation_campaigns (code, name, description, start_date, end_date, status, created_by)
SELECT 'QUY_VI_NGUOI_NGHEO_2026', 'Quỹ Vì người nghèo năm 2026',
       'Đợt vận động quyên góp Quỹ Vì người nghèo do UBMTTQ Phường phát động, từ 01/10 đến 31/12/2026.',
       DATE '2026-10-01', DATE '2026-12-31', 'ACTIVE', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (code) DO NOTHING;

INSERT INTO donation_campaigns (code, name, description, start_date, end_date, status, created_by)
SELECT 'QUY_KHUYEN_HOC_2026', 'Quỹ Khuyến học năm 2026',
       'Quỹ khuyến học nhằm hỗ trợ học sinh có hoàn cảnh khó khăn trong chung cư.',
       DATE '2026-09-01', DATE '2026-11-30', 'ACTIVE', u.id
FROM users u WHERE lower(u.username) = 'ketoan_01'
ON CONFLICT (code) DO NOTHING;

-- Các hộ đóng góp Quỹ Vì người nghèo
INSERT INTO donations (campaign_id, household_id, idempotency_key, amount, donated_at, method, collected_by, status, note)
SELECT dc.id, h.id,
       'demo-' || dc.code || '-' || h.household_code,
       donate_amt, donate_time::timestamptz, pay_method, u.id, 'VALID', note_text
FROM (VALUES
    ('H-A1503-01', 500000.00,  '2026-10-05 09:00:00+07', 'CASH',          'Gia đình anh Đức ủng hộ'),
    ('H-B1402-01', 1000000.00, '2026-10-06 10:30:00+07', 'BANK_TRANSFER', 'Gia đình anh Khoa ủng hộ'),
    ('H-C1201-01', 300000.00,  '2026-10-07 15:00:00+07', 'CASH',          'Gia đình anh Nam ủng hộ'),
    ('H-E1001-01', 2000000.00, '2026-10-08 11:00:00+07', 'BANK_TRANSFER', 'Gia đình anh Quang ủng hộ'),
    ('H-A0702-01', 200000.00,  '2026-10-10 08:30:00+07', 'CASH',          'Gia đình anh Long ủng hộ')
) AS t(hh_code, donate_amt, donate_time, pay_method, note_text)
JOIN donation_campaigns dc ON dc.code = 'QUY_VI_NGUOI_NGHEO_2026'
JOIN households h ON h.household_code = t.hh_code
JOIN users u ON lower(u.username) = 'thuquy_01'
WHERE NOT EXISTS (
    SELECT 1 FROM donations d WHERE d.campaign_id = dc.id AND d.household_id = h.id
      AND (d.status = 'VALID' OR d.idempotency_key = 'demo-' || dc.code || '-' || h.household_code)
);

-- Đóng góp Quỹ Khuyến học
INSERT INTO donations (campaign_id, household_id, idempotency_key, amount, donated_at, method, collected_by, status, note)
SELECT dc.id, h.id,
       'demo-' || dc.code || '-' || h.household_code,
       donate_amt, donate_time::timestamptz, pay_method, u.id, 'VALID', note_text
FROM (VALUES
    ('H-A1503-01', 200000.00,  '2026-09-15 09:00:00+07', 'CASH',          'Ủng hộ quỹ khuyến học'),
    ('H-B1402-01', 500000.00,  '2026-09-16 14:00:00+07', 'BANK_TRANSFER', 'Ủng hộ quỹ khuyến học'),
    ('H-E1001-01', 1000000.00, '2026-09-20 10:00:00+07', 'BANK_TRANSFER', 'Ủng hộ quỹ khuyến học')
) AS t(hh_code, donate_amt, donate_time, pay_method, note_text)
JOIN donation_campaigns dc ON dc.code = 'QUY_KHUYEN_HOC_2026'
JOIN households h ON h.household_code = t.hh_code
JOIN users u ON lower(u.username) = 'thuquy_01'
WHERE NOT EXISTS (
    SELECT 1 FROM donations d WHERE d.campaign_id = dc.id AND d.household_id = h.id
      AND (d.status = 'VALID' OR d.idempotency_key = 'demo-' || dc.code || '-' || h.household_code)
);

-- =====================================================================
-- 16. Dữ liệu đối soát, đăng ký dịch vụ, yêu cầu Portal và lịch sử cư trú.
INSERT INTO provider_settlements (provider_id, billing_month, total_collected, created_by)
SELECT b.provider_id, b.billing_month, sum(a.amount), u.id
FROM utility_payment_allocations a
JOIN utility_bills b ON b.id = a.utility_bill_id
JOIN utility_payments p ON p.id = a.utility_payment_id AND p.status = 'VALID'
JOIN users u ON u.username = 'ketoan_01'
WHERE b.billing_month = DATE '2026-10-01'
GROUP BY b.provider_id, b.billing_month, u.id
ON CONFLICT (provider_id, billing_month) DO NOTHING;

-- Gói bắt đầu kỳ sau để thử phát hành hóa đơn từ đăng ký thay vì chỉ số.
INSERT INTO utility_subscriptions (household_id, provider_id, fee_type_id, package_name, monthly_fee, effective_from, created_by)
SELECT h.id, f.provider_id, f.id, 'Internet gia đình', r.unit_price, r.effective_from, u.id
FROM households h JOIN fee_types f ON f.code = 'INTERNET'
JOIN fee_rates r ON r.fee_type_id = f.id AND r.effective_from = DATE '2026-11-01'
JOIN users u ON u.username = 'ketoan_01'
WHERE h.household_code = 'H-B1204-01'
ON CONFLICT (household_id, provider_id, fee_type_id, effective_from) DO NOTHING;

INSERT INTO profile_change_requests (household_id, requested_by, request_type, proposed_data, created_at)
SELECT u.household_id, u.id, 'UPDATE_HOUSEHOLD', '{"contact_phone":"0987654321"}', '2026-10-20 19:15:00+07'
FROM users u WHERE u.username = 'cudan_b1204'
  AND NOT EXISTS (SELECT FROM profile_change_requests c
                  WHERE c.requested_by = u.id AND c.created_at = '2026-10-20 19:15:00+07');

INSERT INTO residency_events (temporary_residence_id, event_type, effective_date, reason, created_by)
SELECT t.id, 'TAM_TRU', t.start_date, t.note, t.created_by
FROM temporary_residences t WHERE t.cccd = '034195005010' AND t.start_date = DATE '2026-10-01'
  AND NOT EXISTS (SELECT FROM residency_events WHERE temporary_residence_id = t.id AND event_type = 'TAM_TRU');

INSERT INTO residency_events (resident_id, event_type, effective_date, reason, created_by)
SELECT t.resident_id, 'TAM_VANG', t.start_date, t.reason, t.created_by
FROM temporary_absences t JOIN residents r ON r.id = t.resident_id
WHERE r.cccd = '001191011001' AND t.start_date = DATE '2026-11-01'
  AND NOT EXISTS (SELECT FROM residency_events WHERE resident_id = r.id
                  AND event_type = 'TAM_VANG' AND effective_date = t.start_date);

-- 17. Nhật ký dùng đúng định danh bản ghi, không giả lập lịch sử sao lưu.
WITH events(user_id, action, entity_type, entity_id, new_value, reason, ts) AS (
    SELECT u.id, 'LOGIN', 'USER', u.id, jsonb_build_object('username', u.username), NULL::text, t.ts
    FROM (VALUES
        ('admin_01', TIMESTAMPTZ '2026-10-01 08:00:00+07'),
        ('ketoan_01', TIMESTAMPTZ '2026-10-02 08:30:00+07'),
        ('thuquy_01', TIMESTAMPTZ '2026-10-15 10:00:00+07'),
        ('cudan_b1204', TIMESTAMPTZ '2026-10-20 19:00:00+07')
    ) t(username, ts) JOIN users u USING (username)
    UNION ALL
    SELECT b.created_by, 'CREATE_BILLING_PERIOD', 'BILLING_PERIOD', b.id,
           jsonb_build_object('id', b.id, 'period_month', b.period_month, 'name', b.name,
                              'cycle', b.cycle, 'due_date', b.due_date, 'status', 'DRAFT'),
           'Tạo kỳ thu tháng 10/2026', '2026-10-02 08:45:00+07'
    FROM billing_periods b WHERE b.period_month = DATE '2026-10-01'
    UNION ALL
    SELECT u.id, 'CREATE_EXEMPTION', 'FEE_EXEMPTION', e.id,
           jsonb_build_object('id', e.id, 'household_id', e.household_id, 'fee_type_id', e.fee_type_id,
                              'discount_type', e.discount_type, 'discount_value', e.discount_value),
           e.reason, '2026-01-01 10:00:00+07'
    FROM fee_exemptions e JOIN users u ON u.username = 'ketoan_01' WHERE e.decision_no = 'QD-2026-001'
    UNION ALL
    SELECT p.collected_by, 'CREATE_PAYMENT', 'PAYMENT', p.id,
           jsonb_build_object('receipt_no', p.receipt_no, 'household_id', p.household_id,
                              'amount', p.amount, 'allocated_amount', p.allocated_amount,
                              'credit_amount', p.credit_amount, 'method', p.method,
                              'reference_no', p.reference_no, 'allocation_mode', 'AUTO'),
           p.note, p.paid_at
    FROM payments p WHERE p.idempotency_key IN ('demo-b1402-202610', 'demo-c0401-202610')
    UNION ALL
    SELECT t.created_by, 'CREATE_TEMPORARY_STAY', 'TEMPORARY_RESIDENCE', t.id,
           jsonb_build_object('id', t.id, 'household_id', t.household_id, 'full_name', t.full_name),
           t.note, '2026-10-01 09:30:00+07'
    FROM temporary_residences t WHERE t.cccd = '034195005010' AND t.start_date = DATE '2026-10-01'
    UNION ALL
    SELECT t.created_by, 'CREATE_TEMPORARY_ABSENCE', 'TEMPORARY_ABSENCE', t.id,
           jsonb_build_object('id', t.id, 'resident_id', t.resident_id, 'destination', t.destination),
           t.reason, '2026-11-01 08:00:00+07'
    FROM temporary_absences t JOIN residents r ON r.id = t.resident_id
    WHERE r.cccd = '001191011001' AND t.start_date = DATE '2026-11-01'
)
INSERT INTO audit_logs (user_id, action, entity_type, entity_id, new_value, reason, ip_address, created_at)
SELECT user_id, action, entity_type, entity_id::text, new_value, reason, '192.168.1.100', ts
FROM events e
WHERE NOT EXISTS (
    SELECT FROM audit_logs l WHERE l.action = e.action AND l.entity_type = e.entity_type
    AND l.entity_id = e.entity_id::text AND l.created_at = e.ts
);

COMMIT;
