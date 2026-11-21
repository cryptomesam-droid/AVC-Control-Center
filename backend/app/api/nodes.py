import re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Node, IPRecord, Earning, Alert, RemoteOperation
from ..schemas import NodeIn, NodePatch, AgentConfigIn, AgentOperationIn
from ..services.compose import build_compose
from ..services.health import check_nodes
from ..services.agent_client import validate_agent_url, execute_agent_operation
from .. import config
from .auth import current_user

router = APIRouter(prefix="/api/nodes", tags=["nodes"], dependencies=[Depends(current_user)])

def out(n):
    return {"id": n.id, "name": n.name, "proxy": re.sub(r"//[^@/]+@", "//***@", n.proxy_url), "apps": n.apps,
            "enabled": n.enabled, "status": n.status, "ip": n.current_ip, "latency_ms": n.latency_ms,
            "last_check": n.last_check.isoformat() + "Z" if n.last_check else None,
            "agent_configured": bool(n.agent_url and n.agent_secret_enc)}

def get(db, node_id):
    n = db.get(Node, node_id)
    if not n:
        raise HTTPException(404, "Node not found")
    return n

@router.get("")
def list_nodes(db: Session = Depends(get_db)):
    return [out(n) for n in db.query(Node).order_by(Node.name)]

@router.post("")
def add_node(body: NodeIn, db: Session = Depends(get_db)):
    if db.query(Node).filter_by(name=body.name).first():
        raise HTTPException(409, "A node with that name already exists")
    n = Node(**body.model_dump())
    db.add(n); db.commit()
    return out(n)

@router.patch("/{node_id}")
def patch_node(node_id: int, body: NodePatch, db: Session = Depends(get_db)):
    n = get(db, node_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(n, k, v)
    db.commit()
    return out(n)

@router.delete("/{node_id}")
def delete_node(node_id: int, db: Session = Depends(get_db)):
    n = get(db, node_id)
    for m in (IPRecord, Earning, Alert):
        db.query(m).filter_by(node_id=n.id).delete()
    db.delete(n); db.commit()
    return {"ok": True}

@router.post("/{node_id}/check")
def check_now(node_id: int, db: Session = Depends(get_db)):
    n = get(db, node_id)
    check_nodes(db, [n])
    return out(n)

@router.get("/{node_id}/compose", response_class=PlainTextResponse)
def compose(node_id: int, db: Session = Depends(get_db)):
    return build_compose(get(db, node_id))


@router.put("/{node_id}/agent")
def configure_agent(node_id: int, body: AgentConfigIn, db: Session = Depends(get_db)):
    n = get(db, node_id)
    try:
        n.agent_url = validate_agent_url(body.agent_url, dev=config.DEV)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    n.agent_secret = body.agent_secret
    db.commit()
    return {"ok": True, "node_id": n.id, "agent_url": n.agent_url, "agent_configured": True}


@router.post("/{node_id}/agent/operations")
def run_agent_operation(node_id: int, body: AgentOperationIn, db: Session = Depends(get_db)):
    n = get(db, node_id)
    if not n.agent_url or not n.agent_secret_enc:
        raise HTTPException(409, "Remote agent is not configured for this node")
    record = RemoteOperation(node_id=n.id, project=body.project, action=body.action, state="running")
    db.add(record); db.commit(); db.refresh(record)
    try:
        result = execute_agent_operation(n.agent_url, n.agent_secret, body.project, body.action)
        record.ok = bool(result.get("ok"))
        record.state = "succeeded" if record.ok else "failed"
        record.response = str(result)[:5000]
        if not record.ok:
            record.error = str(result.get("stderr") or "Agent operation failed")[:500]
    except Exception as exc:
        record.ok = False
        record.state = "failed"
        record.error = f"{type(exc).__name__}: {str(exc)}"[:500]
    db.commit()
    return {"id": record.id, "node_id": record.node_id, "project": record.project,
            "action": record.action, "state": record.state, "ok": record.ok,
            "response": record.response, "error": record.error,
            "created_at": record.created_at.isoformat() + "Z"}


@router.get("/{node_id}/agent/operations")
def agent_operation_history(node_id: int, limit: int = 50, db: Session = Depends(get_db)):
    get(db, node_id)
    limit = max(1, min(limit, 100))
    rows = db.query(RemoteOperation).filter_by(node_id=node_id).order_by(RemoteOperation.created_at.desc()).limit(limit).all()
    return [{"id": r.id, "project": r.project, "action": r.action, "state": r.state,
             "ok": r.ok, "error": r.error, "created_at": r.created_at.isoformat() + "Z"}
            for r in rows]
