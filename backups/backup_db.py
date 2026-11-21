#!/usr/bin/env python3
"""Create and restore PostgreSQL custom-format backups for AVC.

Requires DATABASE_URL and PostgreSQL client tools (pg_dump, pg_restore).
Backups are local files; copy them to encrypted off-site storage separately.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import unquote, urlparse


def pg_environment(database_url: str) -> dict[str, str]:
    parsed = urlparse(database_url)
    if parsed.scheme not in ("postgres", "postgresql") or not parsed.hostname or not parsed.path:
        raise ValueError("DATABASE_URL must be a PostgreSQL URL")
    env = os.environ.copy()
    env.update({
        "PGHOST": parsed.hostname,
        "PGPORT": str(parsed.port or 5432),
        "PGDATABASE": unquote(parsed.path.lstrip("/")),
        "PGUSER": unquote(parsed.username or ""),
        "PGPASSWORD": unquote(parsed.password or ""),
        "PGSSLMODE": env.get("PGSSLMODE", "require"),
    })
    return env


def run(command: list[str], env: dict[str, str]) -> None:
    subprocess.run(command, env=env, check=True)


def backup(args: argparse.Namespace) -> int:
    env = pg_environment(os.environ.get("DATABASE_URL", ""))
    outdir = Path(args.directory).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(outdir, 0o700)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = outdir / f"avc-postgres-{stamp}.dump"
    partial = target.with_suffix(target.suffix + ".partial")
    try:
        run(["pg_dump", "--no-password", "--format=custom", "--file", str(partial)], env)
        os.chmod(partial, 0o600)
        partial.replace(target)
    finally:
        if partial.exists():
            partial.unlink()
    backups = sorted(outdir.glob("avc-postgres-*.dump"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[max(args.keep, 1):]:
        old.unlink()
    print(f"Backup created: {target} ({target.stat().st_size} bytes)")
    return 0


def restore(args: argparse.Namespace) -> int:
    if not args.confirm_target:
        raise SystemExit("Refusing restore: pass --confirm-target to acknowledge that the target database will be overwritten.")
    source = Path(args.file).expanduser().resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise SystemExit("Backup file is missing or empty")
    env = pg_environment(os.environ.get("DATABASE_URL", ""))
    # Use PG* environment so credentials are not embedded in command-line arguments.
    run(["pg_restore", "--no-password", "--exit-on-error", "--verbose", "--dbname", env["PGDATABASE"], str(source)], env)
    print("Restore command completed. Verify application data and migration state before reopening traffic.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--directory", default="./backups/archive")
    b.add_argument("--keep", type=int, default=14)
    b.set_defaults(func=backup)
    r = sub.add_parser("restore")
    r.add_argument("file")
    r.add_argument("--confirm-target", action="store_true")
    r.set_defaults(func=restore)
    args = parser.parse_args()
    if args.action == "backup" and args.keep < 1:
        parser.error("--keep must be at least 1")
    try:
        return args.func(args)
    except (ValueError, subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"Backup operation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
