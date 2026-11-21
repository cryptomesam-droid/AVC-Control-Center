
## Database migrations

Production PostgreSQL schema changes are applied from `database/migrations/`
when the API or worker starts. Applied migration filenames are recorded in
`schema_migrations`; a PostgreSQL advisory transaction lock prevents two
services from applying the same migration concurrently. Keep migration files
ordered and append new numbered SQL files rather than editing migrations that
have already shipped. SQLite is supported for local development/tests and
uses SQLAlchemy metadata creation; production deployment should use PostgreSQL.


### Authentication behavior

The web dashboard authenticates with an HttpOnly SameSite=Strict cookie. In
production, `COOKIE_SECURE=1` must be used behind HTTPS. Login failures are
tracked in the database and shared across API instances. Apply migration
`003_login_attempts.sql` before deploying the updated API.
