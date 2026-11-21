from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from . import config, worker
from .database import SessionLocal
from .migrations import run_migrations
from .models import Node
from .api import auth, nodes, ips, earnings, monitoring

config.validate()

@asynccontextmanager
async def lifespan(app):
    run_migrations()
    with SessionLocal() as db:
        for n in db.query(Node):          # encrypt any legacy plaintext proxy URLs
            if not n.proxy_enc.startswith("enc:"):
                n.proxy_url = n.proxy_url
        db.commit()
    if config.RUN_WORKER:                 # dev convenience only
        worker.start()
    yield

app = FastAPI(title="AVC Control Center", lifespan=lifespan,
              docs_url="/docs" if config.DEV else None, redoc_url=None, openapi_url="/openapi.json" if config.DEV else None)
for r in (auth, nodes, ips, earnings, monitoring):
    app.include_router(r.router)

@app.middleware("http")
async def request_security(request: Request, call_next):
    # SameSite cookies are a useful layer, but state-changing browser requests
    # also need an origin/fetch-metadata check to mitigate CSRF.
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        fetch_site = request.headers.get("sec-fetch-site", "").lower()
        origin = request.headers.get("origin")
        if fetch_site == "cross-site":
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "Cross-site request rejected"}, status_code=403)
        if origin:
            try:
                parsed = urlsplit(origin)
                origin_host = parsed.netloc.lower()
                request_host = request.headers.get("host", "").lower()
                if parsed.scheme not in {"http", "https"} or not origin_host or origin_host != request_host:
                    raise ValueError("origin mismatch")
            except Exception:
                from fastapi.responses import JSONResponse
                return JSONResponse({"detail": "Invalid request origin"}, status_code=403)
        elif request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "JSON content type required for state-changing requests"}, status_code=403)

    resp = await call_next(request)
    resp.headers.update({
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
    })
    if config.COOKIE_SECURE:
        resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return resp

@app.get("/healthz")
def healthz():
    return {"ok": True}
@app.get("/health")
def health():
     return {"ok": True}

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "dashboard", html=True), name="dashboard")
