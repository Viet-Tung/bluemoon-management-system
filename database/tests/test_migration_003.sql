-- DB tạm sau migration 002, có dữ liệu Sprint.
INSERT INTO donation_campaigns(code, name, start_date, end_date)
VALUES ('OLD-KEY', 'Đợt trước nâng cấp', '2026-01-01', '2026-12-31');

WITH old_donation AS (
    INSERT INTO donations(campaign_id, household_id, amount, method, collected_by)
    SELECT c.id, h.id, 100000, 'CASH', u.id
    FROM donation_campaigns c, households h, users u
    WHERE c.code = 'OLD-KEY' AND h.household_code = 'H-A0502-01' AND u.username = 'thuquy_01'
    RETURNING id
)
INSERT INTO audit_logs(action, entity_type, entity_id, new_value)
SELECT 'CREATE_DONATION', 'DONATION', id::text, '{"idempotency_key":"old-donation-01"}'
FROM old_donation;

\ir ../migrations/003_unique_donation_provider.sql

DO $$
BEGIN
    ASSERT EXISTS (
        SELECT FROM donations d JOIN audit_logs l ON l.entity_id = d.id::text
        WHERE d.idempotency_key = 'old-donation-01'
          AND d.idempotency_key = l.new_value->>'idempotency_key'
    ), 'Mất khóa đóng góp cũ sau migration';
END $$;
