-- =====================================================================
-- DỮ LIỆU MẪU DEMO - Hệ thống Quản lý Chung cư BlueMoon
-- Chạy trực tiếp sau database/01_schema.sql trên DB demo, không cần seed Sprint.
-- Mật khẩu tất cả tài khoản: BlueMoon@2026
-- Quy mô: 100 căn hộ (20 căn mỗi tòa A–E), 94 hộ gia đình.
-- 24 căn có kịch bản riêng + 76 căn sinh tại mục 18.
-- =====================================================================

BEGIN;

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
INSERT INTO apartment_occupancies (apartment_id, household_id, start_date, end_date)
SELECT a.id, h.id, start_dt::date, NULL
FROM (VALUES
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
    ('E1001', 'H-E1001-01', '2024-11-01')
) AS t(apt_code, hh_code, start_dt)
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
SELECT h.id, 'Bùi Quang Hà', '1991-03-30'::date, 'NAM', '001191011001', '0971111007', 'ha1101@bluemoon.local', 'Chủ hộ', true, 'THUONG_TRU'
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
SELECT h.id, 'Trần Phương Anh', '2006-01-10'::date, 'NU', '001206012003', NULL, NULL, 'Con', false, 'THUONG_TRU'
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
-- 5. TÀI KHOẢN DEMO (5 vai trò)
-- =====================================================================
INSERT INTO users (username, password_hash, full_name, email, phone, role_id, household_id, is_active, must_change_password)
SELECT t.username, '$2b$12$8ti3VaXTf/crPrvxdk27suXT.Kxj3IB5gqbyXNLbX8Mc.pfGslmSu',
       t.full_name, t.email, t.phone, r.id, h.id, true, false
FROM (VALUES
    ('admin_bqt', 'ADMIN', 'Nguyễn Văn Quản Trị', 'admin@bluemoon.local', '0901234567', NULL),
    ('bqt_01', 'BQT', 'Ban quản trị tòa nhà', 'bqt@bluemoon.local', '0901234568', NULL),
    ('ketoan_01', 'ACCOUNTANT', 'Trần Thị Thu Trang', 'ketoan@bluemoon.local', '0912345678', NULL),
    ('thuquy_01', 'TREASURER', 'Lê Hoàng Nam', 'thuquy@bluemoon.local', '0923456789', NULL),
    ('cudan_b1204', 'RESIDENT', 'Phạm Minh Tuấn', 'tuan.b1204@bluemoon.local', '0934567890', 'H-B1204-01'),
    ('cudan_a0301', 'RESIDENT', 'Trần Thị Hoa', 'hoa0301@bluemoon.local', '0971111001', 'H-A0301-01'),
    ('cudan_a1503', 'RESIDENT', 'Vũ Mạnh Đức', 'duc1503@bluemoon.local', '0971111004', 'H-A1503-01'),
    ('cudan_b1402', 'RESIDENT', 'Trương Minh Khoa', 'khoa1402@bluemoon.local', '0971111008', 'H-B1402-01'),
    ('cudan_c1201', 'RESIDENT', 'Trần Thanh Nam', 'nam1201@bluemoon.local', '0971111011', 'H-C1201-01'),
    ('cudan_e1001', 'RESIDENT', 'Lý Minh Quang', 'quang1001@bluemoon.local', '0971111015', 'H-E1001-01')
) AS t(username, role_code, full_name, email, phone, hh_code)
JOIN roles r ON r.code = t.role_code
LEFT JOIN households h ON h.household_code = t.hh_code
ON CONFLICT (lower(username)) DO NOTHING;

-- =====================================================================
-- 6. NHÀ CUNG CẤP, KHOẢN THU VÀ LỊCH SỬ ĐƠN GIÁ
-- =====================================================================
INSERT INTO service_providers (name, service_type, contact)
SELECT t.* FROM (VALUES
    ('EVN Hà Nội', 'ELECTRIC', '19001288'),
    ('Nước sạch Viwaco', 'WATER', '19002929')
) AS t(name, service_type, contact)
WHERE NOT EXISTS (SELECT FROM service_providers sp WHERE sp.name = t.name);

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
    ('PHI_DICH_VU', 'Phí dịch vụ chung', 'OTHER', 'PER_HOUSEHOLD', 'hộ', NULL, NULL, 'Phí dịch vụ tiện ích chung (thang máy, bảo vệ, cảnh quan)')
) AS t(code, name, fee_group, method, unit, vehicle_type, provider, description)
JOIN users u ON lower(u.username) = 'ketoan_01'
LEFT JOIN service_providers sp ON sp.name = t.provider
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

