from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Node, IPRecord
from .auth import current_user

router = APIRouter(prefix="/api/ips", tags=["ips"], dependencies=[Depends(current_user)])

@router.get("")
def history(limit: int = 200, db: Session = Depends(get_db)):
    rows = db.query(IPRecord, Node.name).join(Node, Node.id == IPRecord.node_id) \
        .order_by(IPRecord.seen_at.desc()).limit(min(limit, 1000))
    return [{"node": name, "ip": r.ip, "seen_at": r.seen_at.isoformat() + "Z"} for r, name in rows]

@router.get("/duplicates")
def duplicates(db: Session = Depends(get_db)):
    dups = db.query(Node.current_ip).filter(Node.enabled, Node.current_ip.isnot(None)) \
        .group_by(Node.current_ip).having(func.count(Node.id) > 1).all()
    return [{"ip": ip, "nodes": [n.name for n in db.query(Node).filter_by(current_ip=ip)]} for (ip,) in dups]
