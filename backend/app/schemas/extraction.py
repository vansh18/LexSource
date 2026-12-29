
from pydantic import BaseModel, Field


class ExtractedBlock(BaseModel):
    text: str
    block_type: str = "text"

    # Coordinates are available for PDF blocks.
    bbox: list[float] | None = None

    # HTML-specific information.
    tag: str | None = None
    element_id: str | None = None
    order: int


class ExtractedPage(BaseModel):
    page_number: int
    text: str
    blocks: list[ExtractedBlock] = Field(
        default_factory=list
    )

    needs_ocr: bool = False


class ExtractionResult(BaseModel):
    document_title: str | None = None
    source_format: str

    total_pages: int = 0
    total_blocks: int = 0

    full_text: str

    pages: list[ExtractedPage]

    warnings: list[str] = Field(
        default_factory=list
    )
