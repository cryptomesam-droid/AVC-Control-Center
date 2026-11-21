"""Small, ordered SQL migration runner for AVC.

PostgreSQL is the production database. SQLite is retained for local tests and
uses SQLAlchemy metadata creation because the checked-in SQL migrations use
PostgreSQL-specific defaults/types.
"""
from pathlib import Path
from sqlalchemy import text
from .database import engine, Base

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "database" / "migrations"


def _statements(sql: str):
    # The current migration files contain plain SQL statements without
    # procedural blocks or semicolons inside quoted strings.
    return [part.strip() for part in sql.split(";") if part.strip()]


def run_migrations():
    if engine.dialect.name == "sqlite":
        # SQLite is used only for local development/tests in this project.
        Base.metadata.create_all(engine)
        return []

    if engine.dialect.name != "postgresql":
        raise RuntimeError(f"Unsupported database dialect for migrations: {engine.dialect.name}")

    applied_now = []
    files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
    if not files:
        raise RuntimeError(f"No SQL migrations found in {MIGRATIONS_DIR}")

    with engine.begin() as conn:
        # Prevent API and worker processes from applying the same migration
        # concurrently during a coordinated Render startup.
        conn.execute(text("SELECT pg_advisory_xact_lock(741928361)"))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(120) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """))
        applied = set(conn.execute(text("SELECT version FROM schema_migrations")).scalars())

        for path in files:
            version = path.name
            if version in applied:
                continue
            sql = path.read_text(encoding="utf-8")
            for statement in _statements(sql):
                conn.exec_driver_sql(statement)
            conn.execute(
                text("INSERT INTO schema_migrations (version) VALUES (:version)"),
                {"version": version},
            )
            applied_now.append(version)

    return applied_now
