from pathlib import Path

from bs4 import BeautifulSoup

from app.schemas.extraction import (
    ExtractedBlock,
    ExtractedPage,
    ExtractionResult
)


def extract_html(file_path: Path) -> ExtractionResult:

    html_content = file_path.read_text(
        encoding="utf-8-sig"
    )

    soup = BeautifulSoup(
        html_content,
        "lxml"
    )

    # Extract document title.
    document_title = None

    if soup.title:
        document_title = soup.title.get_text(
            strip=True
        )

    # Remove non-document elements.
    for element in soup.select(
        "script, style, noscript, nav, footer, header"
    ):
        element.decompose()

    # Prefer the main document content.
    main_content = (
        soup.find("main")
        or soup.find("article")
        or soup.body
        or soup
    )

    blocks = []
    text_parts = []

    supported_tags = {
        "h1", "h2", "h3", "h4", "h5", "h6",
        "p", "li", "td", "th", "blockquote"
    }

    elements = main_content.find_all(
        supported_tags
    )

    for index, element in enumerate(elements):

        text = element.get_text(
            separator=" ",
            strip=True
        )

        if not text:
            continue

        blocks.append(
            ExtractedBlock(
                text=text,
                block_type=element.name,
                tag=element.name,
                element_id=element.get("id"),
                order=index
            )
        )

        text_parts.append(text)

    full_text = "\n\n".join(text_parts)

    page = ExtractedPage(
        page_number=1,
        text=full_text,
        blocks=blocks
    )

    return ExtractionResult(
        document_title=document_title,
        source_format="HTML",
        total_pages=1,
        total_blocks=len(blocks),
        full_text=full_text,
        pages=[page],
        warnings=[]
    )
