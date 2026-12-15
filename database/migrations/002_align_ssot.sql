-- Nâng cấp một lần từ schema 28 bảng. Dừng ghi và sao lưu trước khi chạy.
BEGIN;
SET LOCAL search_path = public, pg_temp;
LOCK TABLE invoices, invoice_items, payments, payment_allocations, fee_types,
    utility_readings, provider_settlements IN ACCESS EXCLUSIVE MODE;

-- Không tự suy đoán hạn nộp của kỳ cũ.
DO $$
BEGIN
    IF EXISTS (SELECT FROM billing_periods WHERE due_date IS NULL) THEN
        RAISE EXCEPTION 'Cần bổ sung billing_periods.due_date cho các kỳ thiếu hạn nộp trước khi nâng cấp';
    END IF;
END $$;
ALTER TABLE billing_periods
    ADD COLUMN cycle text NOT NULL DEFAULT 'MONTHLY' CHECK (cycle IN ('MONTHLY','QUARTERLY','YEARLY')),
    ALTER COLUMN due_date SET NOT NULL;

ALTER TABLE backup_jobs
    ADD COLUMN job_type text NOT NULL DEFAULT 'BACKUP' CHECK (job_type IN ('BACKUP','RESTORE')),
    ADD COLUMN trigger_type text NOT NULL DEFAULT 'MANUAL' CHECK (trigger_type IN ('MANUAL','SCHEDULED')),
    ADD COLUMN source_backup_id bigint REFERENCES backup_jobs(id) ON DELETE SET NULL,
    ADD COLUMN storage_location text,
    ADD COLUMN expires_at timestamptz;
UPDATE backup_jobs
SET trigger_type = CASE WHEN requested_by IS NULL THEN 'SCHEDULED' ELSE 'MANUAL' END,
    storage_location = file_path;

ALTER TABLE residents
    ADD COLUMN no_cccd_reason text,
    ADD COLUMN permanent_address text;

ALTER TABLE fee_types ADD COLUMN is_mandatory boolean NOT NULL DEFAULT true;

