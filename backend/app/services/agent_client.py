"""Authenticated client for pre-provisioned AVC node agents."""
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import urlparse
import httpx


def validate_agent_url(url: str, dev: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (dev and parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}):
        raise ValueError("Agent URL must use HTTPS (HTTP is allowed only for local development)")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Invalid agent URL")
    if parsed.path not in ("", "/"):
        raise ValueError("Agent URL must be an origin, without a path")
    return url.rstrip("/")


def signed_headers(secret: str, body: bytes, timestamp: str | None = None, nonce: str | None = None):
    timestamp = timestamp or str(int(time.time()))
    nonce = nonce or secrets.token_urlsafe(24)
    message = timestamp.encode() + b"." + nonce.encode() + b"." + body
    signature = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return {"Content-Type": "application/json", "X-AVC-Timestamp": timestamp,
            "X-AVC-Nonce": nonce, "X-AVC-Signature": signature}


def execute_agent_operation(url: str, secret: str, project: str, action: str, timeout: float = 20):
    body = json.dumps({"project": project, "action": action}, separators=(",", ":")).encode()
    headers = signed_headers(secret, body)
    with httpx.Client(timeout=timeout, follow_redirects=False, verify=True) as client:
        response = client.post(url + "/v1/operations", content=body, headers=headers)
        response.raise_for_status()
        payload = response.json()
    if not isinstance(payload, dict) or "ok" not in payload:
        raise RuntimeError("Agent returned an invalid response")
    return payload