-- Hộ H-A0301-01: 55m2 × 7000 = 385000 (QL) + 30000 (VS) + 150000-20000=130000 (DV) + 70000 (xe máy)
-- fee_amount = 635000, discount_amount = 20000, total_due = 615000
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, 55.00, 635000.00, 20000.00, 0.00, 0.00, 615000.00, 0.00, 'UNPAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-A0301-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-10-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

-- Invoice items cho H-A0301-01
INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, qty, uprice, gross, disc, net, 0.00, descr
FROM (VALUES
    ('PHI_QUAN_LY',   55.000, 7000.00, 385000.00,     0.00, 385000.00, '55 m² × 7.000 đ'),
    ('PHI_VE_SINH',    1.000, 30000.00, 30000.00,      0.00,  30000.00, '1 hộ × 30.000 đ'),
    ('PHI_DICH_VU',    1.000, 150000.00, 150000.00, 20000.00, 130000.00, '1 hộ × 150.000 đ (giảm 20.000 đ)'),
    ('PHI_GUI_XEMAY',  1.000, 70000.00, 70000.00,      0.00,  70000.00, '1 xe × 70.000 đ')
) AS t(fee_code, qty, uprice, gross, disc, net, descr)
JOIN invoices inv ON true
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-A0301-01'
JOIN fee_types ft ON ft.code = t.fee_code
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- Hộ H-A1503-01: 85m2 × 7000 = 595000 (QL) + 30000 (VS) + 150000 (DV) + 1200000 (ô tô) + 70000 (xe máy)
-- fee_amount = 2045000, discount_amount = 0, total_due = 2045000
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, 85.00, 2045000.00, 0.00, 0.00, 0.00, 2045000.00, 0.00, 'UNPAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-A1503-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-10-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, qty, uprice, gross, disc, net, 0.00, descr
FROM (VALUES
    ('PHI_QUAN_LY',    85.000,  7000.00, 595000.00,  0.00, 595000.00, '85 m² × 7.000 đ'),
    ('PHI_VE_SINH',     1.000, 30000.00,  30000.00,  0.00,  30000.00, '1 hộ × 30.000 đ'),
    ('PHI_DICH_VU',     1.000, 150000.00, 150000.00, 0.00, 150000.00, '1 hộ × 150.000 đ'),
    ('PHI_GUI_OTO',     1.000, 1200000.00, 1200000.00, 0.00, 1200000.00, '1 ô tô × 1.200.000 đ'),
    ('PHI_GUI_XEMAY',   1.000, 70000.00,  70000.00,  0.00,  70000.00, '1 xe máy × 70.000 đ')
) AS t(fee_code, qty, uprice, gross, disc, net, descr)
JOIN invoices inv ON true
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-A1503-01'
JOIN fee_types ft ON ft.code = t.fee_code
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- Hộ H-B1402-01: 92m2 × 7000 = 644000 (QL) + 0 (VS miễn 100%) + 150000 (DV) + 1200000 (ô tô) + 70000 (xe máy) + 20000 (xe đạp)
-- fee_amount = 2114000, discount_amount = 30000 (VS), total_due = 2084000
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, 92.00, 2114000.00, 30000.00, 0.00, 0.00, 2084000.00, 2084000.00, 'PAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-B1402-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-10-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, qty, uprice, gross, disc, net, net, descr
FROM (VALUES
    ('PHI_QUAN_LY',    92.000,   7000.00, 644000.00,     0.00, 644000.00, '92 m² × 7.000 đ'),
    ('PHI_VE_SINH',     1.000,  30000.00,  30000.00, 30000.00,      0.00, '1 hộ × 30.000 đ (miễn 100%)'),
    ('PHI_DICH_VU',     1.000, 150000.00, 150000.00,     0.00, 150000.00, '1 hộ × 150.000 đ'),
    ('PHI_GUI_OTO',     1.000, 1200000.00, 1200000.00,   0.00, 1200000.00, '1 ô tô × 1.200.000 đ'),
    ('PHI_GUI_XEMAY',   1.000,  70000.00,  70000.00,     0.00,  70000.00, '1 xe máy × 70.000 đ'),
    ('PHI_GUI_XEDAP',   1.000,  20000.00,  20000.00,     0.00,  20000.00, '1 xe đạp × 20.000 đ')
) AS t(fee_code, qty, uprice, gross, disc, net, descr)
JOIN invoices inv ON true
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-B1402-01'
JOIN fee_types ft ON ft.code = t.fee_code
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- Hộ H-C0401-01: 50m2 × 7000 = 350000 → giảm 50% = 175000 (QL) + 30000 (VS) + 150000 (DV) + 70000 (xe máy)
-- fee_amount = 600000, discount_amount = 175000, total_due = 425000, paid 425000 → PAID
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, 50.00, 600000.00, 175000.00, 0.00, 0.00, 425000.00, 425000.00, 'PAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-C0401-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-10-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, qty, uprice, gross, disc, net, paid, descr
FROM (VALUES
    ('PHI_QUAN_LY',   50.000,  7000.00, 350000.00, 175000.00, 175000.00, 175000.00, '50 m² × 7.000 đ (giảm 50%)'),
    ('PHI_VE_SINH',    1.000, 30000.00,  30000.00,      0.00,  30000.00,  30000.00, '1 hộ × 30.000 đ'),
    ('PHI_DICH_VU',    1.000, 150000.00, 150000.00,     0.00, 150000.00, 150000.00, '1 hộ × 150.000 đ'),
    ('PHI_GUI_XEMAY',  1.000, 70000.00,  70000.00,      0.00,  70000.00,  70000.00, '1 xe máy × 70.000 đ')
) AS t(fee_code, qty, uprice, gross, disc, net, paid, descr)
JOIN invoices inv ON true
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-C0401-01'
JOIN fee_types ft ON ft.code = t.fee_code
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- Hộ H-E1001-01: 88m2 × 7000 = 616000 (QL) + 30000 (VS) + 150000 (DV) + 1200000 (ô tô) + 70000 (xe máy) + 20000 (xe đạp)
-- fee_amount = 2086000, discount_amount = 0, total_due = 2086000 → UNPAID
INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, discount_amount, previous_debt, credit_applied, total_due, paid_amount, status)
SELECT bp.id, h.id, a.id, 88.00, 2086000.00, 0.00, 0.00, 0.00, 2086000.00, 0.00, 'UNPAID'
FROM billing_periods bp
JOIN households h ON h.household_code = 'H-E1001-01'
JOIN apartment_occupancies ao ON ao.household_id = h.id AND ao.end_date IS NULL
JOIN apartments a ON a.id = ao.apartment_id
WHERE bp.period_month = DATE '2026-10-01'
ON CONFLICT (billing_period_id, household_id) DO NOTHING;

INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, discount_amount, net_amount, paid_amount, description)
SELECT inv.id, ft.id, qty, uprice, gross, disc, net, 0.00, descr
FROM (VALUES
    ('PHI_QUAN_LY',    88.000,   7000.00,  616000.00, 0.00,  616000.00, '88 m² × 7.000 đ'),
    ('PHI_VE_SINH',     1.000,  30000.00,   30000.00, 0.00,   30000.00, '1 hộ × 30.000 đ'),
    ('PHI_DICH_VU',     1.000, 150000.00,  150000.00, 0.00,  150000.00, '1 hộ × 150.000 đ'),
    ('PHI_GUI_OTO',     1.000, 1200000.00, 1200000.00, 0.00, 1200000.00, '1 ô tô × 1.200.000 đ'),
    ('PHI_GUI_XEMAY',   1.000,  70000.00,   70000.00, 0.00,   70000.00, '1 xe máy × 70.000 đ'),
    ('PHI_GUI_XEDAP',   1.000,  20000.00,   20000.00, 0.00,   20000.00, '1 xe đạp × 20.000 đ')
) AS t(fee_code, qty, uprice, gross, disc, net, descr)
JOIN invoices inv ON true
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN households h ON h.id = inv.household_id AND h.household_code = 'H-E1001-01'
JOIN fee_types ft ON ft.code = t.fee_code
ON CONFLICT (invoice_id, fee_type_id) DO NOTHING;