CREATE TABLE backup_policies (
    id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    cron_schedule text NOT NULL DEFAULT '0 2 * * *',
    retention_days integer NOT NULL DEFAULT 30 CHECK (retention_days >= 30),
    storage_target text NOT NULL CHECK (btrim(storage_target) <> ''),
    enabled boolean NOT NULL DEFAULT true,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER trg_backup_policies_updated_at BEFORE UPDATE ON backup_policies
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Có thể nạp trước địa chỉ đã xác minh vào apartments.address.
ALTER TABLE apartments ADD COLUMN IF NOT EXISTS address text;
UPDATE apartments SET address = 'Căn ' || code || ', tầng ' || floor || ', Chung cư BlueMoon'
WHERE address IS NULL;
ALTER TABLE apartments ALTER COLUMN address SET NOT NULL, ADD CHECK (btrim(address) <> '');

ALTER TABLE temporary_residences
    ALTER COLUMN cccd DROP NOT NULL,
    ADD COLUMN no_cccd_reason text,
    ADD CHECK (NULLIF(btrim(cccd), '') IS NOT NULL OR NULLIF(btrim(no_cccd_reason), '') IS NOT NULL);

ALTER TABLE temporary_absences
    DROP CONSTRAINT temporary_absences_status_check,
    ADD CHECK (status IN ('ACTIVE','EXPIRED','ENDED','RETURNED'));

ALTER TABLE vehicles
    ALTER COLUMN plate_number DROP NOT NULL,
    ADD CHECK (vehicle_type = 'BICYCLE' OR NULLIF(btrim(plate_number), '') IS NOT NULL);

DROP INDEX ux_vehicles_plate_active;
CREATE UNIQUE INDEX ux_vehicles_plate_active ON vehicles (upper(replace(plate_number, ' ', ''))) WHERE status = 'ACTIVE' AND plate_number IS NOT NULL;

ALTER TABLE fee_rates
    ALTER COLUMN unit_price DROP NOT NULL,
    ADD COLUMN tier_rates jsonb,
    ADD CHECK ((unit_price IS NOT NULL AND tier_rates IS NULL) OR
           (unit_price IS NULL AND tier_rates IS NOT NULL AND
            jsonb_typeof(tier_rates) = 'array' AND jsonb_array_length(tier_rates) > 0));

ALTER TABLE fee_exemptions
    DROP CONSTRAINT fee_exemptions_status_check,
    ADD CHECK (status IN ('PENDING','ACTIVE','EXPIRED','REVOKED')),
    ALTER COLUMN status SET DEFAULT 'PENDING',
    ADD COLUMN created_by bigint REFERENCES users(id),
    ADD COLUMN approved_at timestamptz,
    ADD COLUMN revoked_by bigint REFERENCES users(id),
    ADD COLUMN revoked_at timestamptz,
    ADD COLUMN revoke_reason text;

ALTER TABLE invoice_items
    DROP CONSTRAINT invoice_items_check2,
    ADD COLUMN credit_applied numeric(14,2) NOT NULL DEFAULT 0 CHECK (credit_applied >= 0),
    ADD COLUMN exemption_reason text,
    ADD CHECK (paid_amount + credit_applied <= net_amount);

ALTER TABLE utility_readings
    ADD COLUMN provider_id bigint REFERENCES service_providers(id),
    ADD COLUMN tier_breakdown jsonb,
    ALTER COLUMN unit_price DROP NOT NULL,
    ADD CHECK ((unit_price IS NOT NULL AND tier_breakdown IS NULL) OR
           (unit_price IS NULL AND tier_breakdown IS NOT NULL AND
            jsonb_typeof(tier_breakdown) = 'array' AND jsonb_array_length(tier_breakdown) > 0));
UPDATE utility_readings r SET provider_id = f.provider_id
FROM fee_types f WHERE f.id = r.fee_type_id;
ALTER TABLE utility_readings ADD COLUMN billing_month date;
UPDATE utility_readings t SET billing_month = bp.period_month
FROM billing_periods bp WHERE bp.id = t.billing_period_id;
ALTER TABLE utility_readings
    ALTER COLUMN billing_month SET NOT NULL,
    ADD CHECK (EXTRACT(day FROM billing_month) = 1),
    ADD UNIQUE (household_id, fee_type_id, billing_month),
    DROP COLUMN billing_period_id;

ALTER TABLE provider_settlements ADD COLUMN billing_month date;
UPDATE provider_settlements t SET billing_month = bp.period_month
FROM billing_periods bp WHERE bp.id = t.billing_period_id;
ALTER TABLE provider_settlements
    ALTER COLUMN billing_month SET NOT NULL,
    ADD CHECK (EXTRACT(day FROM billing_month) = 1),
    ADD UNIQUE (provider_id, billing_month),
    DROP COLUMN billing_period_id;

DO $$
BEGIN
    IF EXISTS (SELECT FROM donation_campaigns WHERE end_date IS NULL OR status = 'DRAFT') THEN
        RAISE EXCEPTION 'Cần xác nhận ngày kết thúc và trạng thái các đợt DRAFT trước khi nâng cấp';
    END IF;
END $$;
ALTER TABLE donation_campaigns ALTER COLUMN end_date SET NOT NULL;
ALTER TABLE donation_campaigns
    DROP CONSTRAINT donation_campaigns_status_check,
    ADD CHECK (status IN ('ACTIVE','CLOSED'));

ALTER TABLE donations
    ADD COLUMN reference_no text,
    ADD COLUMN cancelled_by bigint REFERENCES users(id),
    ADD COLUMN cancelled_at timestamptz,
    ADD COLUMN print_count integer NOT NULL DEFAULT 0 CHECK (print_count >= 0);

CREATE OR REPLACE FUNCTION next_document_no(p_code text) RETURNS bigint
LANGUAGE plpgsql AS $$
DECLARE v bigint;
BEGIN
    -- UPDATE khóa dòng tới hết transaction: các giao dịch đồng thời xếp hàng,
    -- rollback thì số được trả lại -> không bị hổng số.
    UPDATE document_counters SET last_no = last_no + 1
     WHERE counter_code = p_code RETURNING last_no INTO v;
    IF v IS NULL THEN
        RAISE EXCEPTION 'Chưa khai báo bộ đếm %', p_code;
    END IF;
    IF v > 99999999 THEN RAISE EXCEPTION 'Hết dãy số 8 chữ số %', p_code; END IF;
    RETURN v;
END $$;

-- US-38..39. Thu hộ độc lập với kỳ thu phí bắt buộc.
CREATE TABLE utility_subscriptions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    household_id bigint NOT NULL REFERENCES households(id),
    provider_id bigint NOT NULL REFERENCES service_providers(id),
    fee_type_id bigint NOT NULL REFERENCES fee_types(id),
    package_name text,
    monthly_fee numeric(14,2) NOT NULL CHECK (monthly_fee >= 0),
    effective_from date NOT NULL,
    status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
    created_by bigint REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (household_id, provider_id, fee_type_id, effective_from)
);

