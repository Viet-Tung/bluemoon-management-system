-- Chạy bằng psql trên DB PostgreSQL thử nghiệm trống. Seed demo tự COMMIT.
\set ON_ERROR_STOP on
SET plpgsql.check_asserts = on;

\ir ../01_schema.sql
\ir ../../backend/sql/seed_demo_data.sql

DO $$
BEGIN
    ASSERT (SELECT count(DISTINCT role_id) FROM users WHERE is_active) = 5,
           'Thiếu tài khoản demo cho một hoặc nhiều vai trò';
    ASSERT (SELECT count(*) FROM users) = 98, 'Cần 4 tài khoản nhân sự và 94 tài khoản cư dân';
    ASSERT (SELECT count(*) FROM fee_types) = 9, 'Thiếu loại phí';
    ASSERT (SELECT count(*) FROM fee_rates) = 10, 'Thiếu lịch sử đơn giá';
    ASSERT (SELECT count(*) FROM billing_periods) = 3, 'Thiếu kỳ thu';
    ASSERT (SELECT count(*) FROM invoices) = 95, 'Thiếu giấy báo tháng 9 hoặc tháng 10';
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

    ASSERT EXISTS (SELECT FROM users u JOIN roles r ON r.id = u.role_id
                   WHERE u.username = 'admin_01' AND r.code = 'ADMIN' AND u.is_active);
    ASSERT NOT EXISTS (
        SELECT FROM v_household_overview h WHERE h.status = 'ACTIVE' AND NOT EXISTS (
            SELECT FROM users u JOIN roles r ON r.id = u.role_id
            WHERE u.household_id = h.household_id AND r.code = 'RESIDENT' AND u.is_active
              AND u.username = 'cudan_' || lower(h.apartment_code) AND u.full_name = h.head_name
        )
    ), 'Hộ thiếu tài khoản đại diện đúng chủ hộ';
    ASSERT NOT EXISTS (SELECT FROM backup_jobs), 'Không tạo bản sao lưu giả';
    ASSERT (SELECT count(*) FROM audit_logs) = 10;
    ASSERT NOT EXISTS (
        SELECT FROM audit_logs l WHERE l.entity_id IS NULL OR NOT CASE
            WHEN (l.action, l.entity_type) = ('LOGIN', 'USER') THEN l.entity_id = l.user_id::text
            WHEN (l.action, l.entity_type) = ('CREATE_BILLING_PERIOD', 'BILLING_PERIOD')
                THEN EXISTS (SELECT FROM billing_periods WHERE id::text = l.entity_id)
            WHEN (l.action, l.entity_type) = ('CREATE_EXEMPTION', 'FEE_EXEMPTION')
                THEN EXISTS (SELECT FROM fee_exemptions WHERE id::text = l.entity_id)
            WHEN (l.action, l.entity_type) = ('CREATE_PAYMENT', 'PAYMENT')
                THEN EXISTS (SELECT FROM payments WHERE id::text = l.entity_id
                             AND amount = (l.new_value->>'amount')::numeric)
            WHEN (l.action, l.entity_type) = ('CREATE_TEMPORARY_STAY', 'TEMPORARY_RESIDENCE')
                THEN EXISTS (SELECT FROM temporary_residences WHERE id::text = l.entity_id)
            WHEN (l.action, l.entity_type) = ('CREATE_TEMPORARY_ABSENCE', 'TEMPORARY_ABSENCE')
                THEN EXISTS (SELECT FROM temporary_absences WHERE id::text = l.entity_id)
            ELSE false END
    ), 'Mã hoặc liên kết nhật ký không hợp lệ';

    ASSERT (SELECT count(*) FROM invoices i JOIN billing_periods b ON b.id = i.billing_period_id
            WHERE b.period_month = '2026-10-01' AND b.status = 'OPEN') = 94;
    ASSERT NOT EXISTS (
        SELECT FROM invoices i JOIN billing_periods b ON b.id = i.billing_period_id
        JOIN invoice_items ii ON ii.invoice_id = i.id JOIN fee_types f ON f.id = ii.fee_type_id
        WHERE f.is_pass_through OR NOT f.is_mandatory OR NOT EXISTS (
            SELECT FROM fee_rates r WHERE r.fee_type_id = f.id AND r.unit_price = ii.unit_price
              AND r.effective_from <= b.period_month AND (r.effective_to IS NULL OR r.effective_to >= b.period_month)
        )
    ), 'Thu hộ lẫn với phí bắt buộc hoặc sai đơn giá khi phát hành';
    ASSERT NOT EXISTS (
        SELECT FROM invoices i LEFT JOIN invoice_items ii ON ii.invoice_id = i.id GROUP BY i.id
        HAVING sum(ii.gross_amount) IS DISTINCT FROM i.fee_amount
            OR sum(ii.discount_amount) IS DISTINCT FROM i.discount_amount
            OR sum(ii.paid_amount) IS DISTINCT FROM i.paid_amount
            OR sum(ii.credit_applied) IS DISTINCT FROM i.credit_applied
    ), 'Tổng giấy báo khác chi tiết';
    ASSERT EXISTS (
        SELECT FROM invoices i JOIN households h ON h.id = i.household_id
        JOIN billing_periods b ON b.id = i.billing_period_id JOIN v_household_debt d ON d.household_id = h.id
        WHERE h.household_code = 'H-A0502-01' AND b.period_month = '2026-10-01'
          AND i.previous_debt = 514000 AND i.total_due = 1268000 AND d.total_debt = i.total_due
    ), 'Nợ tháng 09 của A0502 phải được cộng đúng một lần';
    ASSERT (SELECT count(DISTINCT idempotency_key) FROM donations) = 8;
    ASSERT (SELECT count(*) FROM payments) = 2;
    ASSERT EXISTS (
        SELECT FROM invoices i JOIN billing_periods b ON b.id = i.billing_period_id
        WHERE b.period_month = '2026-10-01' GROUP BY b.id
        HAVING sum(i.fee_amount) = 77689500 AND sum(i.discount_amount) = 544250
           AND sum(i.total_due) = 77659250 AND sum(i.paid_amount) = 2809000
    ), 'Sai tổng phí, miễn giảm, phải nộp hoặc đã thu tháng 10';
    ASSERT NOT EXISTS (
        SELECT FROM payments p LEFT JOIN payment_allocations a ON a.payment_id = p.id
        GROUP BY p.id HAVING sum(a.amount) IS DISTINCT FROM p.allocated_amount
    ), 'Sai phân bổ biên lai';
    ASSERT NOT EXISTS (
        SELECT FROM invoice_items ii LEFT JOIN payment_allocations a ON a.invoice_item_id = ii.id
        GROUP BY ii.id HAVING coalesce(sum(a.amount), 0) <> ii.paid_amount
    ), 'Phân bổ không khớp số tiền đã thu';
    ASSERT EXISTS (
        SELECT FROM household_credit_ledger l JOIN payments p ON p.id = l.payment_id
        WHERE l.household_id = p.household_id AND l.entry_type = 'OVERPAYMENT'
          AND l.amount = p.credit_amount AND l.amount = 25000
    ), 'Thiếu liên kết số dư có với biên lai nộp thừa';
    ASSERT (SELECT count(*) FROM provider_settlements) = 2;
    ASSERT NOT EXISTS (
        SELECT FROM provider_settlements s WHERE s.total_collected IS DISTINCT FROM (
            SELECT sum(p.amount) FROM utility_payments p WHERE p.provider_id = s.provider_id
              AND p.billing_month = s.billing_month AND p.status = 'VALID'
        )
    ), 'Sai số tiền đối soát theo nhà cung cấp';
    ASSERT EXISTS (SELECT FROM profile_change_requests c JOIN users u ON u.id = c.requested_by
                   WHERE c.status = 'PENDING' AND u.household_id = c.household_id);
    ASSERT (SELECT count(*) FROM residency_events WHERE event_type IN ('TAM_TRU', 'TAM_VANG')) = 2;
    ASSERT EXISTS (SELECT FROM utility_subscriptions s JOIN fee_types f ON f.id = s.fee_type_id
                   WHERE s.status = 'ACTIVE' AND s.provider_id = f.provider_id AND f.is_pass_through);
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
