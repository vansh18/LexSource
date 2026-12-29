from pathlib import Path

from app.schemas.extraction import ExtractionResult

from app.services.ingestion.pdf_extractor import (
    extract_pdf
)

from app.services.ingestion.html_extractor import (
    extract_html
)


def extract_document(
    file_path: Path,
    content_type: str
) -> ExtractionResult:

    if not file_path.exists():
        raise FileNotFoundError(
            "Original document not found."
        )

    if content_type == "application/pdf":
        return extract_pdf(file_path)

    if content_type == "text/html":
        return extract_html(file_path)

    raise ValueError(
        f"Unsupported content type: {content_type}"
    )
