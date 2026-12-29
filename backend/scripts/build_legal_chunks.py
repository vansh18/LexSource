"""Backfill retrieval chunks for provisions already in the database."""
from app.database.session import SessionLocal
from app.models.legal_provision import DocumentProvision
from app.services.retrieval import rebuild_chunks_for_version


def main() -> None:
    db = SessionLocal()
    try:
        version_ids = [
            row[0]
            for row in db.query(DocumentProvision.document_version_id)
            .distinct()
            .all()
        ]
        total_chunks = 0
        for version_id in version_ids:
            total_chunks += rebuild_chunks_for_version(db, version_id)
            db.commit()
        print(
            f"Built retrieval chunks for {len(version_ids)} document versions "
            f"({total_chunks} chunks)."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
