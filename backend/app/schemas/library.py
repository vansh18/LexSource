from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.document import (
    CollectionType,
    DocumentType,
    IngestionStatus,
    VerificationStatus,
)


class LibraryDocumentItem(BaseModel):
    document_id: UUID
    version_id: UUID
    title: str
    document_type: DocumentType
    collection_type: CollectionType
    version_label: str
    ingestion_status: IngestionStatus
    verification_status: VerificationStatus
    source_url: str | None = None
    provision_count: int
    updated_at: datetime


class StructureNode(BaseModel):
    provision_type: str
    provision_number: str | None = None
    text: str
    source_spans: list[dict[str, Any]] = Field(default_factory=list)
    children: list["StructureNode"] = Field(default_factory=list)


StructureNode.model_rebuild()


class LibraryProvisionItem(BaseModel):
    provision_id: UUID
    provision_type: str
    provision_number: str
    citation_label: str
    title: str
    text: str
    page_number: int
    is_omitted: bool
    structure: list[StructureNode] = Field(default_factory=list)


class LibraryProvisionGroup(BaseModel):
    label: str
    provisions: list[LibraryProvisionItem] = Field(default_factory=list)


class LibraryTreeResponse(BaseModel):
    document: LibraryDocumentItem
    groups: list[LibraryProvisionGroup] = Field(default_factory=list)


class LibrarySearchItem(BaseModel):
    provision_id: UUID
    document_id: UUID
    document_title: str
    document_type: DocumentType
    provision_type: str
    provision_number: str
    citation_label: str
    title: str
    excerpt: str
    page_number: int