CREATE TABLE utility_bills (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    household_id bigint NOT NULL REFERENCES households(id),
    provider_id bigint NOT NULL REFERENCES service_providers(id),
    fee_type_id bigint NOT NULL REFERENCES fee_types(id),
    service_type text NOT NULL CHECK (service_type IN ('ELECTRIC','WATER','INTERNET','OTHER')),
    billing_month date NOT NULL CHECK (EXTRACT(day FROM billing_month) = 1),
    reading_id bigint UNIQUE REFERENCES utility_readings(id),
    subscription_id bigint REFERENCES utility_subscriptions(id),
    package_name text,
    consumption numeric(12,2) CHECK (consumption >= 0),
    tier_breakdown jsonb CHECK (jsonb_typeof(tier_breakdown) = 'array' AND tier_breakdown <> '[]'::jsonb),
    amount numeric(14,2) NOT NULL CHECK (amount >= 0),
    paid_amount numeric(14,2) NOT NULL DEFAULT 0 CHECK (paid_amount BETWEEN 0 AND amount),
    status text NOT NULL DEFAULT 'UNPAID' CHECK (status IN ('UNPAID','PARTIAL','PAID')),
    due_date date,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (household_id, provider_id, fee_type_id, billing_month),
    CHECK (num_nonnulls(reading_id, subscription_id) <= 1)
);
CREATE INDEX ix_utility_bills_provider_month ON utility_bills (provider_id, billing_month);

-- Chụp dữ liệu khi lập hóa đơn. Thanh toán và sửa nguồn không làm đổi bản đã lập.
CREATE FUNCTION snapshot_utility_bill() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.reading_id IS NOT NULL THEN
        SELECT r.consumption, r.tier_breakdown INTO NEW.consumption, NEW.tier_breakdown
        FROM utility_readings r
        WHERE r.id = NEW.reading_id AND r.household_id = NEW.household_id
          AND r.fee_type_id = NEW.fee_type_id AND r.billing_month = NEW.billing_month
          AND (r.provider_id IS NULL OR r.provider_id = NEW.provider_id);
        NEW.package_name := NULL;
    ELSIF NEW.subscription_id IS NOT NULL THEN
        SELECT s.package_name INTO NEW.package_name
        FROM utility_subscriptions s
        WHERE s.id = NEW.subscription_id AND s.household_id = NEW.household_id
          AND s.fee_type_id = NEW.fee_type_id AND s.provider_id = NEW.provider_id;
        NEW.consumption := NULL;
        NEW.tier_breakdown := NULL;
    ELSE
        RETURN NEW;
    END IF;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Nguồn dữ liệu không khớp hóa đơn thu hộ' USING ERRCODE = '23503';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_utility_bill_snapshot BEFORE INSERT ON utility_bills
    FOR EACH ROW EXECUTE FUNCTION snapshot_utility_bill();

