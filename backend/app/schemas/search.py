from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.document import DocumentType


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1_500)
    limit: int = Field(default=5, ge=1, le=20)
    document_type: DocumentType | None = None


class SearchHit(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_version_id: UUID
    provision_id: UUID
    document_title: str
    document_type: DocumentType
    version_label: str
    citation: str
    citation_label: str
    provision_title: str
    text: str
    search_text: str
    source_url: str | None
    source_spans: list[dict[str, Any]]
    page_numbers: list[int]
    semantic_score: float | None
    keyword_score: float | None
    hybrid_score: float
    matched_by: list[str]


class SearchResponse(BaseModel):
    query: str
    search_mode: str
    results: list[SearchHit]
    warnings: list[str] = Field(default_factory=list)
