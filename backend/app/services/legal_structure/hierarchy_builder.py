import re
from typing import Any

from pydantic import BaseModel, Field

from app.services.legal_structure.section_detector import SectionHeading


CHAPTER_HEADING_PATTERN = re.compile(
    r"^[ \t]*(?P<heading>(?:\d+\s*\[\s*)?CHAPTER\s*"
    r"(?P<number>[IVXLCDM]+A?|\d+)\b[^\r\n]*)",
    re.IGNORECASE | re.MULTILINE,
)


class ChapterNode(BaseModel):
    chapter_number: str
    heading_text: str
    page_number: int
    block_order: int
    sections: list[SectionHeading] = Field(default_factory=list)


class LegalHierarchy(BaseModel):
    chapters: list[ChapterNode] = Field(default_factory=list)
    ungrouped_sections: list[SectionHeading] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def build_chapter_hierarchy(
    classified_document: dict[str, Any],
    sections: list[SectionHeading],
) -> LegalHierarchy:
    """Group detected sections under preceding chapter headings.

    Only chapter headings in main-body blocks are considered, so contents,
    preamble, footnotes and schedule labels cannot define Act chapters.
    Source page and block references are retained at both levels.
    """
    chapter_locations: list[tuple[int, int, str, str]] = []

    for page in sorted(
        classified_document.get("pages", []),
        key=lambda item: item.get("page_number", 0),
    ):
        page_number = page.get("page_number", 0)
        for block in sorted(
            page.get("blocks", []),
            key=lambda item: item.get("order", 0),
        ):
            if block.get("region") != "main_body":
                continue

            text = block.get("normalized_text") or block.get("original_text", "")
            match = CHAPTER_HEADING_PATTERN.search(text)
            if match:
                chapter_locations.append((
                    page_number,
                    block.get("order", 0),
                    match.group("number").upper(),
                    match.group("heading").strip(),
                ))

    chapters = [
        ChapterNode(
            chapter_number=number,
            heading_text=heading,
            page_number=page_number,
            block_order=block_order,
        )
        for page_number, block_order, number, heading in chapter_locations
    ]
    numbering_styles = {
        "arabic" if chapter.chapter_number.isdigit() else "roman"
        for chapter in chapters
    }
    warnings = []
    if len(numbering_styles) > 1:
        warnings.append(
            "Chapter headings mix Arabic numerals and Roman numerals; "
            "verify the extracted chapter labels against the source."
        )

    ungrouped_sections: list[SectionHeading] = []

    for section in sorted(
        sections,
        key=lambda item: (item.page_number, item.block_order),
    ):
        section_location = (section.page_number, section.block_order)
        parent = next(
            (
                chapter
                for chapter in reversed(chapters)
                if (chapter.page_number, chapter.block_order) <= section_location
            ),
            None,
        )
        if parent is None:
            ungrouped_sections.append(section)
        else:
            parent.sections.append(section)

    return LegalHierarchy(
        chapters=chapters,
        ungrouped_sections=ungrouped_sections,
        warnings=warnings,
    )
