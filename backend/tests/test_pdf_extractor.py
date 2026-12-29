import pymupdf

from app.services.ingestion.pdf_extractor import (
    extract_pdf
)


def test_pdf_text_extraction(tmp_path):

    pdf_path = tmp_path / "sample.pdf"

    # Create a temporary PDF containing legal text.
    doc = pymupdf.open()

    page = doc.new_page()

    page.insert_text(
        (72, 72),
        "Section 43. Penalty and compensation."
    )

    doc.save(pdf_path)
    doc.close()

    result = extract_pdf(pdf_path)

    assert result.source_format == "PDF"
    assert result.total_pages == 1

    assert "Section 43" in result.full_text

    assert result.total_blocks >= 1


def test_empty_pdf_page_detected(tmp_path):

    pdf_path = tmp_path / "empty.pdf"

    doc = pymupdf.open()
    doc.new_page()
    doc.save(pdf_path)
    doc.close()

    result = extract_pdf(pdf_path)

    assert result.pages[0].needs_ocr is True
