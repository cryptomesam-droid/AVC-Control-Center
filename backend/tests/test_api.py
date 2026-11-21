import os
import pytest
os.environ.update(APP_ENV="development", RUN_WORKER="0", DATABASE_URL="sqlite:///./test.db")
if os.path.exists("test.db"):
    os.remove("test.db")
from fastapi.testclient import TestClient
from app import config
from app.api import auth as auth_api
from app.database import SessionLocal
from app.main import app
from app.models import Node, LoginAttempt, WorkerHeartbeat
from app.services.crypto import enc, dec

@pytest.fixture
def c():
    with TestClient(app) as client:
        with SessionLocal() as db:
            db.query(LoginAttempt).delete()
            db.commit()
        yield client

def hdr(c):
    r = c.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200 and "avc_session" in c.cookies
    return {}

def test_auth_required(c):
    assert c.get("/api/nodes").status_code == 401

def test_flow_and_encryption_at_rest(c):
    h = hdr(c)
    r = c.post("/api/nodes", json={"name": "n1", "proxy_url": "http://user:secret@127.0.0.1:9", "apps": "honeygain"}, headers=h)
    assert r.status_code == 200 and "secret" not in r.text
    with SessionLocal() as db:
        raw = db.query(Node.proxy_enc).filter_by(name="n1").scalar()
    assert raw.startswith("enc:") and "secret" not in raw
    nid = r.json()["id"]
    assert "tun2socks" in c.get(f"/api/nodes/{nid}/compose", headers=h).text
    c.post("/api/earnings", json={"node_id": nid, "app": "honeygain", "amount": 0.5}, headers=h)
    assert c.get("/api/monitoring/overview", headers=h).json()["earned_today"] == 0.5

def test_login_lockout(c):
    codes = [c.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5] == 429

def test_cookie_login_and_logout(c):
    r = c.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert r.status_code == 200 and "access_token" not in r.json()
    assert "httponly" in r.headers.get("set-cookie", "").lower()
    assert c.get("/api/nodes").status_code == 200
    assert c.post("/api/auth/logout", headers={"Origin": "http://testserver"}).status_code == 200
    assert c.get("/api/nodes").status_code == 401

def test_crypto_roundtrip():
    assert dec(enc("a")) == "a" and dec("legacy-plain") == "legacy-plain"

def test_production_rejects_weak_config(monkeypatch):
    monkeypatch.setattr(config, "DEV", False)
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "admin")
    with pytest.raises(RuntimeError):
        config.validate()

def test_migrations_are_safe_to_run_repeatedly():
    from app.migrations import run_migrations
    first = run_migrations()
    second = run_migrations()
    assert isinstance(first, list)
    assert second == []
    from sqlalchemy import text
    with SessionLocal() as db:
        assert db.execute(text("SELECT 1")).scalar() == 1


def test_production_rejects_malformed_encryption_key(monkeypatch):
    monkeypatch.setattr(config, "DEV", False)
    monkeypatch.setattr(config, "ENCRYPTION_KEY", "not-a-fernet-key")
    with pytest.raises(RuntimeError, match="valid Fernet keys"):
        config.validate(api=False)


def test_monitoring_overview_includes_worker_health(c):
    hdr(c)
    response = c.get("/api/monitoring/overview")
    assert response.status_code == 200
    payload = response.json()
    assert "health_worker" in payload
    assert payload["health_worker"] is None


def test_monitoring_overview_reports_worker_heartbeat(c):
    hdr(c)
    from datetime import datetime
    with SessionLocal() as db:
        db.add(WorkerHeartbeat(worker_name="health-monitor", last_seen=datetime.utcnow(),
                               last_success=datetime.utcnow(), checks_completed=3))
        db.commit()
    worker = c.get("/api/monitoring/overview").json()["health_worker"]
    assert worker["checks_completed"] == 3
    assert worker["last_success"] is not None