CREATE TRIGGER trg_utility_subscriptions_updated_at BEFORE UPDATE ON utility_subscriptions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_utility_bills_updated_at BEFORE UPDATE ON utility_bills
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE utility_payments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    receipt_no text NOT NULL UNIQUE,
    household_id bigint NOT NULL REFERENCES households(id),
    provider_id bigint NOT NULL REFERENCES service_providers(id),
    billing_month date CHECK (EXTRACT(day FROM billing_month) = 1),
    paid_at timestamptz NOT NULL DEFAULT now(),
    amount numeric(14,2) NOT NULL CHECK (amount > 0),
    method text NOT NULL CHECK (method IN ('CASH','BANK_TRANSFER')),
    reference_no text,
    collected_by bigint NOT NULL REFERENCES users(id),
    status text NOT NULL DEFAULT 'VALID' CHECK (status IN ('VALID','CANCELLED')),
    cancel_reason text,
    cancelled_by bigint REFERENCES users(id),
    cancelled_at timestamptz,
    print_count integer NOT NULL DEFAULT 0 CHECK (print_count >= 0),
    idempotency_key text UNIQUE,
    note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (status = 'VALID' OR (NULLIF(btrim(cancel_reason), '') IS NOT NULL
           AND cancelled_by IS NOT NULL AND cancelled_at IS NOT NULL))
);
CREATE INDEX ix_utility_payments_household ON utility_payments (household_id, paid_at DESC);
CREATE INDEX ix_utility_payments_valid ON utility_payments (provider_id, paid_at) WHERE status = 'VALID';

CREATE TABLE utility_payment_allocations (
    utility_payment_id bigint NOT NULL REFERENCES utility_payments(id),
    utility_bill_id bigint NOT NULL REFERENCES utility_bills(id),
    amount numeric(14,2) NOT NULL CHECK (amount > 0),
    PRIMARY KEY (utility_payment_id, utility_bill_id)
);
CREATE INDEX ix_utility_alloc_bill ON utility_payment_allocations (utility_bill_id);

CREATE FUNCTION set_utility_receipt_no() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.receipt_no IS NULL THEN
        NEW.receipt_no := 'TH' || lpad(next_document_no('UTILITY_RECEIPT')::text, 8, '0');
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_utility_payments_receipt BEFORE INSERT ON utility_payments
    FOR EACH ROW EXECUTE FUNCTION set_utility_receipt_no();
CREATE TRIGGER trg_utility_payments_no_delete BEFORE DELETE ON utility_payments
    FOR EACH ROW EXECUTE FUNCTION forbid_delete();

-- Khóa biên lai trước hóa đơn. Chỉ ghi phân bổ một lần, hủy theo cả biên lai.
CREATE FUNCTION apply_utility_allocation() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p utility_payments%ROWTYPE;
BEGIN
    SELECT * INTO STRICT p FROM utility_payments WHERE id = NEW.utility_payment_id FOR UPDATE;
    IF p.status <> 'VALID' THEN
        RAISE EXCEPTION 'Biên lai đã hủy';
    END IF;
    UPDATE utility_bills SET paid_amount = paid_amount + NEW.amount,
        status = CASE WHEN paid_amount + NEW.amount = amount THEN 'PAID' ELSE 'PARTIAL' END
    WHERE id = NEW.utility_bill_id AND household_id = p.household_id AND provider_id = p.provider_id
        AND (p.billing_month IS NULL OR billing_month = p.billing_month);
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Hóa đơn không khớp hộ, nhà cung cấp hoặc tháng của biên lai';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_utility_allocation AFTER INSERT ON utility_payment_allocations
    FOR EACH ROW EXECUTE FUNCTION apply_utility_allocation();
