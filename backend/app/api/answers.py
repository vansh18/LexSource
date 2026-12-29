import logging

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.research_query import ResearchQuery
from app.models.user import User
from app.services.auth import get_current_user
from app.schemas.answer import AnswerRequest, AnswerResponse, ResearchHistoryItem
from app.services.answer_generation import (
    AnswerModelNotConfigured,
    AnswerProviderError,
    generate_grounded_answer,
)


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/answers", tags=["Answers"])


@router.post("", response_model=AnswerResponse)
def answer_from_corpus(
    request: AnswerRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> AnswerResponse:
    question = request.question.strip()
    if len(question) < 2:
        raise HTTPException(status_code=422, detail="Question must contain at least 2 characters.")

    try:
        result = generate_grounded_answer(
            db,
            question,
            result_limit=request.result_limit,
            document_type=request.document_type,
            user_id=http_request.state.user.id,
        )
        record = ResearchQuery(
            user_id=http_request.state.user.id,
            question=question,
            document_type=request.document_type.value if request.document_type else None,
            status=result["status"],
            result=jsonable_encoder(result),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return {
            **result,
            "query_id": record.id,
            "created_at": record.created_at,
        }
    except AnswerModelNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AnswerProviderError as exc:
        logger.exception("Grounded answer provider request failed")
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc


@router.get("", response_model=list[ResearchHistoryItem])
def list_research_history(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResearchHistoryItem]:
    records = (
        db.query(ResearchQuery)
        .filter(ResearchQuery.user_id == user.id)
        .order_by(desc(ResearchQuery.created_at))
        .limit(limit)
        .all()
    )
    return [
        ResearchHistoryItem(
            query_id=record.id,
            question=record.question,
            status=record.status,
            created_at=record.created_at,
        )
        for record in records
    ]


@router.get("/{query_id}", response_model=AnswerResponse)
def get_research_query(
    query_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AnswerResponse:
    record = db.query(ResearchQuery).filter(ResearchQuery.id == query_id, ResearchQuery.user_id == user.id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Saved research query not found.")
    return {
        **record.result,
        "query_id": record.id,
        "created_at": record.created_at,
    }
