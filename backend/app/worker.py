"""Health sweeps. Runs in-process with the API, or standalone: python -m app.worker"""
import threading, time
from . import config
from .config import CHECK_INTERVAL
from .database import SessionLocal
from .migrations import run_migrations
from .models import WorkerHeartbeat
from .services.health import check_all
from datetime import datetime

def run_forever():
    while True:
        db = SessionLocal()
        try:
            check_all(db)
            heartbeat = db.query(WorkerHeartbeat).filter_by(worker_name="health-monitor").one_or_none()
            if heartbeat is None:
                heartbeat = WorkerHeartbeat(worker_name="health-monitor", checks_completed=0)
                db.add(heartbeat)
            heartbeat.last_seen = datetime.utcnow()
            heartbeat.last_success = heartbeat.last_seen
            heartbeat.last_error = None
            heartbeat.checks_completed = (heartbeat.checks_completed or 0) + 1
            db.commit()
        except Exception as e:
            db.rollback()
            print("worker error:", str(e)[:300])
            try:
                heartbeat = db.query(WorkerHeartbeat).filter_by(worker_name="health-monitor").one_or_none()
                if heartbeat is None:
                    heartbeat = WorkerHeartbeat(worker_name="health-monitor", checks_completed=0)
                    db.add(heartbeat)
                heartbeat.last_seen = datetime.utcnow()
                heartbeat.last_error = str(e)[:300]
                db.commit()
            except Exception:
                db.rollback()
        finally:
            db.close()
        time.sleep(max(5, CHECK_INTERVAL))

def start():
    threading.Thread(target=run_forever, daemon=True, name="avc-worker").start()

if __name__ == "__main__":
    config.validate(api=False)
    run_migrations()
    run_forever()
