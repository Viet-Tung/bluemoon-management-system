-- Chạy sau generate_load_data.py với quy mô mặc định. Đo riêng tầng PostgreSQL.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL client_min_messages = notice;
SET LOCAL plpgsql.check_asserts = on;
DO $$
DECLARE
    started timestamptz;
    elapsed interval;
    matches integer;
    period_id bigint;
    fee_id bigint;
    price numeric;
BEGIN
    ASSERT (SELECT count(*) FROM apartments) = 1000, 'Cần đúng 1.000 căn';
    ASSERT (SELECT count(*) FROM households) = 1000, 'Cần đúng 1.000 hộ';
    ASSERT (SELECT count(*) FROM residents WHERE NOT is_deleted) = 5000, 'Cần 5.000 nhân khẩu';
    ASSERT (SELECT count(DISTINCT apartment_id) FROM v_household_overview
            WHERE status = 'ACTIVE' AND head_resident_id IS NOT NULL
              AND household_code = 'H-' || apartment_code AND member_count = 5) = 1000,
           'Mỗi hộ phải có một căn, chủ hộ và tổng cộng 5 thành viên';

    started := clock_timestamp();
    SELECT count(*) INTO matches FROM residents
    WHERE NOT is_deleted AND lower(full_name) LIKE lower('%Nguyễn%');
    elapsed := clock_timestamp() - started;
    RAISE NOTICE 'Tìm kiếm trên 5.000 nhân khẩu: %, % kết quả', elapsed, matches;
    ASSERT matches > 0 AND matches < 5000, 'Kết quả tra cứu tên không hợp lệ';
    ASSERT elapsed <= interval '1 second', 'Truy vấn tên quá 1 giây';

    started := clock_timestamp();
    INSERT INTO billing_periods (period_month, name, due_date)
    VALUES (DATE '2026-12-01', 'Thử tải', DATE '2026-12-20') RETURNING id INTO period_id;
    SELECT f.id, r.unit_price INTO STRICT fee_id, price
    FROM fee_types f JOIN fee_rates r ON r.fee_type_id = f.id
    WHERE f.code = 'LT_MANAGEMENT' AND r.effective_from <= DATE '2026-12-01'
      AND (r.effective_to IS NULL OR r.effective_to >= DATE '2026-12-01');
    ASSERT price = 7000;
    WITH issued AS (
        INSERT INTO invoices (billing_period_id, household_id, apartment_id, apartment_area, fee_amount, total_due)
        SELECT period_id, h.id, a.id, a.area_m2, a.area_m2 * price, a.area_m2 * price
        FROM households h JOIN apartment_occupancies o ON o.household_id = h.id AND o.end_date IS NULL
        JOIN apartments a ON a.id = o.apartment_id
        WHERE h.status = 'ACTIVE' AND a.status = 'ACTIVE'
        RETURNING id, apartment_area, fee_amount
    )
    INSERT INTO invoice_items (invoice_id, fee_type_id, quantity, unit_price, gross_amount, net_amount)
    SELECT id, fee_id, apartment_area, price, fee_amount, fee_amount FROM issued;
    GET DIAGNOSTICS matches = ROW_COUNT;
    elapsed := clock_timestamp() - started;
    RAISE NOTICE 'Tạo % giấy báo phí quản lý: %', matches, elapsed;
    ASSERT matches = 1000 AND elapsed <= interval '10 seconds', 'Cần tạo 1.000 giấy báo trong 10 giây';
    ASSERT (SELECT count(*) FROM v_household_debt) = 1000;
    ASSERT (SELECT sum(total_debt) FROM v_household_debt) = (SELECT sum(area_m2) * price FROM apartments);
END $$;
ROLLBACK;
