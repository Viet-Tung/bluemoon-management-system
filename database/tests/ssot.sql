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
BEGIN
    ASSERT (SELECT count(*) FROM pg_tables WHERE schemaname = 'public') = 33;
    ASSERT (SELECT count(*) FROM roles WHERE code IN ('ADMIN','BQT','ACCOUNTANT','TREASURER','RESIDENT')) = 5;
    SELECT id INTO STRICT h FROM households WHERE household_code = 'H-A0502-01';
    SELECT id INTO STRICT collector FROM users WHERE username = 'thuquy_01';
    SELECT total_debt INTO STRICT before_debt FROM v_household_debt WHERE household_id = h;
    ASSERT before_debt = 514000;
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
    INSERT INTO utility_bills(household_id,provider_id,fee_type_id,service_type,billing_month,amount)
    SELECT h, provider_id, id, 'ELECTRIC','2040-02-01',100 FROM fee_types WHERE code = 'TIEN_DIEN'
    RETURNING id INTO STRICT bill;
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
    WHERE i.id = ii.invoice_id AND i.household_id = h AND f.id = ii.fee_type_id AND f.code = 'PHI_QUAN_LY';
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
