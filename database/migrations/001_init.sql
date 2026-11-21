-- Postgres schema. The app also auto-creates tables on startup, use this for manual/controlled setups.
CREATE TABLE IF NOT EXISTS nodes (
  id SERIAL PRIMARY KEY, name VARCHAR(80) UNIQUE NOT NULL, proxy_url VARCHAR(1000) NOT NULL,
  apps VARCHAR(300) DEFAULT '', enabled BOOLEAN DEFAULT TRUE, status VARCHAR(10) DEFAULT 'unknown',
  current_ip VARCHAR(64), latency_ms INT, last_check TIMESTAMP);
CREATE TABLE IF NOT EXISTS ip_records (
  id SERIAL PRIMARY KEY, node_id INT REFERENCES nodes(id), ip VARCHAR(64), seen_at TIMESTAMP DEFAULT now());
CREATE TABLE IF NOT EXISTS earnings (
  id SERIAL PRIMARY KEY, node_id INT REFERENCES nodes(id), app VARCHAR(40), amount DOUBLE PRECISION NOT NULL, day DATE DEFAULT CURRENT_DATE);
CREATE TABLE IF NOT EXISTS alerts (
  id SERIAL PRIMARY KEY, node_id INT, level VARCHAR(10) DEFAULT 'warn', message VARCHAR(300),
  created_at TIMESTAMP DEFAULT now(), resolved BOOLEAN DEFAULT FALSE);
CREATE INDEX IF NOT EXISTS ix_ip_ip ON ip_records(ip);
CREATE INDEX IF NOT EXISTS ix_earn_day ON earnings(day);
CREATE INDEX IF NOT EXISTS ix_alert_open ON alerts(resolved);
