import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.usage_log import UsageLog
from app.models.user import User
from app.schemas.usage import UsageLogItem, UsageSummary
from app.services.auth import get_current_user


router = APIRouter(prefix="/api/v1/usage", tags=["Usage"])


@router.get("", response_model=UsageSummary)
def read_usage(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UsageSummary:
    query = db.query(UsageLog, User.email).outerjoin(User, User.id == UsageLog.user_id)
    if not user.is_admin:
        query = query.filter(UsageLog.user_id == user.id)
    rows = query.order_by(UsageLog.created_at.desc()).limit(limit).all()
    latencies = sorted(row[0].latency_ms for row in rows)
    count = len(rows)
    return UsageSummary(
        request_count=count,
        success_count=sum(1 for log, _ in rows if log.succeeded),
        failure_count=sum(1 for log, _ in rows if not log.succeeded),
        average_latency_ms=round(sum(latencies) / count, 1) if count else 0.0,
        p95_latency_ms=latencies[max(0, math.ceil(count * 0.95) - 1)] if count else 0,
        records=[UsageLogItem(
            id=log.id, method=log.method, endpoint=log.endpoint,
            status_code=log.status_code, latency_ms=log.latency_ms,
            model=log.model, succeeded=log.succeeded,
            created_at=log.created_at, user_email=email,
        ) for log, email in rows],
    )
