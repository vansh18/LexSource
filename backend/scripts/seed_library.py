"""Import and fully index the bundled baseline legislation into PostgreSQL.

Run from ``backend`` after ``alembic upgrade head``:
    python scripts/seed_library.py

The script is repeat-safe: existing source files are identified by SHA-256.
"""

from __future__ import annotations

import hashlib
import argparse
import shutil
import sys
from pathlib import Path
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.document import (  # noqa: E402
    CollectionType,
    DocumentType,
    IngestionStatus,
    LegalDocument,
    LegalStatus,
    VerificationStatus,
)
from app.models.document_version import DocumentVersion  # noqa: E402
from app.models.legal_provision import DocumentProvision, LegalChunk  # noqa: E402
from app.services.ingestion.extraction_service import extract_document  # noqa: E402
from app.services.ingestion.extraction_storage import save_extraction  # noqa: E402
from app.services.legal_structure import (  # noqa: E402
    parse_legal_document,
    persist_legal_provisions,
)
from app.services.retrieval import (  # noqa: E402
    generate_embeddings_for_version,
    rebuild_chunks_for_version,
)


SOURCES = {
    "DPDP_Rules_2025_English_only.pdf": (
        "Digital Personal Data Protection Rules, 2025",
        DocumentType.RULE,
    ),
    "it_act_2000_updated.pdf": (
        "Information Technology Act, 2000",
        DocumentType.ACT,
    ),
    "The Digital Personal Data Protection Act, 2023.pdf": (
        "Digital Personal Data Protection Act, 2023",
        DocumentType.ACT,
    ),
}
OUT_OF_SCOPE_SOURCE_FILENAMES = {
    "CCS_CONDUCT_RULES.pdf",
    "Notification Notification No. 092025-Central Tax (Rate).pdf",
    "SECURITIES AND EXCHANGE BOARD OF INDIA REGULATION.pdf",
}
SOURCE_DIR = PROJECT_DIR / "data" / "library_sources"


def _copy_to_upload_storage(source: Path) -> Path:
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = settings.UPLOAD_DIR / f"{uuid4().hex}.pdf"
    shutil.copyfile(source, stored)
    return stored


def _register_source(db, source: Path, title: str, document_type: DocumentType):
    content = source.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    version = db.query(DocumentVersion).filter(
        DocumentVersion.sha256_hash == digest
    ).first()
    if version:
        document = db.query(LegalDocument).filter(
            LegalDocument.id == version.document_id
        ).one()
        # A user may already have uploaded the exact bundled PDF. Promote that
        # same content to the shared baseline rather than creating a duplicate.
        document.title = title
        document.document_type = document_type
        document.collection_type = CollectionType.OFFICIAL
        version.version_label = "Bundled baseline source"
        storage_path = Path(version.storage_path)
        if not storage_path.is_file():
            storage_path = _copy_to_upload_storage(source)
            version.storage_path = str(storage_path)
        db.commit()
        return document, version, storage_path, False

    storage_path = _copy_to_upload_storage(source)
    document = LegalDocument(
        title=title,
        document_type=document_type,
        collection_type=CollectionType.OFFICIAL,
        verification_status=VerificationStatus.PENDING,
        legal_status=LegalStatus.UNKNOWN,
        ingestion_status=IngestionStatus.UPLOADED,
    )
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        version_label="Bundled baseline source",
        storage_path=str(storage_path),
        source_url=None,
        sha256_hash=digest,
        original_filename=source.name,
        content_type="application/pdf",
        file_size_bytes=len(content),
        is_current=True,
    )
    db.add(version)
    db.commit()
    db.refresh(document)
    db.refresh(version)
    return document, version, storage_path, True


def _index_document(db, document, version, storage_path: Path, *, rebuild: bool = False) -> tuple[int, int]:
    provision_count = db.query(DocumentProvision).filter(
        DocumentProvision.document_version_id == version.id
    ).count()
    chunk_count = db.query(LegalChunk).filter(
        LegalChunk.document_version_id == version.id
    ).count()

    if rebuild or provision_count == 0 or chunk_count == 0:
        document.ingestion_status = IngestionStatus.PROCESSING
        db.commit()
        try:
            result = extract_document(storage_path, version.content_type)
            if not result.full_text.strip():
                raise ValueError("PDF contains no extractable text; OCR is not supported.")
            save_extraction(str(version.id), result)
            parsed = parse_legal_document(
                result.model_dump(mode="json"), document_type=document.document_type.value,
            )
            provision_count = persist_legal_provisions(db, version.id, parsed)
            chunk_count = rebuild_chunks_for_version(db, version.id)
            document.ingestion_status = IngestionStatus.PROCESSED
            db.commit()
        except Exception:
            db.rollback()
            failed_document = db.get(LegalDocument, document.id)
            if failed_document is not None:
                failed_document.ingestion_status = IngestionStatus.FAILED
                db.commit()
            raise

    embedding = generate_embeddings_for_version(db, version.id)
    db.commit()
    return provision_count, int(embedding["embedded_count"])


def _deactivate_out_of_scope_baselines(db) -> int:
    """Hide older, unowned baseline documents outside the product scope.

    Keep their rows and files intact. User-owned documents are never changed.
    """
    rows = (
        db.query(LegalDocument, DocumentVersion)
        .join(DocumentVersion, DocumentVersion.document_id == LegalDocument.id)
        .filter(
            LegalDocument.collection_type == CollectionType.OFFICIAL,
            LegalDocument.owner_user_id.is_(None),
            DocumentVersion.is_current.is_(True),
            DocumentVersion.original_filename.in_(OUT_OF_SCOPE_SOURCE_FILENAMES),
        )
        .all()
    )
    for _document, version in rows:
        version.is_current = False
    if rows:
        db.commit()
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild", action="store_true",
        help="Re-extract, parse, rechunk, and re-embed selected bundled source(s).",
    )
    parser.add_argument(
        "--only", choices=sorted(SOURCES),
        help="Limit --rebuild (or the seed run) to one bundled PDF filename.",
    )
    args = parser.parse_args()
    sources = {name: value for name, value in SOURCES.items() if not args.only or name == args.only}
    missing = [name for name in sources if not (SOURCE_DIR / name).is_file()]
    if missing:
        print(f"Baseline PDF(s) missing in {SOURCE_DIR}: {', '.join(missing)}", file=sys.stderr)
        return 2

    failed = 0
    with SessionLocal() as db:
        hidden_count = _deactivate_out_of_scope_baselines(db)
        if hidden_count:
            print(f"removed {hidden_count} out-of-scope bundled source(s) from the current library")
        for filename, (title, document_type) in sources.items():
            source = SOURCE_DIR / filename
            try:
                print(f"indexing: {title}", flush=True)
                document, version, stored_path, created = _register_source(
                    db, source, title, document_type,
                )
                provisions, embedded = _index_document(
                    db, document, version, stored_path, rebuild=args.rebuild,
                )
                action = "added" if created else "checked"
                print(f"{action}: {title} ({provisions} provisions; {embedded} new embeddings)")
            except Exception as exc:
                db.rollback()
                failed += 1
                print(f"failed: {filename}: {exc}", file=sys.stderr)

    print(f"\nBaseline import complete: {len(sources) - failed}/{len(sources)} documents ready.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
