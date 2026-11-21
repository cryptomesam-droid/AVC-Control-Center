from datetime import date
from typing import Optional
from pydantic import BaseModel, Field

class Login(BaseModel):
    username: str
    password: str

class NodeIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    proxy_url: str = Field(pattern=r"^(http|https|socks5|socks5h)://.+")
    apps: str = ""

class NodePatch(BaseModel):
    enabled: Optional[bool] = None
    apps: Optional[str] = None

class EarningIn(BaseModel):
    node_id: int
    app: str
    amount: float = Field(ge=0)
    day: Optional[date] = None

class AgentConfigIn(BaseModel):
    agent_url: str = Field(min_length=8, max_length=300)
    agent_secret: str = Field(min_length=32, max_length=256)

class AgentOperationIn(BaseModel):
    project: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$")
    action: str = Field(pattern=r"^(start|stop|restart|status)$")
