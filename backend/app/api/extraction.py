import logging
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db

from app.models.document import (
    LegalDocument,
    IngestionStatus
)

from app.models.document_version import DocumentVersion
from app.models.legal_provision import LegalChunk
from app.models.user import User
from app.services.auth import get_current_user

from app.services.ingestion.extraction_service import (
    extract_document
)

from app.services.ingestion.extraction_storage import (
    save_extraction
)
from app.services.legal_structure import (
    parse_legal_document,
    persist_legal_provisions,
)
from app.services.retrieval import (
    generate_embeddings_for_version,
    rebuild_chunks_for_version,
)
from app.services.retrieval.hybrid_search import invalidate_semantic_snapshot_cache


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Document Extraction"]
)
logger = logging.getLogger(__name__)


@router.post("/{document_id}/extract")
def process_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):

    document = db.query(LegalDocument).filter(
        LegalDocument.id == document_id,
        LegalDocument.owner_user_id == user.id,
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    if document.ingestion_status == IngestionStatus.PROCESSING:
        raise HTTPException(
            status_code=409,
            detail="Document is already being processed."
        )

    version = db.query(DocumentVersion).filter(
        DocumentVersion.document_id == document_id,
        DocumentVersion.is_current.is_(True)
    ).first()

    if not version:
        raise HTTPException(
            status_code=404,
            detail="Current document version not found."
        )

    # Ensure the stored path remains inside our upload directory.
    storage_root = settings.UPLOAD_DIR.resolve()
    file_path = Path(version.storage_path).resolve()

    if not file_path.is_relative_to(storage_root):
        raise HTTPException(
            status_code=400,
            detail="Invalid document storage path."
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original document file is missing."
        )

    document.ingestion_status = IngestionStatus.PROCESSING
    db.commit()

    try:
        result = extract_document(
            file_path=file_path,
            content_type=version.content_type
        )

        if not result.full_text.strip():
            raise ValueError(
                "This PDF has no extractable text. "
                "OCR is not supported by this ingestion pipeline."
            )

        save_extraction(
            version_id=str(version.id),
            result=result
        )

        parsed = parse_legal_document(
            result.model_dump(mode="json"),
            document_type=document.document_type.value,
        )
        provision_count = persist_legal_provisions(
            db=db,
            document_version_id=version.id,
            parsed=parsed,
        )
        chunk_count = rebuild_chunks_for_version(
            db=db,
            version_id=version.id,
        )

        document.ingestion_status = IngestionStatus.PROCESSED
        db.commit()
        invalidate_semantic_snapshot_cache()

        return {
            "document_id": str(document.id),
            "version_id": str(version.id),
            "status": document.ingestion_status.value,
            "source_format": result.source_format,
            "total_pages": result.total_pages,
            "total_blocks": result.total_blocks,
            "provision_count": provision_count,
            "schedule_count": len(parsed.schedules),
            "chunk_count": chunk_count,
            "warnings": result.warnings,
            "parser_warnings": parsed.warnings,
            "text_preview": result.full_text[:500]
        }

    except Exception:
        logger.exception(
            "Document extraction failed (document_id=%s, version_id=%s)",
            document_id,
            version.id,
        )
        db.rollback()

        document.ingestion_status = IngestionStatus.FAILED
        db.commit()

        raise HTTPException(
            status_code=422,
            detail=(
                "Document extraction failed. "
                "Check the backend logs."
            )
        )


@router.post("/{document_id}/embed")
def embed_document_chunks(
    document_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Generate local vectors for the current version's retrieval chunks."""
    document = db.query(LegalDocument).filter(
        LegalDocument.id == document_id,
        LegalDocument.owner_user_id == user.id,
    ).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found.")

    version = db.query(DocumentVersion).filter(
        DocumentVersion.document_id == document_id,
        DocumentVersion.is_current.is_(True),
    ).first()
    if not version:
        raise HTTPException(
            status_code=404,
            detail="Current document version not found.",
        )

    chunk_count = db.query(LegalChunk).filter(
        LegalChunk.document_version_id == version.id
    ).count()
    if chunk_count == 0:
        raise HTTPException(
            status_code=409,
            detail="Extract the document and build its chunks before embedding.",
        )

    try:
        result = generate_embeddings_for_version(db, version.id)
        db.commit()
        invalidate_semantic_snapshot_cache()
    except Exception as exc:
        logger.exception(
            "Local embedding generation failed (document_id=%s, version_id=%s)",
            document_id,
            version.id,
        )
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail=(
                "Could not generate local embeddings. Check the configured model, "
                "installation, and backend logs."
            ),
        ) from exc

    return {
        "document_id": str(document.id),
        "version_id": str(version.id),
        "status": "EMBEDDED",
        "chunk_count": chunk_count,
        **result,
    }
