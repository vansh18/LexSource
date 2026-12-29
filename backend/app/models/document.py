import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    String,
    Text,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    func
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class CollectionType(str, Enum):
    OFFICIAL = "OFFICIAL"
    FIRM = "FIRM"
    MATTER = "MATTER"
    PERSONAL = "PERSONAL"


class DocumentType(str, Enum):
    ACT = "ACT"
    RULE = "RULE"
    NOTIFICATION = "NOTIFICATION"
    REGULATION = "REGULATION"
    OTHER = "OTHER"


class VerificationStatus(str, Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class LegalStatus(str, Enum):
    IN_FORCE = "IN_FORCE"
    PARTIALLY_IN_FORCE = "PARTIALLY_IN_FORCE"
    AMENDED = "AMENDED"
    REPEALED = "REPEALED"
    SUPERSEDED = "SUPERSEDED"
    UNKNOWN = "UNKNOWN"


class IngestionStatus(str, Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


class LegalDocument(Base):

    __tablename__ = "legal_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False
    )

    document_type: Mapped[DocumentType] = mapped_column(
        SQLEnum(DocumentType),
        nullable=False
    )

    collection_type: Mapped[CollectionType] = mapped_column(
        SQLEnum(CollectionType),
        nullable=False
    )

    issuing_authority: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    act_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    source_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    verification_status: Mapped[VerificationStatus] = (
        mapped_column(
            SQLEnum(VerificationStatus),
            default=VerificationStatus.PENDING,
            nullable=False
        )
    )

    legal_status: Mapped[LegalStatus] = mapped_column(
        SQLEnum(LegalStatus),
        default=LegalStatus.UNKNOWN,
        nullable=False
    )

    ingestion_status: Mapped[IngestionStatus] = mapped_column(
        SQLEnum(IngestionStatus),
        default=IngestionStatus.UPLOADED,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
