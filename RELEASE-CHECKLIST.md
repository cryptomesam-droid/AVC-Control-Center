# AVC release and handover checklist

## Included in this source release
- FastAPI control-plane API and static dashboard
- SQL migrations 001–005 and migration runner
- Authentication, credential encryption, monitoring worker, backup/restore scripts
- Remote-agent prototype and authenticated central client
- Automated tests, Render blueprint, systemd template, and operations docs

## Must be completed by operator before production
- [ ] Set unique production ADMIN_USER and strong ADMIN_PASSWORD
- [ ] Generate and escrow SECRET_KEY and ENCRYPTION_KEY outside GitHub
- [ ] Create appropriately sized managed PostgreSQL and enable backups
- [ ] Run migrations on staging and verify migration history
- [ ] Complete a backup and restore drill
- [ ] Install agent on a disposable authorized Linux server; configure TLS
- [ ] Verify persistent nonce replay rejection after agent restart
- [ ] Test real Compose status/start/stop/restart on a disposable project
- [ ] Verify provider authorization, acceptable-use terms, and end-user consent
- [ ] Review logs, alerts, retention, resource limits and incident response
- [ ] Push the reviewed release to the private GitHub repository

## GitHub hygiene
Commit source, tests, SQL migrations, deployment templates and documentation.
Never commit `.env`, secrets, private keys, live proxy credentials, database dumps,
production logs, or generated runtime state. `.gitignore` excludes common local
secrets and generated files; review `git status` before every push.

## Validation scope
The automated suite is local and uses SQLite plus simulated agent calls. It does not
prove production PostgreSQL, Render proxy behavior, real TLS, real remote Docker,
or a successful disaster-recovery drill. Those are explicit release gates.
