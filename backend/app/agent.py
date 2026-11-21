"""Minimal authenticated AVC node agent.

The agent only operates on pre-provisioned Compose project directories beneath
AVC_AGENT_PROJECTS_DIR. It never accepts shell commands or arbitrary Compose YAML.
"""
import hashlib
import hmac
import json
import os
import re
import subprocess
import threading
import time
import sqlite3
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

app = FastAPI(title="AVC Node Agent", version="0.1.0")
_SECRET = os.getenv("AVC_AGENT_SHARED_SECRET", "")
_PROJECTS_DIR = Path(os.getenv("AVC_AGENT_PROJECTS_DIR", "/opt/avc/projects")).resolve()
_MAX_SKEW = int(os.getenv("AVC_AGENT_MAX_CLOCK_SKEW", "300"))
_NONCE_DB = Path(os.getenv("AVC_AGENT_NONCE_DB", "/var/lib/avc-agent/nonces.sqlite3"))
_nonce_lock = threading.Lock()


def _consume_nonce(nonce: str, expires_at: int) -> bool:
    """Persist nonce use across agent restarts; unique key prevents replay races."""
    _NONCE_DB.parent.mkdir(parents=True, exist_ok=True)
    with _nonce_lock:
        conn = sqlite3.connect(_NONCE_DB, timeout=10)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE IF NOT EXISTS used_nonces (nonce TEXT PRIMARY KEY, expires_at INTEGER NOT NULL)")
            conn.execute("DELETE FROM used_nonces WHERE expires_at < ?", (int(time.time()),))
            conn.execute("INSERT INTO used_nonces (nonce, expires_at) VALUES (?, ?)", (nonce, expires_at))
            conn.commit()
            try:
                _NONCE_DB.chmod(0o600)
            except OSError:
                pass
            return True
        except sqlite3.IntegrityError:
            conn.rollback()
            return False
        finally:
            conn.close()
_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$")

class Operation(BaseModel):
    project: str = Field(min_length=1, max_length=48)
    action: str


def _verify(raw: bytes, timestamp: str, nonce: str, signature: str):
    if len(_SECRET) < 32:
        raise HTTPException(503, "Agent secret is not configured securely")
    try:
        ts = int(timestamp)
    except (TypeError, ValueError):
        raise HTTPException(401, "Invalid request timestamp")
    now = int(time.time())
    if abs(now - ts) > _MAX_SKEW:
        raise HTTPException(401, "Request timestamp outside allowed window")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,96}", nonce or ""):
        raise HTTPException(401, "Invalid request nonce")
    message = timestamp.encode() + b"." + nonce.encode() + b"." + raw
    expected = hmac.new(_SECRET.encode(), message, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature or ""):
        raise HTTPException(401, "Invalid request signature")
    if not _consume_nonce(nonce, now + _MAX_SKEW):
        raise HTTPException(409, "Request nonce already used")


def _project_file(name: str) -> Path:
    if not _NAME.fullmatch(name):
        raise HTTPException(422, "Invalid project name")
    root = _PROJECTS_DIR
    path = (root / name / "compose.yaml").resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(404, "Pre-provisioned project not found")
    return path


def _docker(args: list[str]) -> dict:
    try:
        result = subprocess.run(["docker", *args], cwd=str(_PROJECTS_DIR), capture_output=True,
                                text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(503, f"Docker operation unavailable: {type(exc).__name__}")
    return {"ok": result.returncode == 0, "returncode": result.returncode,
            "stdout": result.stdout[-4000:], "stderr": result.stderr[-2000:]}

@app.get("/health")
def health():
    return {"service": "avc-node-agent", "configured": len(_SECRET) >= 32}

@app.post("/v1/operations")
async def operate(request: Request, x_avc_timestamp: str = Header(default=""),
                  x_avc_nonce: str = Header(default=""), x_avc_signature: str = Header(default="")):
    raw = await request.body()
    _verify(raw, x_avc_timestamp, x_avc_nonce, x_avc_signature)
    try:
        body = Operation.model_validate_json(raw)
    except Exception:
        raise HTTPException(400, "Invalid operation payload")
    compose = _project_file(body.project)
    if body.action not in {"start", "stop", "restart", "status"}:
        raise HTTPException(422, "Unsupported operation")
    base = ["compose", "-f", str(compose), "-p", body.project]
    commands = {
        "start": base + ["up", "-d", "--remove-orphans"],
        "stop": base + ["down", "--remove-orphans"],
        "restart": base + ["restart"],
        "status": base + ["ps", "--all"],
    }
    result = _docker(commands[body.action])
    return {"project": body.project, "action": body.action, **result}