def test_remote_agent_configuration_and_operation_history(c, monkeypatch):
    hdr(c)
    node = c.post("/api/nodes", json={"name": "agent-node", "proxy_url": "http://127.0.0.1:8080"}).json()
    nid = node["id"]
    bad = c.put(f"/api/nodes/{nid}/agent", json={"agent_url": "http://example.com", "agent_secret": "x" * 40})
    assert bad.status_code == 422
    configured = c.put(f"/api/nodes/{nid}/agent", json={"agent_url": "http://127.0.0.1:8765", "agent_secret": "s" * 40})
    assert configured.status_code == 200
    assert "agent_secret" not in configured.text
    with SessionLocal() as db:
        stored = db.query(Node).filter_by(id=nid).one()
        assert stored.agent_secret_enc.startswith("enc:")
        assert "s" * 40 not in stored.agent_secret_enc
        assert stored.agent_secret == "s" * 40

    from app.api import nodes as nodes_api
    monkeypatch.setattr(nodes_api, "execute_agent_operation", lambda *a, **k: {"ok": True, "returncode": 0, "stdout": "running", "stderr": ""})
    result = c.post(f"/api/nodes/{nid}/agent/operations", json={"project": "sample_app", "action": "status"})
    assert result.status_code == 200
    assert result.json()["state"] == "succeeded"
    history = c.get(f"/api/nodes/{nid}/agent/operations")
    assert history.status_code == 200 and history.json()[0]["action"] == "status"


def test_agent_client_signing_and_url_validation():
    import hashlib, hmac
    from app.services.agent_client import signed_headers, validate_agent_url
    body = b'{"project":"demo","action":"status"}'
    headers = signed_headers("s" * 40, body, timestamp="1700000000", nonce="n" * 20)
    message = b"1700000000." + (b"n" * 20) + b"." + body
    expected = hmac.new(("s" * 40).encode(), message, hashlib.sha256).hexdigest()
    assert headers["X-AVC-Signature"] == expected
    assert validate_agent_url("http://127.0.0.1:8765", dev=True) == "http://127.0.0.1:8765"
    with pytest.raises(ValueError):
        validate_agent_url("http://example.com", dev=False)


def test_csrf_origin_and_fetch_metadata_protection(c):
    hdr(c)
    bad_origin = c.post("/api/nodes", json={"name": "csrf", "proxy_url": "http://127.0.0.1:8080"},
                        headers={"Origin": "https://evil.example"})
    assert bad_origin.status_code == 403
    cross_site = c.post("/api/auth/logout", json={}, headers={"Sec-Fetch-Site": "cross-site"})
    assert cross_site.status_code == 403
    good = c.post("/api/nodes", json={"name": "same-origin", "proxy_url": "http://127.0.0.1:8080"},
                  headers={"Origin": "http://testserver"})
    assert good.status_code == 200

def test_forwarded_for_is_ignored_without_trusted_proxy(monkeypatch):
    from starlette.requests import Request
    from app.api.auth import _client_key
    monkeypatch.setattr(config, "TRUSTED_PROXY_CIDRS", [])
    scope = {"type": "http", "method": "GET", "path": "/", "headers": [(b"x-forwarded-for", b"1.2.3.4")],
             "client": ("10.0.0.8", 1234), "server": ("testserver", 80), "scheme": "http", "query_string": b""}
    request = Request(scope)
    import hashlib
    assert _client_key(request) == hashlib.sha256(b"10.0.0.8").hexdigest()

def test_forwarded_for_uses_chain_only_from_trusted_proxy(monkeypatch):
    from starlette.requests import Request
    from app.api.auth import _client_key
    monkeypatch.setattr(config, "TRUSTED_PROXY_CIDRS", ["10.0.0.0/8"])
    scope = {"type": "http", "method": "GET", "path": "/",
             "headers": [(b"x-forwarded-for", b"198.51.100.9, 10.0.0.7")],
             "client": ("10.0.0.8", 1234), "server": ("testserver", 80), "scheme": "http", "query_string": b""}
    request = Request(scope)
    import hashlib
    assert _client_key(request) == hashlib.sha256(b"198.51.100.9").hexdigest()
