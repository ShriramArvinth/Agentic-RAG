from typing import Dict, Any, Callable, Awaitable
from pydantic import BaseModel

class CheckResult(BaseModel):
    service: str
    status: str  # 'healthy' | 'unhealthy'
    response_time: float | None = None
    error: str | None = None

# Type alias for check functions
CheckFunction = Callable[[], Awaitable[str]]

class CheckFunctionApiRecord(BaseModel):
    path: str
    name: str

class CheckFunctionApis(BaseModel):
    routes: list[CheckFunctionApiRecord]

class HealthResponse(BaseModel):
    service: str
    status: str
    timestamp: str | None = None
    correlation_id: str | None = None