-- =====================================================================
-- 14. THANH TOÁN (payments) + PHÂN BỔ (payment_allocations) cho hộ B1402
-- =====================================================================
INSERT INTO payments (receipt_no, household_id, paid_at, amount, allocated_amount, credit_amount, method, reference_no, collected_by, status, note)
SELECT 'BL' || lpad(next_document_no('RECEIPT')::text, 8, '0'),
       h.id, TIMESTAMPTZ '2026-10-15 10:30:00+07', 2084000.00, 2084000.00, 0.00,
       'BANK_TRANSFER', 'VCB-2026-10-88801', u.id, 'VALID', 'Thanh toán toàn bộ kỳ 10/2026 qua chuyển khoản'
FROM households h
JOIN users u ON lower(u.username) = 'thuquy_01'
WHERE h.household_code = 'H-B1402-01'
AND NOT EXISTS (
    SELECT 1 FROM payments p WHERE p.household_id = h.id AND p.amount = 2084000.00 AND p.status = 'VALID'
);

-- Phân bổ thanh toán cho từng invoice_item của B1402
INSERT INTO payment_allocations (payment_id, invoice_item_id, amount)
SELECT p.id, ii.id, ii.net_amount
FROM payments p
JOIN households h ON h.id = p.household_id AND h.household_code = 'H-B1402-01'
JOIN invoices inv ON inv.household_id = h.id
JOIN billing_periods bp ON bp.id = inv.billing_period_id AND bp.period_month = DATE '2026-10-01'
JOIN invoice_items ii ON ii.invoice_id = inv.id
WHERE p.status = 'VALID' AND p.amount = 2084000.00
  AND ii.net_amount > 0
  AND NOT EXISTS (
    SELECT 1 FROM payment_allocations pa WHERE pa.payment_id = p.id AND pa.invoice_item_id = ii.id
);

-- Thanh toán phí bắt buộc cho hộ C0401
INSERT INTO payments (receipt_no, household_id, paid_at, amount, allocated_amount, credit_amount, method, collected_by, status, note)
SELECT 'BL' || lpad(next_document_no('RECEIPT')::text, 8, '0'),
       h.id, TIMESTAMPTZ '2026-10-18 14:00:00+07', 425000.00, 425000.00, 0.00,
       'CASH', u.id, 'VALID', 'Đã nộp đủ phí bắt buộc'
FROM households h
JOIN users u ON lower(u.username) = 'thuquy_01'
WHERE h.household_code = 'H-C0401-01'
AND NOT EXISTS (
    SELECT 1 FROM payments p WHERE p.household_id = h.id AND p.amount = 425000.00 AND p.status = 'VALID'
);

-- =====================================================================
INSERT INTO payment_allocations (payment_id, invoice_item_id, amount)
SELECT p.id, ii.id, ii.paid_amount
FROM payments p JOIN households h ON h.id = p.household_id
JOIN invoices i ON i.household_id = h.id
JOIN billing_periods bp ON bp.id = i.billing_period_id
JOIN invoice_items ii ON ii.invoice_id = i.id
WHERE h.household_code = 'H-C0401-01' AND bp.period_month = DATE '2026-10-01'
  AND p.amount = 425000 AND p.status = 'VALID' AND ii.paid_amount > 0
