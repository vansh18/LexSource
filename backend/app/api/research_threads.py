import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.research_thread import ResearchThread, ResearchTurn
from app.models.user import User
from app.schemas.research_thread import (
    AddResearchTurnRequest,
    CreateResearchThreadRequest,
    ResearchThreadResponse,
    ResearchThreadSummary,
    ResearchTurnResponse,
    PinResearchThreadRequest,
)
from app.schemas.answer import AnswerRequest
from app.services.answer_generation import (
    AnswerModelNotConfigured,
    AnswerProviderError,
    generate_grounded_answer,
)
from app.services.auth import get_current_user


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/research/threads", tags=["Research Threads"])
CONTEXT_TURNS = 4


def _answer_request(
    db: Session,
    request: AnswerRequest,
    context: list[dict[str, str]],
    user_id: UUID,
) -> dict:
    try:
        return generate_grounded_answer(
            db,
            request.question.strip(),
            result_limit=request.result_limit,
            document_type=request.document_type,
            conversation_context=context,
            user_id=user_id,
        )
    except AnswerModelNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AnswerProviderError as exc:
        logger.exception("Research thread answer provider request failed")
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def _thread_detail(db: Session, thread: ResearchThread) -> ResearchThreadResponse:
    turns = (
        db.query(ResearchTurn)
        .filter(ResearchTurn.thread_id == thread.id)
        .order_by(ResearchTurn.created_at.asc(), ResearchTurn.id.asc())
        .all()
    )
    return ResearchThreadResponse(
        thread_id=thread.id,
        title=thread.title,
        turn_count=len(turns),
        is_pinned=thread.is_pinned,
        document_type=turns[0].document_type if turns else None,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
        turns=[
            ResearchTurnResponse(
                turn_id=turn.id,
                question=turn.question,
                answer=turn.answer,
                created_at=turn.created_at,
            )
            for turn in turns
        ],
    )


def _save_turn(
    db: Session,
    thread: ResearchThread,
    request: AnswerRequest,
    context: list[dict[str, str]],
    user_id: UUID,
) -> ResearchThreadResponse:
    question = request.question.strip()
    answer = _answer_request(db, request, context, user_id)
    turn = ResearchTurn(
        thread_id=thread.id,
        question=question,
        document_type=request.document_type.value if request.document_type else None,
        answer=jsonable_encoder(answer),
    )
    thread.updated_at = func.now()
    db.add(turn)
    db.commit()
    db.refresh(thread)
    return _thread_detail(db, thread)


@router.post("", response_model=ResearchThreadResponse)
def create_research_thread(
    request: CreateResearchThreadRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> ResearchThreadResponse:
    question = request.question.strip()
    if len(question) < 2:
        raise HTTPException(status_code=422, detail="Question must contain at least 2 characters.")

    title = question if len(question) <= 200 else f"{question[:197].rstrip()}..."
    thread = ResearchThread(title=title, user_id=http_request.state.user.id)
    db.add(thread)
    db.flush()
    try:
        return _save_turn(db, thread, request, [], http_request.state.user.id)
    except Exception:
        db.rollback()
        raise


@router.post("/{thread_id}/turns", response_model=ResearchThreadResponse)
def add_research_turn(
    thread_id: UUID,
    request: AddResearchTurnRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> ResearchThreadResponse:
    question = request.question.strip()
    if len(question) < 2:
        raise HTTPException(status_code=422, detail="Question must contain at least 2 characters.")
    thread = db.query(ResearchThread).filter(
        ResearchThread.id == thread_id,
        ResearchThread.user_id == http_request.state.user.id,
    ).first()
    if thread is None:
        raise HTTPException(status_code=404, detail="Research thread not found.")

    prior_turns = (
        db.query(ResearchTurn)
        .filter(ResearchTurn.thread_id == thread_id)
        .order_by(desc(ResearchTurn.created_at), desc(ResearchTurn.id))
        .limit(CONTEXT_TURNS)
        .all()
    )
    context = [
        {
            "question": turn.question,
            "answer": str(turn.answer.get("answer", ""))[:1200],
        }
        for turn in reversed(prior_turns)
    ]
    return _save_turn(db, thread, request, context, http_request.state.user.id)


@router.get("", response_model=list[ResearchThreadSummary])
def list_research_threads(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ResearchThreadSummary]:
    turn_count = (
        db.query(func.count(ResearchTurn.id))
        .filter(ResearchTurn.thread_id == ResearchThread.id)
        .correlate(ResearchThread)
        .scalar_subquery()
    )
    rows = (
        db.query(ResearchThread, turn_count.label("turn_count"))
        .filter(or_(ResearchThread.user_id == user.id, ResearchThread.user_id.is_(None) if user.is_admin else False))
        .order_by(desc(ResearchThread.is_pinned), desc(ResearchThread.updated_at))
        .limit(limit)
        .all()
    )
    return [
        ResearchThreadSummary(
            thread_id=thread.id,
            title=thread.title,
            turn_count=count,
            is_pinned=thread.is_pinned,
            created_at=thread.created_at,
            updated_at=thread.updated_at,
        )
        for thread, count in rows
    ]


@router.get("/{thread_id}", response_model=ResearchThreadResponse)
def get_research_thread(
    thread_id: UUID,
    http_request: Request,
    db: Session = Depends(get_db),
) -> ResearchThreadResponse:
    thread = db.query(ResearchThread).filter(
        ResearchThread.id == thread_id,
        or_(ResearchThread.user_id == http_request.state.user.id,
            ResearchThread.user_id.is_(None) if http_request.state.user.is_admin else False),
    ).first()
    if thread is None:
        raise HTTPException(status_code=404, detail="Research thread not found.")
    return _thread_detail(db, thread)


@router.patch("/{thread_id}/pin", response_model=ResearchThreadSummary)
def pin_research_thread(
    thread_id: UUID,
    request: PinResearchThreadRequest,
    http_request: Request,
    db: Session = Depends(get_db),
) -> ResearchThreadSummary:
    thread = db.query(ResearchThread).filter(
        ResearchThread.id == thread_id,
        or_(ResearchThread.user_id == http_request.state.user.id,
            ResearchThread.user_id.is_(None) if http_request.state.user.is_admin else False),
    ).first()
    if thread is None:
        raise HTTPException(status_code=404, detail="Research thread not found.")
    thread.is_pinned = request.pinned
    thread.updated_at = func.now()
    db.commit()
    db.refresh(thread)
    count = db.query(func.count(ResearchTurn.id)).filter(
        ResearchTurn.thread_id == thread.id
    ).scalar() or 0
    return ResearchThreadSummary(
        thread_id=thread.id,
        title=thread.title,
        turn_count=count,
        is_pinned=thread.is_pinned,
        created_at=thread.created_at,
        updated_at=thread.updated_at,
    )
