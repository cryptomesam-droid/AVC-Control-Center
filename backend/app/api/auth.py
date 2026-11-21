import hashlib, hmac
import ipaddress
from datetime import datetime, timedelta
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import and_, func
from sqlalchemy.orm import Session
from .. import config as C
from ..database import get_db
from ..models import LoginAttempt
from ..schemas import Login

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)

def _client_key(req: Request) -> str:
    """Hash the peer address; trust X-Forwarded-For only from explicit proxy CIDRs.

    Never accept a client-supplied forwarded address from an untrusted peer.
    When a trusted proxy chain is present, walk right-to-left and select the
    first address that is not itself a trusted proxy.
    """
    peer = req.client.host if req.client else "unknown"
    host = peer
    try:
        peer_ip = ipaddress.ip_address(peer)
        trusted = [ipaddress.ip_network(x, strict=False) for x in C.TRUSTED_PROXY_CIDRS]
        if any(peer_ip in network for network in trusted):
            chain = [x.strip() for x in req.headers.get("x-forwarded-for", "").split(",") if x.strip()]
            candidates = []
            for value in chain:
                candidates.append(ipaddress.ip_address(value))
            candidates.append(peer_ip)
            for candidate in reversed(candidates):
                if not any(candidate in network for network in trusted):
                    host = str(candidate)
                    break
    except ValueError:
        # Malformed peer/proxy data is not allowed to influence the key.
        host = peer
    except Exception:
        host = peer
    return hashlib.sha256(host.encode()).hexdigest()

def _set_cookie(response: Response, token: str):
    response.set_cookie(
        key=C.COOKIE_NAME, value=token, httponly=True, secure=C.COOKIE_SECURE,
        samesite="strict", max_age=C.TOKEN_MINUTES * 60, path="/",
    )

@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    key = _client_key(request)
    cutoff = datetime.utcnow() - timedelta(seconds=C.LOGIN_WINDOW_SECONDS)
    recent = db.query(func.count(LoginAttempt.id)).filter(
        and_(LoginAttempt.client_key == key, LoginAttempt.succeeded.is_(False), LoginAttempt.attempted_at >= cutoff)
    ).scalar() or 0
    if recent >= C.LOGIN_MAX_ATTEMPTS:
        raise HTTPException(429, "Too many attempts. Try again in a few minutes.")

    ok = hmac.compare_digest(body.username, C.ADMIN_USER) and hmac.compare_digest(body.password, C.ADMIN_PASSWORD)
    db.add(LoginAttempt(client_key=key, attempted_at=datetime.utcnow(), succeeded=ok))
    # Bound table growth without requiring a separate maintenance service.
    if db.query(func.count(LoginAttempt.id)).scalar() > 10000:
        db.query(LoginAttempt).filter(LoginAttempt.attempted_at < datetime.utcnow() - timedelta(days=7)).delete(synchronize_session=False)
    db.commit()
    if not ok:
        raise HTTPException(401, "Wrong username or password")

    token = jwt.encode({"sub": body.username, "exp": datetime.utcnow() + timedelta(minutes=C.TOKEN_MINUTES)}, C.SECRET_KEY, algorithm="HS256")
    _set_cookie(response, token)
    return {"ok": True}

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(C.COOKIE_NAME, path="/", secure=C.COOKIE_SECURE, httponly=True, samesite="strict")
    return {"ok": True}

def current_user(request: Request, cred: HTTPAuthorizationCredentials = Depends(bearer)):
    token = request.cookies.get(C.COOKIE_NAME)
    if not token and cred:
        token = cred.credentials
    if not token:
        raise HTTPException(401, "Sign in again")
    try:
        payload = jwt.decode(token, C.SECRET_KEY, algorithms=["HS256"])
        return payload["sub"]
    except Exception:
        raise HTTPException(401, "Sign in again")
