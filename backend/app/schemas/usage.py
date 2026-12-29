from datetime import datetime
from uuid import UUID
from pydantic import BaseModel


class UsageLogItem(BaseModel):
    id: UUID
    method: str
    endpoint: str
    status_code: int
    latency_ms: int
    model: str | None
    succeeded: bool
    created_at: datetime
    user_email: str | None = None


class UsageSummary(BaseModel):
    request_count: int
    success_count: int
    failure_count: int
    average_latency_ms: float
    p95_latency_ms: int
    records: list[UsageLogItem]