CREATE TRIGGER trg_utility_allocations_immutable BEFORE UPDATE OR DELETE ON utility_payment_allocations
    FOR EACH ROW EXECUTE FUNCTION forbid_modification();

CREATE FUNCTION check_utility_total() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE pid bigint;
BEGIN
    IF TG_TABLE_NAME = 'utility_payments' THEN
        pid := NEW.id;
    ELSE
        pid := NEW.utility_payment_id;
    END IF;
    IF (SELECT amount FROM utility_payments WHERE id = pid) <>
       (SELECT COALESCE(sum(amount), 0) FROM utility_payment_allocations WHERE utility_payment_id = pid) THEN
        RAISE EXCEPTION 'Tổng phân bổ khác số tiền biên lai thu hộ %', pid;
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER trg_utility_payment_total AFTER INSERT ON utility_payments
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_utility_total();
CREATE CONSTRAINT TRIGGER trg_utility_allocation_total AFTER INSERT ON utility_payment_allocations
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_utility_total();

CREATE FUNCTION cancel_utility_payment() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (OLD.amount, OLD.household_id, OLD.provider_id, OLD.billing_month, OLD.receipt_no)
       IS DISTINCT FROM (NEW.amount, NEW.household_id, NEW.provider_id, NEW.billing_month, NEW.receipt_no)
       OR (OLD.status = 'CANCELLED' AND NEW.status <> OLD.status) THEN
        RAISE EXCEPTION 'Không được sửa nội dung hoặc mở lại biên lai thu hộ';
    END IF;
    IF OLD.status = 'VALID' AND NEW.status = 'CANCELLED' THEN
        UPDATE utility_bills b SET paid_amount = b.paid_amount - a.amount,
            status = CASE WHEN b.paid_amount = a.amount THEN 'UNPAID' ELSE 'PARTIAL' END
        FROM utility_payment_allocations a
        WHERE a.utility_payment_id = OLD.id AND b.id = a.utility_bill_id;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_utility_cancel BEFORE UPDATE ON utility_payments
    FOR EACH ROW EXECUTE FUNCTION cancel_utility_payment();

-- Dòng thu hộ cũ có thể còn trên bản gốc để kiểm toán. Chặn phát sinh mới.
CREATE FUNCTION check_fee_channel() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE mandatory boolean; pass_through boolean;
BEGIN
    SELECT is_mandatory, is_pass_through INTO STRICT mandatory, pass_through
    FROM fee_types WHERE id = NEW.fee_type_id;
    IF NOT mandatory THEN
        RAISE EXCEPTION 'Khoản tự nguyện % phải ghi nhận qua quỹ', NEW.fee_type_id;
    END IF;
    IF pass_through <> (TG_TABLE_NAME <> 'invoice_items') THEN
        RAISE EXCEPTION 'Khoản phí % sai luồng thu tại %', NEW.fee_type_id, TG_TABLE_NAME;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER trg_invoice_item_channel BEFORE INSERT OR UPDATE OF fee_type_id ON invoice_items
    FOR EACH ROW EXECUTE FUNCTION check_fee_channel();
CREATE TRIGGER trg_utility_bill_channel BEFORE INSERT OR UPDATE OF fee_type_id ON utility_bills
    FOR EACH ROW EXECUTE FUNCTION check_fee_channel();
CREATE TRIGGER trg_utility_subscription_channel BEFORE INSERT OR UPDATE OF fee_type_id ON utility_subscriptions
    FOR EACH ROW EXECUTE FUNCTION check_fee_channel();
CREATE TRIGGER trg_utility_reading_channel BEFORE INSERT OR UPDATE OF fee_type_id ON utility_readings
    FOR EACH ROW EXECUTE FUNCTION check_fee_channel();