ON CONFLICT DO NOTHING;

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
      AND ((h.household_code = 'H-B1402-01' AND p.amount = 2084000)
        OR (h.household_code = 'H-C0401-01' AND p.amount = 425000 AND b.service_type = 'ELECTRIC'))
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
INSERT INTO donations (campaign_id, household_id, voucher_no, amount, donated_at, method, collected_by, status, note)
SELECT dc.id, h.id,
       'QT' || lpad(next_document_no('DONATION')::text, 8, '0'),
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
    SELECT 1 FROM donations d WHERE d.campaign_id = dc.id AND d.household_id = h.id AND d.status = 'VALID'
);

-- Đóng góp Quỹ Khuyến học
INSERT INTO donations (campaign_id, household_id, voucher_no, amount, donated_at, method, collected_by, status, note)
SELECT dc.id, h.id,
       'QT' || lpad(next_document_no('DONATION')::text, 8, '0'),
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
    SELECT 1 FROM donations d WHERE d.campaign_id = dc.id AND d.household_id = h.id AND d.status = 'VALID'
);

-- =====================================================================
-- 16. NHẬT KÝ KIỂM TOÁN MẪU (audit_logs)
-- =====================================================================
INSERT INTO audit_logs (user_id, action, entity_type, entity_id, old_value, new_value, reason, ip_address, created_at)
SELECT u.id, action_text, entity, eid, old_val::jsonb, new_val::jsonb, reason_text, '192.168.1.100'::inet, ts::timestamptz
FROM (VALUES
    ('admin_bqt',  'LOGIN',              'User',      NULL, NULL, '{"username":"admin_bqt"}', NULL,                     '2026-10-01 08:00:00+07'),
    ('ketoan_01',  'LOGIN',              'User',      NULL, NULL, '{"username":"ketoan_01"}', NULL,                     '2026-10-02 08:30:00+07'),
    ('ketoan_01',  'CREATE_BILLING',     'BillingPeriod', NULL, NULL, '{"period":"2026-10-01","status":"OPEN"}', 'Tạo kỳ thu tháng 10/2026', '2026-10-02 09:00:00+07'),
    ('bqt_01',  'CREATE_EXEMPTION',   'FeeExemption', NULL, NULL, '{"household":"H-C0401-01","fee":"PHI_QUAN_LY","discount":"50%"}', 'Duyệt miễn giảm cho hộ nghèo', '2026-10-03 10:00:00+07'),
    ('thuquy_01',  'LOGIN',              'User',      NULL, NULL, '{"username":"thuquy_01"}', NULL,                     '2026-10-15 10:00:00+07'),
    ('thuquy_01',  'CREATE_PAYMENT',     'Payment',   NULL, NULL, '{"household":"H-B1402-01","amount":2084000}', 'Thu tiền chuyển khoản', '2026-10-15 10:30:00+07'),
    ('thuquy_01',  'CREATE_PAYMENT',     'Payment',   NULL, NULL, '{"household":"H-C0401-01","amount":425000}', 'Thu tiền mặt một phần', '2026-10-18 14:00:00+07'),
    ('bqt_01',  'CREATE_TEMP_RES',    'TempResidence', NULL, NULL, '{"household":"H-A0702-01","name":"Nguyễn Văn Khách"}', 'Đăng ký tạm trú', '2026-10-01 09:30:00+07'),
    ('bqt_01',  'CREATE_TEMP_ABS',    'TempAbsence', NULL, NULL, '{"resident":"Bùi Quang Hà","dest":"TP.HCM"}', 'Đăng ký tạm vắng', '2026-11-01 08:00:00+07'),
    ('cudan_b1204','LOGIN',              'User',      NULL, NULL, '{"username":"cudan_b1204"}', NULL,                   '2026-10-20 19:00:00+07')
) AS t(uname, action_text, entity, eid, old_val, new_val, reason_text, ts)
JOIN users u ON lower(u.username) = t.uname
WHERE NOT EXISTS (
    SELECT 1 FROM audit_logs l
    WHERE l.user_id = u.id AND l.action = t.action_text AND l.created_at = t.ts::timestamptz
);

