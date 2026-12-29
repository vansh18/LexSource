from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.document import DocumentType
from app.schemas.answer import AnswerRequest, AnswerResponse


class CreateResearchThreadRequest(AnswerRequest):
    pass


class AddResearchTurnRequest(AnswerRequest):
    pass


class ResearchTurnResponse(BaseModel):
    turn_id: UUID
    question: str
    answer: AnswerResponse
    created_at: datetime


class ResearchThreadSummary(BaseModel):
    thread_id: UUID
    title: str
    turn_count: int = Field(ge=0)
    is_pinned: bool = False
    created_at: datetime
    updated_at: datetime


class ResearchThreadResponse(ResearchThreadSummary):
    document_type: DocumentType | None = None
    turns: list[ResearchTurnResponse] = Field(default_factory=list)


class PinResearchThreadRequest(BaseModel):
    pinned: bool
