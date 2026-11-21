# Alerts
Raised by `backend/app/services/health.py` on each sweep:
- **critical**: node offline (proxy unreachable or timing out)
- **warn**: latency above `LATENCY_WARN_MS` (default 2000), or two nodes sharing one exit IP
Alerts auto-resolve when a node recovers. Set `WEBHOOK_URL` (Discord/Slack-style `{"content": ...}`) for push notifications.
Tune the sweep with `CHECK_INTERVAL` (seconds, default 60).
