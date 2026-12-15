-- Chạy bằng psql trên DB PostgreSQL thử nghiệm trống. Seed demo tự COMMIT.
\set ON_ERROR_STOP on
SET plpgsql.check_asserts = on;

\ir ../01_schema.sql
\ir ../../backend/sql/seed_demo_data.sql

DO $$
BEGIN
    ASSERT (SELECT count(DISTINCT role_id) FROM users WHERE is_active) = 5,
           'Thiếu tài khoản demo cho một hoặc nhiều vai trò';
    ASSERT (SELECT count(*) FROM users) = 10, 'Cần 4 tài khoản nhân sự và 6 tài khoản cư dân';
    ASSERT (SELECT count(*) FROM fee_types) = 8, 'Thiếu loại phí';
    ASSERT (SELECT count(*) FROM fee_rates) = 9, 'Thiếu lịch sử đơn giá';
    ASSERT (SELECT count(*) FROM billing_periods) = 3, 'Thiếu kỳ thu';
    ASSERT (SELECT count(*) FROM invoices) = 6, 'Thiếu giấy báo tháng 9 hoặc tháng 10';
    ASSERT (SELECT count(*) FROM utility_bills) = 32, 'Thiếu hóa đơn thu hộ';
    ASSERT (SELECT count(*) FROM utility_bills b JOIN utility_readings r ON r.id = b.reading_id
            WHERE b.consumption = r.consumption
              AND b.tier_breakdown IS NOT DISTINCT FROM r.tier_breakdown) = 32,
           'Snapshot hóa đơn demo không khớp chỉ số khi phát hành';
    ASSERT (SELECT sum(paid_amount) FROM utility_bills) = 1335000, 'Sai tổng thu hộ';
    ASSERT (SELECT count(*) FROM apartments) = 100, 'Cần đúng 100 căn sau khi nạp demo';
    ASSERT NOT EXISTS (
        SELECT tower FROM unnest(ARRAY['A','B','C','D','E']) AS t(tower)
        WHERE (SELECT count(*) FROM apartments WHERE left(code, 1) = tower) <> 20
    ), 'Mỗi tòa A–E cần đúng 20 căn';
    ASSERT (SELECT count(*) FROM households) = 94, 'Cần 94 hộ gia đình';
    ASSERT (SELECT count(*) FROM residents WHERE NOT is_deleted) = 121, 'Cần 121 nhân khẩu';
    ASSERT (SELECT count(DISTINCT apartment_id) FROM v_household_overview
            WHERE head_resident_id IS NOT NULL) = 94, 'Mỗi hộ cần có căn và chủ hộ';
    ASSERT (SELECT count(*) FROM v_household_overview
            WHERE right(apartment_code, 2) = '05'
              AND household_code = 'H-' || apartment_code || '-01'
              AND member_count = 1 AND head_resident_id IS NOT NULL) = 76,
           'Kiểm tra liên kết của 76 căn sinh thêm';
    ASSERT EXISTS (
        SELECT FROM apartments a WHERE a.code = 'C0901' AND a.status = 'ACTIVE'
        AND NOT EXISTS (SELECT FROM apartment_occupancies o
                        WHERE o.apartment_id = a.id AND o.end_date IS NULL)
    ), 'Giữ C0901 trống để kiểm thử chuyển nhượng';
END $$;

-- So sánh cả nội dung hàng, kể cả nhật ký, lịch sử sao lưu và bộ đếm chứng từ.
-- Sequence identity có thể tăng do ON CONFLICT, không thuộc dữ liệu bảng.
CREATE FUNCTION pg_temp.demo_rows(tbl regclass) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE snapshot jsonb;
BEGIN
    EXECUTE format('SELECT jsonb_agg(to_jsonb(r) ORDER BY to_jsonb(r)) FROM %s r', tbl)
        INTO snapshot;
    RETURN snapshot;
END $$;

CREATE TEMP TABLE first_run AS
SELECT oid::regclass AS tbl, pg_temp.demo_rows(oid::regclass) AS snapshot
FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r';

\ir ../../backend/sql/seed_demo_data.sql

DO $$
DECLARE original record;
BEGIN
    FOR original IN SELECT * FROM first_run LOOP
        ASSERT pg_temp.demo_rows(original.tbl) IS NOT DISTINCT FROM original.snapshot,
               format('Chạy lại seed demo làm thay đổi bảng %s', original.tbl);
    END LOOP;
END $$;

\ir test_database_constraints.sql
