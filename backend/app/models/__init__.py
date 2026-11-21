from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Date, ForeignKey
from ..database import Base
from ..services.crypto import enc, dec

class Node(Base):
    __tablename__ = "nodes"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    proxy_enc = Column("proxy_url", String(1000), nullable=False)   # Fernet-encrypted, never plaintext

    @property
    def proxy_url(self):
        return dec(self.proxy_enc)

    @proxy_url.setter
    def proxy_url(self, v):
        self.proxy_enc = enc(v)
    apps = Column(String(300), default="")               # comma-separated app keys
    enabled = Column(Boolean, default=True)
    status = Column(String(10), default="unknown")       # online | slow | offline | unknown
    current_ip = Column(String(64))
    latency_ms = Column(Integer)
    last_check = Column(DateTime)
    agent_url = Column(String(300))
    agent_secret_enc = Column(String(1000))

    @property
    def agent_secret(self):
        return dec(self.agent_secret_enc) if self.agent_secret_enc else None

    @agent_secret.setter
    def agent_secret(self, value):
        self.agent_secret_enc = enc(value) if value else None

class IPRecord(Base):
    __tablename__ = "ip_records"
    id = Column(Integer, primary_key=True)
    node_id = Column(Integer, ForeignKey("nodes.id"), index=True)
    ip = Column(String(64), index=True)
    seen_at = Column(DateTime, default=datetime.utcnow)

class Earning(Base):
    __tablename__ = "earnings"
    id = Column(Integer, primary_key=True)
    node_id = Column(Integer, ForeignKey("nodes.id"), index=True)
    app = Column(String(40))
    amount = Column(Float, nullable=False)               # USD
    day = Column(Date, default=date.today, index=True)

class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True)
    node_id = Column(Integer, index=True)
    level = Column(String(10), default="warn")           # warn | critical
    message = Column(String(300))
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved = Column(Boolean, default=False, index=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id = Column(Integer, primary_key=True)
    client_key = Column(String(128), index=True, nullable=False)
    attempted_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    succeeded = Column(Boolean, default=False, nullable=False)


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"
    id = Column(Integer, primary_key=True)
    worker_name = Column(String(80), unique=True, nullable=False)
    last_seen = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_success = Column(DateTime)
    last_error = Column(String(300))
    checks_completed = Column(Integer, default=0, nullable=False)


class RemoteOperation(Base):
    __tablename__ = "remote_operations"
    id = Column(Integer, primary_key=True)
    node_id = Column(Integer, ForeignKey("nodes.id"), index=True, nullable=False)
    project = Column(String(48), nullable=False)
    action = Column(String(16), nullable=False)
    state = Column(String(16), default="completed", nullable=False)
    ok = Column(Boolean, default=False, nullable=False)
    response = Column(String(5000))
    error = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
