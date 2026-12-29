from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.document import (
    DocumentType,
    CollectionType,
    VerificationStatus,
    LegalStatus,
    IngestionStatus
)


class DocumentUploadResponse(BaseModel):

    id: UUID
    version_id: UUID
    title: str

    document_type: DocumentType
    collection_type: CollectionType

    ingestion_status: IngestionStatus
    verification_status: VerificationStatus
    legal_status: LegalStatus

    issuing_authority: str | None
    act_number: str | None
    source_url: str | None
    version_label: str
    publication_date: date | None
    effective_from: date | None
    effective_to: date | None

    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
