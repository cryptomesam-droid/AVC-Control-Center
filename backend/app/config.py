import base64, os
# Production is the default. Local-only convenience defaults need APP_ENV=development.
DEV = os.getenv("APP_ENV", "production") == "development"

def _get(name, dev_default=""):
    return os.getenv(name) or (dev_default if DEV else "")

DATABASE_URL = _get("DATABASE_URL", "sqlite:///./avc.db").replace("postgres://", "postgresql://", 1)
SECRET_KEY = _get("SECRET_KEY", "dev-secret-key-not-for-production-use-0000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = _get("ADMIN_PASSWORD", "admin")
ENCRYPTION_KEY = _get("ENCRYPTION_KEY", base64.urlsafe_b64encode(b"0123456789abcdef0123456789abcdef").decode())
TOKEN_MINUTES = int(os.getenv("TOKEN_MINUTES", "720"))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "1" if not DEV else "0") == "1"
COOKIE_NAME = os.getenv("COOKIE_NAME", "avc_session")
LOGIN_WINDOW_SECONDS = int(os.getenv("LOGIN_WINDOW_SECONDS", "300"))
LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "60"))
LATENCY_WARN_MS = int(os.getenv("LATENCY_WARN_MS", "2000"))
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
RUN_WORKER = os.getenv("RUN_WORKER", "0") == "1"   # off by default: run app.worker as its own process
TRUSTED_PROXY_CIDRS = [x.strip() for x in os.getenv("TRUSTED_PROXY_CIDRS", "").split(",") if x.strip()]

def validate(api=True):
    """Refuse to start with missing or weak secrets. The worker needs fewer settings than the API."""
    errs = []
    if not DATABASE_URL: errs.append("DATABASE_URL is required")
    if not ENCRYPTION_KEY:
        errs.append("ENCRYPTION_KEY is required (Fernet key)")
    else:
        # Validate every key at startup; malformed rotation lists must fail closed.
        try:
            from cryptography.fernet import Fernet
            keys = [part.strip().encode() for part in ENCRYPTION_KEY.split(",") if part.strip()]
            if not keys:
                raise ValueError("empty key list")
            for key in keys:
                Fernet(key)
        except Exception:
            errs.append("ENCRYPTION_KEY must contain one or more valid Fernet keys, comma-separated (newest first)")
    try:
        import ipaddress
        for cidr in TRUSTED_PROXY_CIDRS:
            ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        errs.append("TRUSTED_PROXY_CIDRS must contain valid comma-separated IP networks")
    if api:
        if len(SECRET_KEY) < 32: errs.append("SECRET_KEY must be at least 32 characters")
        if not DEV and len(ADMIN_PASSWORD) < 12: errs.append("ADMIN_PASSWORD must be at least 12 characters")
    if errs:
        raise RuntimeError("Config error: " + "; ".join(errs) + ". For local use set APP_ENV=development.")
