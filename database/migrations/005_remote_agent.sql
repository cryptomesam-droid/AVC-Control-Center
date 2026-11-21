ALTER TABLE nodes ADD COLUMN IF NOT EXISTS agent_url VARCHAR(300);
ALTER TABLE nodes ADD COLUMN IF NOT EXISTS agent_secret_enc VARCHAR(1000);
CREATE TABLE IF NOT EXISTS remote_operations (
    id BIGSERIAL PRIMARY KEY,
    node_id INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    project VARCHAR(48) NOT NULL,
    action VARCHAR(16) NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'completed',
    ok BOOLEAN NOT NULL DEFAULT FALSE,
    response VARCHAR(5000),
    error VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_remote_operations_node_id ON remote_operations(node_id);
CREATE INDEX IF NOT EXISTS ix_remote_operations_created_at ON remote_operations(created_at);
