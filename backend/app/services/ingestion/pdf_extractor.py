import pymupdf

from pathlib import Path

from app.schemas.extraction import (
    ExtractedBlock,
    ExtractedPage,
    ExtractionResult
)


def extract_pdf(file_path: Path) -> ExtractionResult:

    pages = []
    warnings = []

    full_text_parts = []
    total_blocks = 0

    with pymupdf.open(file_path) as pdf:

        if pdf.is_encrypted:
            raise ValueError(
                "Encrypted PDFs are not supported."
            )

        if len(pdf) == 0:
            raise ValueError(
                "PDF contains no pages."
            )

        for page_index, page in enumerate(pdf):

            page_number = page_index + 1

            page_data = page.get_text("dict")

            blocks = []
            page_text_parts = []

            for block_index, block in enumerate(
                page_data["blocks"]
            ):

                # Ignore image blocks for text extraction.
                if block.get("type") != 0:
                    continue

                block_text_parts = []

                for line in block.get("lines", []):

                    for span in line.get("spans", []):

                        text = span.get("text", "")

                        if text:
                            block_text_parts.append(text)

                block_text = "\n".join(
                    block_text_parts
                ).strip()

                if not block_text:
                    continue

                extracted_block = ExtractedBlock(
                    text=block_text,
                    block_type="text",
                    bbox=list(block["bbox"]),
                    order=block_index
                )

                blocks.append(extracted_block)
                page_text_parts.append(block_text)

            page_text = "\n\n".join(page_text_parts)

            # Basic OCR detection heuristic.
            needs_ocr = len(page_text.strip()) < 30

            if needs_ocr:
                warnings.append(
                    f"Page {page_number} contains "
                    "little or no extractable text. "
                    "OCR may be required."
                )

            pages.append(
                ExtractedPage(
                    page_number=page_number,
                    text=page_text,
                    blocks=blocks,
                    needs_ocr=needs_ocr
                )
            )

            if page_text:
                full_text_parts.append(page_text)

            total_blocks += len(blocks)

        metadata = pdf.metadata or {}

    return ExtractionResult(
        document_title=metadata.get("title"),
        source_format="PDF",
        total_pages=len(pages),
        total_blocks=total_blocks,
        full_text="\n\n".join(full_text_parts),
        pages=pages,
        warnings=warnings
    )
