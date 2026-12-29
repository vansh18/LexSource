from collections import OrderedDict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, exists, func, or_
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.document import CollectionType, LegalDocument, DocumentType
from app.models.document_version import DocumentVersion
from app.models.legal_provision import DocumentProvision
from app.models.user import User
from app.services.auth import get_current_user
from app.schemas.library import (
    LibraryDocumentItem,
    LibraryProvisionGroup,
    LibraryProvisionItem,
    LibrarySearchItem,
    LibraryTreeResponse,
)


router = APIRouter(prefix="/api/v1/library", tags=["Library"])


def _like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _document_item(document: LegalDocument, version: DocumentVersion, count: int) -> LibraryDocumentItem:
    return LibraryDocumentItem(
        document_id=document.id,
        version_id=version.id,
        title=document.title,
        document_type=document.document_type,
        collection_type=document.collection_type,
        version_label=version.version_label,
        ingestion_status=document.ingestion_status,
        verification_status=document.verification_status,
        source_url=version.source_url or document.source_url,
        provision_count=count,
        updated_at=document.updated_at,
    )


def _document_rows(
    db: Session,
    *,
    query: str | None,
    document_type: DocumentType | None,
    limit: int,
    user_id: UUID,
):
    provision_count = (
        db.query(func.count(DocumentProvision.id))
        .filter(DocumentProvision.document_version_id == DocumentVersion.id)
        .correlate(DocumentVersion)
        .scalar_subquery()
    )
    rows_query = (
        db.query(LegalDocument, DocumentVersion, provision_count.label("provision_count"))
        .join(DocumentVersion, DocumentVersion.document_id == LegalDocument.id)
        .filter(
            DocumentVersion.is_current.is_(True),
            or_(
                LegalDocument.collection_type == CollectionType.OFFICIAL,
                LegalDocument.owner_user_id == user_id,
            ),
        )
    )
    if document_type is not None:
        rows_query = rows_query.filter(LegalDocument.document_type == document_type)
    if query:
        pattern = _like_pattern(query)
        matching_provision = exists().where(and_(
            DocumentProvision.document_version_id == DocumentVersion.id,
            or_(
                DocumentProvision.title.ilike(pattern, escape="\\"),
                DocumentProvision.original_text.ilike(pattern, escape="\\"),
            ),
        ))
        rows_query = rows_query.filter(
            or_(LegalDocument.title.ilike(pattern, escape="\\"), matching_provision)
        )
    return (
        rows_query
        .order_by(LegalDocument.title.asc())
        .limit(limit)
        .all()
    )


@router.get("/documents", response_model=list[LibraryDocumentItem])
def list_library_documents(
    query: str | None = Query(default=None, max_length=200),
    document_type: DocumentType | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LibraryDocumentItem]:
    rows = _document_rows(
        db, query=query.strip() if query else None,
        document_type=document_type, limit=limit, user_id=user.id,
    )
    return [_document_item(document, version, count) for document, version, count in rows]


@router.get("/documents/{document_id}/tree", response_model=LibraryTreeResponse)
def get_document_tree(
    document_id: UUID,
    query: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LibraryTreeResponse:
    row = (
        db.query(LegalDocument, DocumentVersion)
        .join(DocumentVersion, DocumentVersion.document_id == LegalDocument.id)
        .filter(
            LegalDocument.id == document_id,
            DocumentVersion.is_current.is_(True),
            or_(
                LegalDocument.collection_type == CollectionType.OFFICIAL,
                LegalDocument.owner_user_id == user.id,
            ),
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Current document version was not found.")
    document, version = row

    provisions_query = db.query(DocumentProvision).filter(
        DocumentProvision.document_version_id == version.id
    )
    if query and query.strip():
        pattern = _like_pattern(query.strip())
        provisions_query = provisions_query.filter(or_(
            DocumentProvision.title.ilike(pattern, escape="\\"),
            DocumentProvision.original_text.ilike(pattern, escape="\\"),
            DocumentProvision.provision_number.ilike(pattern, escape="\\"),
        ))
    provisions = provisions_query.order_by(DocumentProvision.sort_order).all()

    groups: OrderedDict[str, list[LibraryProvisionItem]] = OrderedDict()
    for provision in provisions:
        if provision.provision_type == "SCHEDULE":
            group_label = "Schedules"
        elif provision.chapter_number:
            group_label = f"Chapter {provision.chapter_number}"
        else:
            group_label = "Provisions"
        groups.setdefault(group_label, []).append(LibraryProvisionItem(
            provision_id=provision.id,
            provision_type=provision.provision_type,
            provision_number=provision.provision_number,
            citation_label=f"{provision.provision_type.title()} {provision.provision_number}",
            title=provision.title,
            text=provision.original_text,
            page_number=provision.page_number,
            is_omitted=provision.is_omitted,
            structure=provision.structure or [],
        ))

    count = db.query(func.count(DocumentProvision.id)).filter(
        DocumentProvision.document_version_id == version.id
    ).scalar() or 0
    return LibraryTreeResponse(
        document=_document_item(document, version, count),
        groups=[
            LibraryProvisionGroup(label=label, provisions=items)
            for label, items in groups.items()
        ],
    )


@router.get("/search", response_model=list[LibrarySearchItem])
def search_library_provisions(
    query: str = Query(min_length=2, max_length=200),
    document_id: UUID | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[LibrarySearchItem]:
    pattern = _like_pattern(query.strip())
    rows_query = (
        db.query(DocumentProvision, LegalDocument)
        .join(DocumentVersion, DocumentVersion.id == DocumentProvision.document_version_id)
        .join(LegalDocument, LegalDocument.id == DocumentVersion.document_id)
        .filter(
            DocumentVersion.is_current.is_(True),
            or_(
                LegalDocument.collection_type == CollectionType.OFFICIAL,
                LegalDocument.owner_user_id == user.id,
            ),
            or_(
                DocumentProvision.title.ilike(pattern, escape="\\"),
                DocumentProvision.original_text.ilike(pattern, escape="\\"),
                DocumentProvision.provision_number.ilike(pattern, escape="\\"),
            ),
        )
    )
    if document_id is not None:
        rows_query = rows_query.filter(LegalDocument.id == document_id)
    rows = (
        rows_query.order_by(LegalDocument.title.asc(), DocumentProvision.sort_order.asc())
        .limit(limit)
        .all()
    )

    items = []
    lower_query = query.lower()
    for provision, document in rows:
        text = provision.original_text or provision.title
        position = text.lower().find(lower_query)
        start = max(0, position - 140) if position >= 0 else 0
        excerpt = text[start:start + 360].strip()
        if start > 0:
            excerpt = f"…{excerpt}"
        if start + 360 < len(text):
            excerpt = f"{excerpt}…"
        items.append(LibrarySearchItem(
            provision_id=provision.id,
            document_id=document.id,
            document_title=document.title,
            document_type=document.document_type,
            provision_type=provision.provision_type,
            provision_number=provision.provision_number,
            citation_label=f"{provision.provision_type.title()} {provision.provision_number}",
            title=provision.title,
            excerpt=excerpt,
            page_number=provision.page_number,
        ))
    return items
