from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Node, Earning
from ..schemas import EarningIn
from .auth import current_user

router = APIRouter(prefix="/api/earnings", tags=["earnings"], dependencies=[Depends(current_user)])

@router.post("")
def add(body: EarningIn, db: Session = Depends(get_db)):
    if not db.get(Node, body.node_id):
        raise HTTPException(404, "Node not found")
    e = Earning(node_id=body.node_id, app=body.app.lower(), amount=body.amount, day=body.day or date.today())
    db.add(e); db.commit()
    return {"id": e.id}

@router.get("/summary")
def summary(days: int = 30, db: Session = Depends(get_db)):
    days = max(1, min(days, 365))
    since = date.today() - timedelta(days=days - 1)
    def group(col, join=False):
        s = db.query(col, func.sum(Earning.amount)).filter(Earning.day >= since)
        if join:
            s = s.join(Node, Node.id == Earning.node_id)
        return [{"key": k, "amount": round(v, 4)} for k, v in s.group_by(col).order_by(func.sum(Earning.amount).desc())]
    by_day = {d: a for d, a in db.query(Earning.day, func.sum(Earning.amount)).filter(Earning.day >= since).group_by(Earning.day)}
    series = []
    for i in range(days):
        d = since + timedelta(i)
        series.append({"key": d.isoformat(), "amount": round(by_day.get(d, 0), 4)})
    return {"total": round(sum(s["amount"] for s in series), 4), "by_day": series,
            "by_app": group(Earning.app), "by_node": group(Node.name, join=True)}
