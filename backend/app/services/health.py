import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import httpx
from sqlalchemy import func
from ..models import Node, IPRecord, Alert
from ..config import LATENCY_WARN_MS, WEBHOOK_URL

def probe(proxy_url):
    """Fetch our public IP through the proxy. Returns (ip, latency_ms, error)."""
    t = time.time()
    try:
        with httpx.Client(proxy=proxy_url, timeout=10) as c:
            ip = c.get("https://api.ipify.org").text.strip()
        return ip, int((time.time() - t) * 1000), None
    except Exception as e:
        return None, None, str(e)[:150]

def raise_alert(db, node_id, level, msg):
    if db.query(Alert).filter_by(node_id=node_id, message=msg, resolved=False).first():
        return
    db.add(Alert(node_id=node_id, level=level, message=msg))
    if WEBHOOK_URL:
        try:
            httpx.post(WEBHOOK_URL, json={"content": f"[{level}] {msg}"}, timeout=5)
        except Exception:
            pass

def apply_result(db, node, ip, ms, err):
    node.last_check = datetime.utcnow()
    node.latency_ms = ms
    if err:
        node.status = "offline"
        raise_alert(db, node.id, "critical", f"{node.name} is offline: {err}")
        return
    if ip != node.current_ip:
        db.add(IPRecord(node_id=node.id, ip=ip))
        node.current_ip = ip
    node.status = "slow" if ms > LATENCY_WARN_MS else "online"
    if node.status == "slow":
        raise_alert(db, node.id, "warn", f"{node.name} is slow ({ms} ms)")
    for a in db.query(Alert).filter_by(node_id=node.id, resolved=False):   # recovered: close stale alerts
        if ("offline" in a.message) or ("slow" in a.message and node.status == "online"):
            a.resolved = True

def check_nodes(db, nodes):
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda n: probe(n.proxy_url), nodes))
    for n, (ip, ms, err) in zip(nodes, results):
        apply_result(db, n, ip, ms, err)
    db.commit()

def check_all(db):
    check_nodes(db, db.query(Node).filter_by(enabled=True).all())
    # Two nodes sharing one exit IP defeats the point of multiple proxies.
    dup = db.query(Node.current_ip).filter(Node.enabled, Node.status != "offline", Node.current_ip.isnot(None)) \
        .group_by(Node.current_ip).having(func.count(Node.id) > 1).all()
    for (ip,) in dup:
        names = ", ".join(n.name for n in db.query(Node).filter_by(current_ip=ip))
        raise_alert(db, None, "warn", f"Shared exit IP {ip}: {names}")
    db.commit()
