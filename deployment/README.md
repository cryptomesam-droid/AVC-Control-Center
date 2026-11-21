# Deployment templates

## Central control plane (Render)

`render.yaml` defines the API, separate worker, and PostgreSQL. Set `ADMIN_USER`,
`ADMIN_PASSWORD`, `SECRET_KEY`, and `ENCRYPTION_KEY` in the Render dashboard. Use
a paid PostgreSQL plan for production and configure backups/retention before storing
real credentials. The blueprint's free database is evaluation-only.

Do not set `TRUSTED_PROXY_CIDRS` until the hosting provider's actual proxy source
CIDRs are verified. Keep `COOKIE_SECURE=1` and serve only over HTTPS.

## Remote node agent (Linux host)

The agent is intended to run on a dedicated Linux node host, not on Render. Review
`backend/AGENT-SECURITY.md` and `backend/AGENT-CLIENT-PROTOCOL.md` first. Provision
only administrator-reviewed Compose projects under `/opt/avc/projects`; the agent
can control Docker and therefore has host-level impact. Create a dedicated service
account, install Docker Engine/Compose plugin and a Python virtual environment,
place a 32+ character random secret in `/etc/avc-agent/agent.env` with mode 0600,
and configure a TLS reverse proxy in front of localhost:8765. Never expose port 8765
publicly without TLS and network access restrictions.

The sample systemd unit runs Uvicorn on loopback and stores replay nonces in a
persistent SQLite database. Adjust paths and security policy for the host before
enabling it. Test status first, then start/stop only a disposable authorized test
project. Do not mount the Docker socket into an untrusted multi-tenant container.

## Final validation still required

- Deploy a staging copy with managed PostgreSQL and verify all migrations.
- Install the agent on a disposable Linux host and validate TLS, HMAC, replay
  rejection across process restart, and real Docker Compose lifecycle operations.
- Test backup and restore against a disposable database.
- Verify hosting proxy behavior before setting trusted proxy CIDRs.
- Obtain provider authorization and user consent before enabling any bandwidth
  sharing or third-party workload.
