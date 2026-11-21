# AVC Control Center
Manage many proxy-backed bandwidth-sharing nodes: health, exit IPs, earnings, alerts, and per-node Docker stacks.

**Secrets (required in production, the default mode)**
```
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"   # ENCRYPTION_KEY
```
Also set `ADMIN_PASSWORD` (12+ chars), `SECRET_KEY` (32+ chars) and `DATABASE_URL`. The app refuses to start otherwise.
Back up `ENCRYPTION_KEY` separately: without it the stored proxy credentials cannot be read.

**Run locally**
```
cd backend && pip install -r requirements.txt
export APP_ENV=development           # local-only defaults (admin/admin, dev keys)
uvicorn app.main:app --reload        # dashboard at http://localhost:8000
RUN_WORKER=1 uvicorn ...             # optional: run health checks in-process
python -m app.worker                 # or as its own process (what production uses)
pytest
```
**Deploy**: Render Blueprint from `render.yaml` (web + worker + Postgres). The worker can instead run on any machine
that can reach the database: `DATABASE_URL=... ENCRYPTION_KEY=... python -m app.worker`.
**Run the earning apps** on your own machines: dashboard > node > Compose file, then `docker compose up -d`.
Check each provider's terms on proxies and multiple accounts first.

## Database migrations

Production PostgreSQL schema changes are applied from `database/migrations/`
when the API or worker starts. Applied migration filenames are recorded in
`schema_migrations`; a PostgreSQL advisory transaction lock prevents two
services from applying the same migration concurrently. Keep migration files
ordered and append new numbered SQL files rather than editing migrations that
have already shipped. SQLite is supported for local development/tests and
uses SQLAlchemy metadata creation; production deployment should use PostgreSQL.


## Authentication security update

The browser dashboard uses an HttpOnly, SameSite=Strict session cookie and does not
store bearer tokens in localStorage. Set `COOKIE_SECURE=1` in HTTPS production
environments (the Render blueprint does this). API clients may use bearer tokens
if they obtain them through an approved integration flow; the dashboard login does
not return a token. Login failure throttling is stored in PostgreSQL so it is shared
across API instances. Migration `003_login_attempts.sql` creates its table and index.


### Monitoring worker health
The background worker writes a heartbeat after each health sweep. The authenticated `/api/monitoring/overview` response includes `health_worker` with `last_seen`, `last_success`, `last_error`, and `checks_completed`. A missing heartbeat means the worker has not completed a recorded sweep yet; it is not proof that the worker is currently running.


## Reverse proxy and browser request security

AVC rejects state-changing cross-site requests using Fetch Metadata and an
Origin/Host check. Browser state-changing API calls should use same-origin JSON
requests. Session cookies remain HttpOnly and SameSite=Strict.

By default, AVC ignores `X-Forwarded-For` for login rate-limit identity. If the
API is behind a reverse proxy and you need the original client IP, set
`TRUSTED_PROXY_CIDRS` to the exact proxy source CIDR(s), comma-separated. Do not
set broad networks such as `0.0.0.0/0` or `::/0`; forwarded headers from peers
outside these ranges are ignored. Verify the hosting provider's actual proxy
source ranges before enabling this setting.


## Release package and production gates
See `RELEASE-CHECKLIST.md` and `deployment/README.md` for the complete operator
handover. The remote agent persists replay nonces in SQLite at
`AVC_AGENT_NONCE_DB`; configure this on persistent storage. The agent must be
behind TLS and network restrictions because Docker control is effectively host-level
privilege. Local automated tests do not replace live PostgreSQL, TLS, remote Docker,
or backup/restore verification.

## GitHub source-of-truth handoff
Use `GITHUB-HANDOFF.md` to upload this complete project to the private
`AVC-Control-Center` repository. A GitHub Actions workflow is included at
`.github/workflows/tests.yml` to run tests on pushes and pull requests.
