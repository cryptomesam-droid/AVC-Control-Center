from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Node, Earning, Alert, WorkerHeartbeat
from .auth import current_user

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"], dependencies=[Depends(current_user)])

@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    count = lambda *f: db.query(func.count(Node.id)).filter(*f).scalar()
    today = db.query(func.coalesce(func.sum(Earning.amount), 0)).filter(Earning.day == date.today()).scalar()
    heartbeat = db.query(WorkerHeartbeat).filter_by(worker_name="health-monitor").one_or_none()
    worker = None
    if heartbeat:
        worker = {"last_seen": heartbeat.last_seen.isoformat() + "Z" if heartbeat.last_seen else None,
                  "last_success": heartbeat.last_success.isoformat() + "Z" if heartbeat.last_success else None,
                  "last_error": heartbeat.last_error, "checks_completed": heartbeat.checks_completed}
    return {"nodes": count(), "online": count(Node.status == "online"), "slow": count(Node.status == "slow"),
            "offline": count(Node.status == "offline"), "earned_today": round(today, 4),
            "open_alerts": db.query(func.count(Alert.id)).filter_by(resolved=False).scalar(),
            "health_worker": worker}

@router.get("/alerts")
def alerts(open_only: bool = True, db: Session = Depends(get_db)):
    q = db.query(Alert).order_by(Alert.created_at.desc())
    if open_only:
        q = q.filter_by(resolved=False)
    return [{"id": a.id, "level": a.level, "message": a.message, "created_at": a.created_at.isoformat() + "Z"} for a in q.limit(100)]

@router.post("/alerts/{alert_id}/resolve")
def resolve(alert_id: int, db: Session = Depends(get_db)):
    a = db.get(Alert, alert_id)
    if not a:
        raise HTTPException(404, "Alert not found")
    a.resolved = True; db.commit()
    return {"ok": True}