-- AC-46.2. Tạm dừng phát hành, gọi trước restore và lưu JSON ngoài DB.
-- Sau restore truyền lại JSON này trước khi mở ghi. Tính cả chứng từ đã hủy.
CREATE FUNCTION sync_document_counters(prior jsonb) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE result jsonb;
BEGIN
    IF prior IS NULL OR NOT (prior ?& ARRAY['RECEIPT','UTILITY_RECEIPT','DONATION'])
       OR jsonb_typeof(prior) <> 'object' OR EXISTS (
           SELECT FROM unnest(ARRAY['RECEIPT','UTILITY_RECEIPT','DONATION']) AS k
           WHERE COALESCE(prior ->> k, '') !~ '^[0-9]+$'
       ) THEN
        RAISE EXCEPTION 'Thiếu mốc bộ đếm trước phục hồi';
    END IF;
    LOCK TABLE payments, utility_payments, donations, document_counters IN SHARE ROW EXCLUSIVE MODE;
    INSERT INTO document_counters(counter_code, last_no)
    SELECT code, greatest(0, issued, (prior ->> code)::bigint)
    FROM (
        SELECT 'RECEIPT' AS code, max(substring(receipt_no FROM '[0-9]+$')::bigint) AS issued FROM payments
        UNION ALL SELECT 'UTILITY_RECEIPT', max(substring(receipt_no FROM '[0-9]+$')::bigint) FROM utility_payments
        UNION ALL SELECT 'DONATION', max(substring(voucher_no FROM '[0-9]+$')::bigint) FROM donations
    ) n
    ON CONFLICT (counter_code) DO UPDATE SET last_no = greatest(document_counters.last_no, EXCLUDED.last_no);
    SELECT jsonb_object_agg(counter_code, last_no) INTO result FROM document_counters;
    RETURN result;
END $$;

INSERT INTO roles (code, name, description) VALUES
    ('ADMIN', 'Quản trị kỹ thuật', 'Tài khoản, phân quyền, nhật ký, sao lưu và phục hồi'),
    ('BQT', 'Ban Quản Trị', 'Căn hộ, cư dân, phương tiện, phê duyệt và giám sát'),
    ('ACCOUNTANT', 'Kế toán', 'Cấu hình danh mục phí, đơn giá, tạo kỳ thu, đối soát, quản lý quỹ, hủy giao dịch'),
    ('TREASURER', 'Thủ quỹ', 'Thu tiền mặt/chuyển khoản tại quầy, in biên lai, ghi nhận đóng góp tự nguyện'),
    ('RESIDENT', 'Cư dân', 'Xem thông tin hộ, lịch sử hóa đơn/thanh toán, gửi đề nghị sửa đổi thông tin')
ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description;

-- 2. Bộ đếm chứng từ khởi tạo bắt buộc cho hàm next_document_no() (US-19, US-39, US-41)
INSERT INTO document_counters (counter_code, last_no) VALUES
    ('RECEIPT', 0),
    ('UTILITY_RECEIPT', 0),
    ('DONATION', 0)
ON CONFLICT (counter_code) DO NOTHING;

SELECT sync_document_counters('{"RECEIPT":0,"UTILITY_RECEIPT":0,"DONATION":0}');

-- Giữ nguyên chứng từ và giấy báo gốc. Chỉ chuyển các dòng đã lập hóa đơn.
-- Các chỉ số chưa lập hóa đơn vẫn chờ sinh hóa đơn tiện ích.
CREATE TEMP TABLE legacy_utility ON COMMIT DROP AS
SELECT ii.id AS item_id, i.household_id, f.provider_id, f.id AS fee_type_id,
       bp.period_month, bp.due_date, ii.net_amount, ii.paid_amount, r.id AS reading_id
FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id
JOIN billing_periods bp ON bp.id = i.billing_period_id
JOIN fee_types f ON f.id = ii.fee_type_id AND f.is_pass_through
LEFT JOIN utility_readings r ON r.household_id = i.household_id
    AND r.fee_type_id = f.id AND r.billing_month = bp.period_month;

-- Seed cũ có biên lai duy nhất của hộ nhưng chưa có phân bổ. Chỉ khôi phục
-- khi tổng tiền đã thu trên các dòng khớp chính xác phần gạch nợ của biên lai.
WITH single_receipt AS (
    SELECT household_id, min(id) AS payment_id, min(allocated_amount) AS allocated
    FROM payments WHERE status = 'VALID'
    GROUP BY household_id HAVING count(*) = 1
), recoverable AS (
    SELECT sr.household_id, sr.payment_id
    FROM single_receipt sr
    JOIN invoices i ON i.household_id = sr.household_id
    JOIN invoice_items ii ON ii.invoice_id = i.id
    WHERE NOT EXISTS (SELECT FROM payment_allocations pa WHERE pa.payment_id = sr.payment_id)
      AND EXISTS (SELECT FROM legacy_utility l WHERE l.household_id = sr.household_id AND l.paid_amount > 0)
    GROUP BY sr.household_id, sr.payment_id, sr.allocated
    HAVING sum(ii.paid_amount) = sr.allocated
)
INSERT INTO payment_allocations (payment_id, invoice_item_id, amount)
SELECT r.payment_id, ii.id, ii.paid_amount
FROM recoverable r JOIN invoices i ON i.household_id = r.household_id
JOIN invoice_items ii ON ii.invoice_id = i.id
WHERE ii.paid_amount > 0;

DO $$
BEGIN
    IF EXISTS (SELECT FROM legacy_utility WHERE provider_id IS NULL) THEN
        RAISE EXCEPTION 'Cần bổ sung fee_types.provider_id cho các dòng thu hộ cũ';
    END IF;
    IF EXISTS (
        SELECT FROM legacy_utility l WHERE l.paid_amount <> (
            SELECT COALESCE(sum(a.amount), 0) FROM payment_allocations a
            JOIN payments p ON p.id = a.payment_id AND p.status = 'VALID'
            WHERE a.invoice_item_id = l.item_id
        )
    ) THEN
        RAISE EXCEPTION 'Cần đối soát paid_amount với phân bổ VALID của các dòng thu hộ cũ';
    END IF;
END $$;

INSERT INTO utility_bills (household_id, provider_id, fee_type_id, service_type,
    billing_month, reading_id, amount, due_date, status)
SELECT l.household_id, l.provider_id, l.fee_type_id, sp.service_type,
       l.period_month, l.reading_id, l.net_amount, l.due_date,
       CASE WHEN l.net_amount = 0 THEN 'PAID' ELSE 'UNPAID' END
FROM legacy_utility l JOIN service_providers sp ON sp.id = l.provider_id;

-- Một chứng từ cũ có thể trả nhiều NCC. Lưu khóa nguồn để truy vết,
-- không phát hành lại biên lai, giữ bản hủy trong sổ gốc.
INSERT INTO utility_payments (receipt_no, household_id, provider_id, billing_month,
    paid_at, amount, method, reference_no, collected_by, print_count, note, created_at)
SELECT 'LEGACY-' || p.id || '-' || l.provider_id || '-' || to_char(l.period_month,'YYYYMM') || '-BL',
       p.household_id, l.provider_id, l.period_month, p.paid_at, sum(a.amount), p.method,
       p.reference_no, p.collected_by, p.print_count, 'Chứng từ gốc ' || p.receipt_no, p.created_at
FROM legacy_utility l JOIN payment_allocations a ON a.invoice_item_id = l.item_id
JOIN payments p ON p.id = a.payment_id AND p.status = 'VALID'
GROUP BY p.id, l.provider_id, l.period_month;