-- =====================================================================
-- 17. LỊCH SỬ SAO LƯU MẪU (backup_jobs)
-- =====================================================================
INSERT INTO backup_jobs (status, requested_at, finished_at, size_bytes, file_path)
SELECT t.status, t.requested_at, t.finished_at, t.size_bytes, t.file_path
FROM (VALUES
    ('SUCCEEDED', TIMESTAMPTZ '2026-10-01 02:00:00+07', TIMESTAMPTZ '2026-10-01 02:03:15+07', 52428800, '/backups/bluemoon_20261001_020000.sql.gz'),
    ('SUCCEEDED', TIMESTAMPTZ '2026-10-15 02:00:00+07', TIMESTAMPTZ '2026-10-15 02:04:22+07', 55574528, '/backups/bluemoon_20261015_020000.sql.gz'),
    ('SUCCEEDED', TIMESTAMPTZ '2026-11-01 02:00:00+07', TIMESTAMPTZ '2026-11-01 02:03:50+07', 58720256, '/backups/bluemoon_20261101_020000.sql.gz'),
    ('SUCCEEDED', TIMESTAMPTZ '2026-11-15 02:00:00+07', TIMESTAMPTZ '2026-11-15 02:05:10+07', 61865984, '/backups/bluemoon_20261115_020000.sql.gz')
) AS t(status, requested_at, finished_at, size_bytes, file_path)
WHERE NOT EXISTS (SELECT 1 FROM backup_jobs b WHERE b.file_path = t.file_path);

-- 18. Bổ sung căn số 05 từ tầng 3 đến 17. Tòa D có thêm tầng 18
-- vì mục 1 có 4 căn tòa D và 5 căn ở mỗi tòa còn lại.
-- Chỉ gán hộ và chủ hộ cho căn vừa tạo để giữ nguyên dữ liệu khi chạy lại.
WITH units AS (
    SELECT tower || lpad(level_no::text, 2, '0') || '05' AS code,
           level_no, row_number() OVER (ORDER BY tower, level_no)::int AS n
    FROM (VALUES ('A',17), ('B',17), ('C',17), ('D',18), ('E',17)) AS towers(tower, last_floor)
    CROSS JOIN LATERAL generate_series(3, last_floor) AS floors(level_no)
), new_apartments AS (
    INSERT INTO apartments (code, address, floor, area_m2)
    SELECT code, 'Căn ' || code || ', Chung cư BlueMoon', level_no,
           (ARRAY[48.50, 56.00, 63.50, 72.00, 81.50, 92.00])[1 + (n - 1) % 6]
    FROM units
    ON CONFLICT (code) DO NOTHING
    RETURNING id, code
), new_households AS (
    INSERT INTO households (household_code, contact_phone, contact_email)
    SELECT 'H-' || code || '-01', '097222' || lpad(n::text, 4, '0'),
           lower(code) || '@bluemoon.local'
    FROM new_apartments JOIN units USING (code)
    RETURNING id, household_code, contact_phone, contact_email
), assigned AS (
    SELECT a.id AS apartment_id, h.id AS household_id, h.contact_phone, h.contact_email, u.n
    FROM new_apartments a JOIN units u USING (code)
    JOIN new_households h ON h.household_code = 'H-' || a.code || '-01'
), occupied AS (
    INSERT INTO apartment_occupancies (apartment_id, household_id, start_date)
    SELECT apartment_id, household_id, DATE '2025-01-01' + n * 5 FROM assigned
)
INSERT INTO residents (household_id, full_name, date_of_birth, gender, cccd,
                       phone, email, relationship_to_head, is_head)
SELECT household_id,
       (ARRAY['Nguyễn','Trần','Lê','Phạm','Hoàng','Đỗ','Bùi','Vũ','Đặng','Phan'])[1 + (n - 1) / 8]
       || ' ' || (ARRAY['Minh Quân','Thu Hà','Đức Anh','Thanh Mai','Hoàng Nam','Ngọc Lan','Quang Huy','Khánh Linh'])[1 + (n - 1) % 8],
       DATE '1975-01-01' + n * 127, CASE WHEN n % 2 = 1 THEN 'NAM' ELSE 'NU' END,
       '99900000' || lpad(n::text, 4, '0'), contact_phone, contact_email, 'Chủ hộ', true
FROM assigned;

COMMIT;
