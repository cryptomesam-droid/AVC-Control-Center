# AVC security operations

## Encryption key requirements

- Production must set `ENCRYPTION_KEY` in the hosting provider's secret manager. Never commit it to Git.
- Generate a key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- `ENCRYPTION_KEY` accepts a comma-separated key ring, newest key first. The first key encrypts new values; all listed keys can decrypt existing values.
- Back up the database and store the matching key material in a separate, access-controlled secret vault. A database backup without its encryption key is not recoverable.

## Rotate proxy credential encryption

1. Schedule a maintenance window and take a verified database backup.
2. Generate a new Fernet key and set it as `NEW_ENCRYPTION_KEY` in the one-off maintenance environment. Keep the existing `ENCRYPTION_KEY` key ring available to the script.
3. From `backend/`, run `python scripts/rotate_encryption_key.py`.
4. Set `ENCRYPTION_KEY` to `NEW_KEY,OLD_KEY_1,OLD_KEY_2` (newest first) for the API and worker, then restart both processes.
5. Verify proxy records can be read and test a controlled, authorized node. Keep old keys until verification and backup-retention requirements are satisfied.
6. In a later maintenance window, remove retired keys only after confirming no remaining database rows or retained backups require them.

The rotation script uses a database transaction and aborts without committing if an encrypted value cannot be decrypted. It also upgrades legacy plaintext proxy rows to encrypted values.

## Deployment safety

- Never expose Docker control sockets or Docker TCP APIs directly to the public internet.
- Do not use default development credentials in production. Set `APP_ENV=production`, `SECRET_KEY`, `ADMIN_PASSWORD`, `DATABASE_URL`, and `ENCRYPTION_KEY` through secret configuration.
- Restrict dashboard/API access with HTTPS, least-privilege accounts, firewall rules and an authenticated remote-node protocol.
- Keep bandwidth-sharing workloads disabled until provider authorization, end-user consent, and technical compatibility are verified.