INSERT INTO utility_payment_allocations (utility_payment_id, utility_bill_id, amount)
SELECT up.id, b.id, a.amount
FROM legacy_utility l JOIN payment_allocations a ON a.invoice_item_id = l.item_id
JOIN utility_payments up ON up.receipt_no =
    'LEGACY-' || a.payment_id || '-' || l.provider_id || '-' || to_char(l.period_month,'YYYYMM') || '-BL'
JOIN utility_bills b ON b.household_id = l.household_id AND b.provider_id = l.provider_id
    AND b.fee_type_id = l.fee_type_id AND b.billing_month = l.period_month;

-- FIFO theo tháng, invoice.id, invoice_item.id. Không dùng credit của kỳ trước
-- để trả khoản chưa phát sinh. Dừng nếu số liệu không thể phân bổ hết.
DO $$
DECLARE inv record; item record; remaining numeric; applied numeric;
BEGIN
    FOR inv IN
        SELECT i.*, bp.period_month FROM invoices i JOIN billing_periods bp ON bp.id = i.billing_period_id
        WHERE i.credit_applied > 0 ORDER BY i.household_id, bp.period_month, i.id
    LOOP
        remaining := inv.credit_applied;
        FOR item IN
            SELECT ii.id, ii.net_amount - ii.paid_amount - ii.credit_applied AS available
            FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id
            JOIN billing_periods bp ON bp.id = i.billing_period_id
            JOIN fee_types f ON f.id = ii.fee_type_id AND NOT f.is_pass_through
            WHERE i.household_id = inv.household_id AND bp.period_month <= inv.period_month
            ORDER BY bp.period_month, i.id, ii.id
        LOOP
            applied := least(item.available, remaining);
            IF applied > 0 THEN
                UPDATE invoice_items SET credit_applied = credit_applied + applied WHERE id = item.id;
                remaining := remaining - applied;
            END IF;
            EXIT WHEN remaining = 0;
        END LOOP;
        IF remaining > 0 THEN
            RAISE EXCEPTION 'Không phân bổ hết credit của invoice %', inv.id;
        END IF;
    END LOOP;
END $$;

CREATE OR REPLACE VIEW v_household_debt AS
SELECT i.household_id,
       SUM(ii.net_amount - ii.credit_applied - ii.paid_amount) AS total_debt,
       COUNT(DISTINCT i.billing_period_id) FILTER (WHERE ii.net_amount - ii.credit_applied > ii.paid_amount) AS unpaid_periods
FROM invoices i
JOIN invoice_items ii ON ii.invoice_id = i.id
JOIN fee_types ft ON ft.id = ii.fee_type_id AND ft.is_mandatory AND NOT ft.is_pass_through
GROUP BY i.household_id
HAVING SUM(ii.net_amount - ii.credit_applied - ii.paid_amount) > 0;

CREATE OR REPLACE VIEW v_collection_by_period_fee AS
SELECT bp.id AS billing_period_id, bp.period_month,
       ft.id AS fee_type_id, ft.code AS fee_code, ft.name AS fee_name, ft.fee_group,
       SUM(ii.net_amount)                    AS receivable,
       SUM(COALESCE(pd.amount, 0))           AS collected
FROM invoice_items ii
JOIN invoices i         ON i.id = ii.invoice_id
JOIN billing_periods bp ON bp.id = i.billing_period_id
JOIN fee_types ft       ON ft.id = ii.fee_type_id
LEFT JOIN LATERAL (
    SELECT SUM(pa.amount) AS amount
    FROM payment_allocations pa
    JOIN payments p ON p.id = pa.payment_id AND p.status = 'VALID'
    WHERE pa.invoice_item_id = ii.id
) pd ON true
WHERE ft.is_mandatory AND NOT ft.is_pass_through
GROUP BY bp.id, bp.period_month, ft.id, ft.code, ft.name, ft.fee_group;

COMMIT;
