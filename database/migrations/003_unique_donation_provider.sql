-- Chạy một lần trên schema 33 bảng trước khi chuyển Backend sang khóa trên donations.
BEGIN;

CREATE UNIQUE INDEX uq_service_providers_name_lower ON service_providers (lower(btrim(name)));

ALTER TABLE donations ADD COLUMN idempotency_key text UNIQUE;

-- Giữ khả năng nhận diện yêu cầu cũ, kể cả khi phiếu đã hủy.
-- Từ chối ánh xạ mơ hồ theo cả hai chiều, không chọn tùy tiện một khóa.
CREATE TEMP TABLE donation_keys (
    donation_id bigint PRIMARY KEY,
    idempotency_key text NOT NULL UNIQUE
) ON COMMIT DROP;

INSERT INTO donation_keys
SELECT DISTINCT d.id, btrim(l.new_value->>'idempotency_key')
FROM audit_logs l JOIN donations d ON l.entity_id = d.id::text
WHERE l.entity_type = 'DONATION' AND l.action = 'CREATE_DONATION'
  AND jsonb_typeof(l.new_value->'idempotency_key') = 'string'
  AND btrim(l.new_value->>'idempotency_key') <> '';

UPDATE donations d SET idempotency_key = k.idempotency_key
FROM donation_keys k WHERE d.id = k.donation_id;

COMMIT;
