from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.document import DocumentType
from app.schemas.search import SearchHit


class AnswerRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2_000)
    result_limit: int = Field(default=5, ge=1, le=10)
    document_type: DocumentType | None = None

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        question = value.strip()
        if len(question) < 2:
            raise ValueError("Question must contain at least 2 non-whitespace characters.")
        if any(ord(char) < 32 and char not in "\t\n\r" for char in question):
            raise ValueError("Question contains unsupported control characters.")
        return question


class AnswerResponse(BaseModel):
    query_id: UUID | None = None
    created_at: datetime | None = None
    question: str
    status: Literal["ANSWERED", "REFUSED"]
    answer: str
    citations: list[SearchHit] = Field(default_factory=list)
    closest_matches: list[SearchHit] = Field(default_factory=list)
    refusal_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    model: str | None = None


class ResearchHistoryItem(BaseModel):
    query_id: UUID
    question: str
    status: Literal["ANSWERED", "REFUSED"]
    created_at: datetime
