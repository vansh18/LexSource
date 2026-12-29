"""Generate local embeddings for all pending or stale legal chunks."""
import argparse

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.legal_provision import LegalChunk
from app.services.retrieval import generate_embeddings_for_version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Regenerate embeddings even when the configured model is current.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        version_ids = [
            row[0]
            for row in db.query(LegalChunk.document_version_id).distinct().all()
        ]
        embedded_total = 0
        for version_id in version_ids:
            result = generate_embeddings_for_version(
                db,
                version_id,
                force=args.force,
            )
            db.commit()
            embedded_total += int(result["embedded_count"])
            print(
                f"{version_id}: {result['embedded_count']} chunks embedded "
                f"with {result['model']} ({result['dimensions']} dimensions)."
            )

        print(
            f"Done. Embedded {embedded_total} chunks across "
            f"{len(version_ids)} versions using {settings.EMBEDDING_MODEL}."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
