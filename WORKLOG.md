# AVC-Control-Center development worklog

This file records the authoritative working baseline and completed changes. Keep it in GitHub with the source.

## Baseline
- Primary codebase: AVC-2.
- Original AVC archive is retained as a reference only; do not overlay it wholesale.
- NodeHub remains a separate project pending an explicit integration design and security review.

## Completed local development steps
- Step 1: corrected development Fernet key configuration; existing tests passed with a valid key.
- Step 2: added tracked, repeatable database migrations with locking and SQLite test compatibility.
- Step 3: moved browser authentication to HttpOnly session cookies and added database-backed login attempt throttling.
- Step 4: validated Fernet key-ring configuration, added a transactional proxy credential key-rotation utility, and documented secure key/backup handling.

## Verification
- Backend test command: `cd backend && PYTHONPATH=. pytest -q`
- Latest local result before Phase 7: 8 tests passed; Phase 7 verification below reports the current result.
- Python compilation: run `python -m compileall -q backend/app backend/scripts` from repository root.

## Not yet production verified
- PostgreSQL migration execution on a real managed PostgreSQL instance.
- Production HTTPS, secret-manager configuration, and cookie behavior behind the hosting proxy.
- Remote node agent/protocol and actual remote Docker lifecycle management.
- Automated backup scheduling and restore drills.
- Provider authorization, compatibility, and any bandwidth-sharing workload.

## GitHub handoff
At the final handoff, upload the complete tested repository (source, migrations, tests, deployment configuration, operational documentation, and this worklog) to the private `AVC-Control-Center` GitHub repository. Never upload `.env`, live secrets, private keys, database dumps, or real proxy credentials.


## Phase 5 - monitoring reliability update
- Added persistent health-worker heartbeat model and PostgreSQL migration `004_worker_heartbeats.sql`.
- Worker records last-seen, last-success, last-error, and completed sweep count.
- Monitoring overview exposes worker health so the dashboard can distinguish node outages from a stopped monitoring worker.
- Worker failures are rolled back and recorded where the database remains available.
- This does not yet constitute external uptime monitoring; a separate service should monitor the API and worker in production.

## Phase 6 — Backup and recovery tooling

- Added `backups/backup_db.py` for PostgreSQL custom-format backups and explicit restore operations.
- Backup files are written with restrictive permissions and local retention (14 by default).
- Restore requires an explicit `--confirm-target` flag and uses the database selected by `DATABASE_URL`.
- Documented off-site encrypted copy, key escrow, scheduling, restore drills and post-restore verification.
- Not yet verified against a live PostgreSQL/Render database. Off-site storage and scheduling remain deployment tasks.


## Phase 7 — Integration verification (local only)
- Extracted the Step 6 archive and ran the complete backend pytest suite: 10 passed.
- Python compilation passed for backend application and scripts.
- Dashboard JavaScript syntax check passed with Node.js.
- Reviewed Render Blueprint structure, API startup/lifespan, worker startup, authentication, node endpoints, and Compose generation.
- This is local verification only. No live Render deployment, managed PostgreSQL migration, real remote Docker execution, provider app launch, or production restore was performed.
- Remaining findings: authentication cookie flow needs CSRF/origin protection review; forwarded-client-IP handling must trust only the hosting proxy; Compose uses an unpinned `tun2socks:latest` image and privileged network capabilities; Render database plan and backup storage need production sizing/configuration.

## Phase 8 — Remote node agent prototype

- Added a FastAPI agent with HMAC-SHA256 request authentication, timestamp
  validation and nonce replay detection.
- Restricted operations to start/stop/restart/status for locally pre-provisioned
  Compose projects; no shell commands or arbitrary Compose payloads are accepted.
- Added an example placeholder Compose project, protocol documentation and
  deployment security requirements.
- Added five agent tests. Full backend suite: 15 passed using
  `PYTHONPATH=. APP_ENV=development pytest -q`.
- Not production-ready: central client/registration/revocation, persistent replay
  storage, TLS identity, remote integration tests and audit persistence remain.

## Phase 9 — Central-to-agent integration

- Added encrypted per-node agent shared-secret storage and agent URL fields.
- Added PostgreSQL migration `005_remote_agent.sql` and SQLite metadata support.
- Added HMAC-SHA256 signing client with timestamp and nonce headers.
- Added production HTTPS enforcement (localhost HTTP only in development).
- Added authenticated agent configuration, operation execution, and operation-history API endpoints.
- Added persistent remote operation records with bounded response/error fields.
- Added tests for URL policy, signature generation, configuration, execution history, and secret non-disclosure.
- Validation: `PYTHONPATH=. pytest -q` — 17 passed. Python compileall passed.
- Not yet verified: live PostgreSQL migration, live HTTPS agent communication, systemd deployment, or remote Docker execution on a real authorized server.

## Phase 10 — Remote agent dashboard integration

- Added per-node remote-agent configuration UI (HTTPS URL and write-only shared-secret input).
- Added project-scoped status/start/stop/restart controls for pre-provisioned agent projects.
- Added remote operation history display with state, timestamp, and bounded error detail.
- The UI never reads back or displays stored agent secrets; configuration writes them only.
- Added explanatory UI text that remote operations are limited to pre-provisioned projects.
- Validation: backend `pytest -q` — 17 passed; dashboard JavaScript `node --check` passed; Python compileall passed.
- Test environment used SQLite and a simulated agent. Live PostgreSQL, HTTPS, real remote server, and Docker execution remain unverified.


## Phase 11 — Request security hardening
- Added CSRF defenses using Fetch Metadata and strict Origin/Host validation for state-changing requests.
- Expanded security response headers and enabled HSTS when secure cookies are configured.
- Changed login rate-limit client identity to ignore untrusted X-Forwarded-For headers.
- Added opt-in trusted proxy CIDR parsing for deployments that verify their proxy source ranges.
- Added automated tests for CSRF rejection and forwarded-header trust behavior.
- Live proxy-chain behavior must still be validated in the actual hosting environment before configuring TRUSTED_PROXY_CIDRS.


## Final consolidation pass
- Re-ran the full local test suite from the Phase 11 source: 20 passed before this pass.
- Changed remote-agent nonce replay tracking from process memory to a persistent SQLite store, with a unique constraint and a regression test.
- Split runtime and development dependencies so pytest is not installed in the production runtime by default.
- Added an agent systemd unit template, deployment guide, secret-free `.env.example`, and final operator release checklist.
- Changed Render `ADMIN_USER` from a hardcoded default to an operator-supplied secret setting.
- Production database sizing remains an operator decision; the blueprint retains its free database as evaluation-only and documents that production must select an appropriate paid plan.
- Live managed PostgreSQL, real Linux agent/Docker, TLS proxy, and backup/restore drills remain unverified and are not represented as completed.
