
from pathlib import Path
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    UploadFile,
    HTTPException,
    status
)
from sqlalchemy import or_

from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.document import (
    LegalDocument,
    DocumentType,
    CollectionType,
    IngestionStatus,
    VerificationStatus,
    LegalStatus
)
from app.models.document_version import DocumentVersion
from app.models.user import User
from app.schemas.document import DocumentUploadResponse
from app.services.ingestion.upload import (
    save_uploaded_file
)
from app.services.auth import get_current_user


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Documents"]
)


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_document(
    title: str = Form(...),
    document_type: DocumentType = Form(...),
    file: UploadFile = File(...),
    source_url: str | None = Form(None),
    issuing_authority: str | None = Form(None),
    act_number: str | None = Form(None),
    version_label: str | None = Form(None),
    publication_date: date | None = Form(None),
    effective_from: date | None = Form(None),
    effective_to: date | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):

    title = title.strip()

    if not title or len(title) > 500:
        raise HTTPException(
            status_code=400,
            detail="Title must contain 1 to 500 characters."
        )

    issuing_authority = (issuing_authority or "").strip() or None
    act_number = (act_number or "").strip() or None
    version_label = (version_label or "").strip() or "Initial upload"

    if issuing_authority and len(issuing_authority) > 255:
        raise HTTPException(
            status_code=400,
            detail="Issuing authority must be 255 characters or fewer."
        )

    if act_number and len(act_number) > 100:
        raise HTTPException(
            status_code=400,
            detail="Act number must be 100 characters or fewer."
        )

    if len(version_label) > 255:
        raise HTTPException(
            status_code=400,
            detail="Version label must be 255 characters or fewer."
        )

    if effective_from and effective_to and effective_to < effective_from:
        raise HTTPException(
            status_code=400,
            detail="Effective-to date cannot precede effective-from date."
        )

    # Save and validate the original file.
    storage_path, sha256_hash, content_type, file_size = (
        await save_uploaded_file(file)
    )

    # Reject duplicates only when they are shared official sources or belong
    # to this uploader. Other users may keep a private copy of the same PDF.
    duplicate = (
        db.query(DocumentVersion)
        .join(LegalDocument, LegalDocument.id == DocumentVersion.document_id)
        .filter(
            DocumentVersion.sha256_hash == sha256_hash,
            or_(
                LegalDocument.collection_type == CollectionType.OFFICIAL,
                LegalDocument.owner_user_id == user.id,
            ),
        )
        .first()
    )

    if duplicate:
        storage_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded."
        )

    safe_filename = Path(
        (file.filename or "").replace("\\", "/")
    ).name


    document = LegalDocument(
        title=title,
        document_type=document_type,
        collection_type=CollectionType.FIRM,
        owner_user_id=user.id,
        issuing_authority=issuing_authority,
        act_number=act_number,
        source_url=source_url,
        ingestion_status=IngestionStatus.UPLOADED,
        verification_status=VerificationStatus.PENDING,
        legal_status=LegalStatus.UNKNOWN
    )

    try:
        db.add(document)

        # Obtain the generated document UUID.
        db.flush()

        version = DocumentVersion(
            document_id=document.id,
            version_label=version_label,
            publication_date=publication_date,
            effective_from=effective_from,
            effective_to=effective_to,
            storage_path=str(storage_path),
            source_url=source_url,
            sha256_hash=sha256_hash,
            original_filename=safe_filename,
            content_type=content_type,
            file_size_bytes=file_size,
            is_current=True
        )

        db.add(version)
        db.commit()
        db.refresh(document)

    except Exception:
        db.rollback()
        storage_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to register the uploaded document."
        )

    return {
        "id": document.id,
        "version_id": version.id,
        "title": document.title,
        "document_type": document.document_type,
        "collection_type": document.collection_type,
        "ingestion_status": document.ingestion_status,
        "verification_status": document.verification_status,
        "legal_status": document.legal_status,
        "issuing_authority": document.issuing_authority,
        "act_number": document.act_number,
        "source_url": document.source_url,
        "version_label": version.version_label,
        "publication_date": version.publication_date,
        "effective_from": version.effective_from,
        "effective_to": version.effective_to,
        "created_at": document.created_at,
    }

