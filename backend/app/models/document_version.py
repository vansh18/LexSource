import uuid
from datetime import date, datetime

from sqlalchemy import (
    String,
    Date,
    DateTime,
    Boolean,
    ForeignKey,
    Text,
    func
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class DocumentVersion(Base):

    __tablename__ = "document_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    content_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    file_size_bytes: Mapped[int] = mapped_column(
        nullable=False
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("legal_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    version_label: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    publication_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    effective_from: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    effective_to: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    storage_path: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    source_url: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    sha256_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True
    )

    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )