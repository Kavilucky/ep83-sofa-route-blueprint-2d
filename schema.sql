CREATE TABLE IF NOT EXISTS route_checks (
    request_id text PRIMARY KEY,
    input jsonb NOT NULL,
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS telegram_cursor (
    id integer PRIMARY KEY CHECK (id=1),
    next_offset bigint NOT NULL DEFAULT 0
);
INSERT INTO telegram_cursor(id) VALUES (1) ON CONFLICT DO NOTHING;
