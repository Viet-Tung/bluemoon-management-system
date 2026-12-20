-- Chạy trên DB thử nghiệm sau seed_demo_data hoặc sau cả hai seed Sprint.
BEGIN;
DO $$
DECLARE
    h bigint;
    collector bigint;
    bill bigint;
    payment bigint;
    before_debt numeric;
    counters jsonb;
    backup_id bigint;
    campaign bigint;
    voluntary_id bigint;
    subscription bigint;
    reading bigint;
    tiers jsonb := '[{"tier_order":1,"from_qty":0,"quantity":5,"unit_price":20,"amount":100}]';
BEGIN
    ASSERT (SELECT count(*) FROM pg_tables WHERE schemaname = 'public') = 33;
    ASSERT (SELECT count(*) FROM roles WHERE code IN ('ADMIN','BQT','ACCOUNTANT','TREASURER','RESIDENT')) = 5;
    SELECT id INTO STRICT h FROM households WHERE household_code = 'H-A0502-01';
    SELECT id INTO STRICT collector FROM users WHERE username = 'thuquy_01';
    SELECT total_debt INTO STRICT before_debt FROM v_household_debt WHERE household_id = h;
    -- Sprint chỉ có kỳ 09. Demo có cả kỳ 10, không cộng lại previous_debt.
    ASSERT before_debt = 514000 + coalesce((
        SELECT i.fee_amount - i.discount_amount FROM invoices i
        JOIN billing_periods b ON b.id = i.billing_period_id
        WHERE i.household_id = h AND b.period_month = DATE '2026-10-01'
    ), 0);
    INSERT INTO backup_jobs DEFAULT VALUES RETURNING id INTO backup_id;
    ASSERT (SELECT job_type = 'BACKUP' AND trigger_type = 'MANUAL' FROM backup_jobs WHERE id = backup_id);
    INSERT INTO backup_jobs(job_type, source_backup_id) VALUES ('RESTORE', backup_id);
    BEGIN
        UPDATE backup_jobs SET job_type = 'COPY' WHERE id = backup_id;
        RAISE EXCEPTION 'Cho phép loại tác vụ không hợp lệ';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        UPDATE backup_jobs SET trigger_type = 'AUTO' WHERE id = backup_id;
        RAISE EXCEPTION 'Cho phép nguồn kích hoạt không hợp lệ';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO backup_jobs(job_type, source_backup_id) VALUES ('RESTORE', -1);
        RAISE EXCEPTION 'Cho phép tham chiếu bản sao không tồn tại';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
    INSERT INTO residents(household_id, full_name, date_of_birth, gender, no_cccd_reason, permanent_address)
    VALUES (h, 'Kiểm thử', '2022-01-01', 'NU', 'Chưa cấp', 'Hà Nội');
    INSERT INTO billing_periods(period_month, name, due_date)
    VALUES ('2040-01-01', 'Kỳ thử', '2040-01-20');
    ASSERT (SELECT cycle = 'MONTHLY' FROM billing_periods WHERE period_month = '2040-01-01');
    UPDATE billing_periods SET cycle = 'QUARTERLY' WHERE period_month = '2040-01-01';
    UPDATE billing_periods SET cycle = 'YEARLY' WHERE period_month = '2040-01-01';
    BEGIN
        UPDATE billing_periods SET cycle = 'WEEKLY' WHERE period_month = '2040-01-01';
        RAISE EXCEPTION 'Cho phép chu kỳ không hợp lệ';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO billing_periods(period_month, name) VALUES ('2040-02-01', 'Thiếu hạn');
        RAISE EXCEPTION 'Cho phép thiếu hạn nộp';
    EXCEPTION WHEN not_null_violation THEN NULL;
    END;
    ASSERT (SELECT is_mandatory FROM fee_types WHERE code = 'PHI_QUAN_LY');
    INSERT INTO fee_types(code, name, fee_group, calc_method, unit_label, is_mandatory)
    VALUES ('TEST-FUND', 'Quỹ tự nguyện', 'OTHER', 'PER_HOUSEHOLD', 'hộ', false)
    RETURNING id INTO voluntary_id;
    BEGIN
        INSERT INTO invoice_items(invoice_id, fee_type_id, quantity, unit_price, gross_amount, net_amount)
        SELECT id, voluntary_id, 1, 100, 100, 100 FROM invoices WHERE household_id = h LIMIT 1;
        RAISE EXCEPTION USING ERRCODE = 'P0004', MESSAGE = 'Cho phép tính quỹ vào giấy báo';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    INSERT INTO backup_policies(storage_target) VALUES ('test');
    BEGIN
        UPDATE backup_policies SET retention_days = 29;
        RAISE EXCEPTION 'Cho phép giữ bản sao dưới 30 ngày';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO apartments (code, floor, area_m2) VALUES ('NO-ADDRESS', 1, 50);
        RAISE EXCEPTION 'Cho phép thiếu địa chỉ';
    EXCEPTION WHEN not_null_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO donation_campaigns(code,name,start_date) VALUES ('TEST','Kiểm thử',current_date);
        RAISE EXCEPTION 'Cho phép thiếu ngày kết thúc';
    EXCEPTION WHEN not_null_violation THEN NULL;
    END;
    INSERT INTO fee_exemptions(household_id,fee_type_id,discount_type,discount_value,reason,valid_from)
    SELECT h,id,'PERCENT',20,'test-ssot',current_date FROM fee_types WHERE code = 'PHI_QUAN_LY';
    ASSERT (SELECT status = 'PENDING' FROM fee_exemptions WHERE reason = 'test-ssot');
    INSERT INTO vehicles(household_id, vehicle_type) VALUES (h,'BICYCLE'),(h,'BICYCLE');
    BEGIN
        INSERT INTO vehicles(household_id, vehicle_type) VALUES (h,'CAR');
        RAISE EXCEPTION 'Cho phép ô tô thiếu biển số';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    INSERT INTO temporary_residences(household_id, apartment_id, full_name, permanent_address, no_cccd_reason, start_date, end_date)
    SELECT h, id, 'Kiểm thử', 'Hà Nội', 'Chưa cấp', current_date, current_date + 1 FROM apartments WHERE code = 'A0502';
    BEGIN
        UPDATE temporary_residences SET no_cccd_reason = ' ' WHERE full_name = 'Kiểm thử';
        RAISE EXCEPTION 'Thiếu CCCD và lý do';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    INSERT INTO fee_types(code,name,fee_group,calc_method,unit_label,is_pass_through)
    VALUES ('TEST-TIER','Bậc thang','UTILITY','METERED','kWh',true);
    INSERT INTO fee_rates(fee_type_id, tier_rates, effective_from)
    SELECT id, '[{"tier_order":1,"from_qty":0,"unit_price":2000}]', current_date
    FROM fee_types WHERE code = 'TEST-TIER';
    BEGIN
        UPDATE fee_rates SET unit_price = 5 WHERE tier_rates IS NOT NULL;
        RAISE EXCEPTION 'Đồng thời đồng giá và bậc thang';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- Cùng dữ liệu điện tháng 9 trong seed demo, Sprint và DB nâng cấp từ 28 bảng.
    ASSERT EXISTS (
        SELECT FROM utility_bills b JOIN utility_readings r ON r.id = b.reading_id
        WHERE b.household_id = h AND b.billing_month = '2026-09-01'
          AND b.consumption = 120 AND b.consumption = r.consumption AND b.tier_breakdown IS NULL
    ), 'Thiếu snapshot điện đồng giá';

    INSERT INTO service_providers(name, service_type) VALUES ('Internet thử nghiệm', 'INTERNET');
    BEGIN
        INSERT INTO service_providers(name, service_type, is_active)
        VALUES ('  INTERNET thử nghiệm  ', 'OTHER', false);
        RAISE EXCEPTION 'Cho phép trùng tên nhà cung cấp sau chuẩn hóa';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;

    INSERT INTO donation_campaigns(code, name, start_date, end_date)
    VALUES ('TEST-KEY', 'Thử khóa', current_date, current_date + 1) RETURNING id INTO campaign;
    INSERT INTO donations(campaign_id, household_id, amount, method, collected_by, idempotency_key)
    VALUES (campaign, h, 100, 'CASH', collector, NULL),
           (campaign, h, 200, 'CASH', collector, NULL),
           (campaign, h, 300, 'CASH', collector, 'test-donation-01');
    BEGIN
        INSERT INTO donations(campaign_id, household_id, amount, method, collected_by, idempotency_key)
        VALUES (campaign, h, 400, 'CASH', collector, 'test-donation-01');
        RAISE EXCEPTION 'Cho phép tạo hai phiếu cùng khóa';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;

    INSERT INTO fee_types(code, name, fee_group, calc_method, unit_label, is_pass_through, provider_id)
    SELECT 'TEST-NET', 'Internet', 'UTILITY', 'PER_HOUSEHOLD', 'hộ', true, id
    FROM service_providers WHERE name = 'Internet thử nghiệm';
    INSERT INTO utility_subscriptions(household_id, provider_id, fee_type_id, package_name,
                                      monthly_fee, effective_from, created_by, updated_at)
    SELECT h, provider_id, id, 'Gói A', 200000, '2040-01-01', collector, '2000-01-01'
    FROM fee_types WHERE code = 'TEST-NET' RETURNING id INTO STRICT subscription;
    INSERT INTO utility_bills(household_id, provider_id, fee_type_id, service_type, billing_month,
                              subscription_id, amount)
    SELECT h, provider_id, fee_type_id, 'INTERNET', '2040-01-01', id, monthly_fee
    FROM utility_subscriptions WHERE id = subscription RETURNING id INTO STRICT bill;
    UPDATE utility_subscriptions SET package_name = 'Gói B' WHERE id = subscription;
    ASSERT (SELECT updated_at = now() AND created_by = collector FROM utility_subscriptions WHERE id = subscription);
    ASSERT (SELECT package_name = 'Gói A' AND consumption IS NULL AND tier_breakdown IS NULL
            FROM utility_bills WHERE id = bill);
    BEGIN
        UPDATE utility_subscriptions SET created_by = -1 WHERE id = subscription;
        RAISE EXCEPTION 'Cho phép người tạo gói không tồn tại';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
    -- Hóa đơn lịch sử có thể không có liên kết tới chỉ số hoặc gói cước.
    INSERT INTO utility_bills(household_id, provider_id, fee_type_id, service_type, billing_month, amount)
    SELECT h, provider_id, id, 'ELECTRIC', '2040-01-01', 100 FROM fee_types WHERE code = 'TIEN_DIEN'
    RETURNING id INTO STRICT bill;
    ASSERT (SELECT package_name IS NULL AND consumption IS NULL AND tier_breakdown IS NULL
            FROM utility_bills WHERE id = bill);
    BEGIN
        UPDATE utility_bills SET consumption = -1 WHERE id = bill;
        RAISE EXCEPTION 'Cho phép mức tiêu thụ âm';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        UPDATE utility_bills SET tier_breakdown = '{}' WHERE id = bill;
        RAISE EXCEPTION 'Cho phép chi tiết bậc thang không phải mảng';
    EXCEPTION WHEN check_violation THEN NULL;
    END;

    INSERT INTO utility_readings(household_id, provider_id, fee_type_id, billing_month,
                                 previous_index, current_index, tier_breakdown, amount)
    SELECT h, provider_id, id, '2040-02-01', 10, 15, tiers, 100 FROM fee_types WHERE code = 'TIEN_DIEN'
    RETURNING id INTO STRICT reading;
    BEGIN
        INSERT INTO utility_bills(household_id, provider_id, fee_type_id, service_type, billing_month, reading_id, amount)
        SELECT h, provider_id, fee_type_id, 'ELECTRIC', '2040-03-01', id, amount
        FROM utility_readings WHERE id = reading;
        RAISE EXCEPTION 'Cho phép chụp chỉ số khác tháng';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
    INSERT INTO utility_bills(household_id, provider_id, fee_type_id, service_type, billing_month,
                              reading_id, amount, updated_at)
    SELECT h, provider_id, fee_type_id, 'ELECTRIC', billing_month, id, amount, '2000-01-01'
    FROM utility_readings WHERE id = reading
    RETURNING id INTO STRICT bill;
    UPDATE utility_readings SET current_index = 20, tier_breakdown = NULL, unit_price = 10 WHERE id = reading;
    INSERT INTO utility_payments(household_id,provider_id,amount,method,collected_by,idempotency_key)
    SELECT h,provider_id,60,'CASH',collector,'test-ssot' FROM utility_bills WHERE id = bill
    RETURNING id INTO STRICT payment;
    INSERT INTO utility_payment_allocations VALUES (payment,bill,60);
    BEGIN
        INSERT INTO utility_payments(household_id,provider_id,amount,method,collected_by,idempotency_key)
        SELECT h,provider_id,60,'CASH',collector,'test-ssot' FROM utility_bills WHERE id = bill;
        RAISE EXCEPTION 'Trùng khóa idempotency';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO utility_payments(household_id,provider_id,amount,method,collected_by)
        SELECT h,provider_id,60,'CASH',collector FROM utility_bills WHERE id = bill;
        SET CONSTRAINTS ALL IMMEDIATE;
        RAISE EXCEPTION USING ERRCODE = 'P0004', MESSAGE = 'Cho phép thiếu phân bổ';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    SET CONSTRAINTS ALL IMMEDIATE;
    ASSERT (SELECT paid_amount = 60 AND status = 'PARTIAL' FROM utility_bills WHERE id = bill);
    ASSERT (SELECT consumption = 5 AND tier_breakdown = tiers AND updated_at = now()
            FROM utility_bills WHERE id = bill), 'Thanh toán làm thay đổi snapshot hoặc thiếu updated_at';
    UPDATE utility_payments SET status = 'CANCELLED', cancelled_by = collector,
        cancel_reason = 'Kiểm thử', cancelled_at = now() WHERE id = payment;
    ASSERT (SELECT paid_amount = 0 AND status = 'UNPAID' FROM utility_bills WHERE id = bill);
    BEGIN
        DELETE FROM utility_payments WHERE id = payment;
        RAISE EXCEPTION USING ERRCODE = 'P0004', MESSAGE = 'Cho phép xóa biên lai';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    ASSERT (SELECT total_debt FROM v_household_debt WHERE household_id = h) = before_debt;
    UPDATE invoice_items ii SET credit_applied = 1000 FROM invoices i, fee_types f
    WHERE i.id = ii.invoice_id AND i.household_id = h AND f.id = ii.fee_type_id AND f.code = 'PHI_QUAN_LY'
      AND i.billing_period_id = (SELECT id FROM billing_periods WHERE period_month = DATE '2026-09-01');
    ASSERT (SELECT total_debt FROM v_household_debt WHERE household_id = h) = before_debt - 1000;
    BEGIN
        UPDATE invoice_items SET paid_amount = net_amount WHERE credit_applied > 0;
        RAISE EXCEPTION 'Cho phép trả quá số còn nợ';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    UPDATE document_counters SET last_no = 0 WHERE counter_code = 'UTILITY_RECEIPT';
    counters := sync_document_counters('{"RECEIPT":150,"UTILITY_RECEIPT":0,"DONATION":100}');
    ASSERT (counters->>'RECEIPT')::bigint >= 150 AND (counters->>'DONATION')::bigint >= 100;
    ASSERT (counters->>'UTILITY_RECEIPT')::bigint >= 1;
    ASSERT next_document_no('RECEIPT') > 150;
END $$;
ROLLBACK;
