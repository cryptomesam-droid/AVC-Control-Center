CREATE TABLE IF NOT EXISTS worker_heartbeats (
    id SERIAL PRIMARY KEY,
    worker_name VARCHAR(80) NOT NULL UNIQUE,
    last_seen TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_success TIMESTAMPTZ,
    last_error VARCHAR(300),
    checks_completed INTEGER NOT NULL DEFAULT 0
);
