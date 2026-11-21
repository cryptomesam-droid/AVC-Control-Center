# AVC PostgreSQL backup and recovery

## Requirements

- PostgreSQL client tools (`pg_dump`, `pg_restore`) installed on the machine running the command.
- `DATABASE_URL` set to the intended PostgreSQL database. Use the private Render database URL for production; never commit it.
- A separate encrypted off-site destination for copies. The script creates local database dumps only; it does not upload them off-site.

## Create a backup

```bash
export DATABASE_URL='postgresql://USER:PASSWORD@HOST:5432/DATABASE'
python3 backups/backup_db.py backup --directory /var/backups/avc --keep 14
```

The script creates a PostgreSQL custom-format dump, restricts the directory to owner access, sets the dump to mode `0600`, and retains the newest 14 dumps by default. Use a protected service environment or secret manager for `DATABASE_URL`; do not put it in shell history or source control.

## Restore

**Restore is a potentially destructive production operation.** First provision an isolated recovery database, point `DATABASE_URL` at that database, and verify the backup file. Then run:

```bash
python3 backups/backup_db.py restore /path/to/avc-postgres-YYYYMMDDTHHMMSSZ.dump --confirm-target
```

The command restores into the database named by `DATABASE_URL`. It does not drop existing objects automatically. For a clean recovery, use a newly created empty database. After restore, run the application's migration command, verify row counts and login/node records, and test the application before switching traffic.

## Operational requirements not automated here

- Schedule the backup command using the hosting platform's scheduler or a protected cron job.
- Copy each dump to encrypted off-site storage with restricted access and a separate retention policy.
- Keep the encryption keys needed to decrypt proxy credentials in a separate secrets manager. A database dump alone is not sufficient to recover encrypted credentials.
- Perform a restore drill at least quarterly and record recovery time and data-loss window.
- Monitor backup exit status, file size and age. A successful command is not proof of a valid recovery until a restore test passes.

Never store database dumps, credentials, `.env` files or encryption keys in GitHub.
