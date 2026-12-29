import re
from typing import Any

from app.services.legal_structure.normalizer import (
    normalize_for_matching,
)


TOC_MARKERS = (
    "ARRANGEMENT OF SECTIONS",
    "TABLE OF CONTENTS",
)

ENACTMENT_PATTERN = re.compile(
    r"\bBE\s+IT\s+ENACTED\s+BY\s+PARLIAMENT\b",
    re.IGNORECASE,
)

CHAPTER_PATTERN = re.compile(
    r"^\s*CHAPTER\s+[IVXLCDM0-9]+\b",
    re.IGNORECASE,
)

SECTION_PATTERN = re.compile(
    r"^\s*\[?\s*\d+[A-Z]?\s*\.\s+\S",
    re.IGNORECASE,
)

SCHEDULE_PATTERN = re.compile(
    r"^\s*(?:\d+\s*)?\[?\s*(?:THE\s+)?"
    r"(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|\w+)\s+SCHEDULE|"
    r"SCHEDULE\s+(?:[IVXLCDM]+|\d+)|(?:THE\s+)?SCHEDULE\s*\.?$)",
    re.IGNORECASE,
)

FOOTNOTE_PATTERN = re.compile(
    r"^\s*\d+\.\s*(?:"
    r"Subs\.|Ins\.|Omitted|The\s+word|The\s+words|"
    r"Section\s+\d+|"
    r"\d{1,2}(?:st|nd|rd|th)\s+"
    r"(?:January|February|March|April|May|June|"
    r"July|August|September|October|November|December)"
    r")",
    re.IGNORECASE,
)

LONG_TITLE_PATTERN = re.compile(
    r"^\s*An\s+Act\s+to\b",
    re.IGNORECASE,
)

def get_block_text(block: dict[str, Any]) -> str:
    return str(block.get("text") or "").strip()


def is_toc_page(page_text: str) -> bool:
    normalized = normalize_for_matching(page_text).upper()

    return any(marker in normalized for marker in TOC_MARKERS)


def is_schedule_heading(text: str) -> bool:
    normalized = normalize_for_matching(text)
    return bool(SCHEDULE_PATTERN.search(normalized))


def is_chapter_heading(text: str) -> bool:
    normalized = normalize_for_matching(text)
    return bool(CHAPTER_PATTERN.search(normalized))


def is_section_heading(text: str) -> bool:
    normalized = normalize_for_matching(text)
    return bool(SECTION_PATTERN.search(normalized))


def is_footnote_block(text: str) -> bool:
    normalized = normalize_for_matching(text)

    if not normalized:
        return False

    first_line = normalized.splitlines()[0].strip()

    return bool(FOOTNOTE_PATTERN.match(first_line))


def detect_document_regions(
    extraction: dict[str, Any],
) -> dict[str, Any]:

    pages = extraction.get("pages", [])

    results = []
    warnings = []

    body_started = False
    schedule_started = False
    toc_active = False
    preamble_active = False

    for page in pages:
        page_number = page.get("page_number")
        page_text = str(page.get("text") or "")
        blocks = page.get("blocks", [])

        normalized_page_text = normalize_for_matching(page_text)

        # Start tracking the table of contents when its heading appears.
        if is_toc_page(page_text):
            toc_active = True

        # For this first Act-parser milestone, the enactment
        # statement marks the end of the contents/front matter.
        has_enactment = bool(
            ENACTMENT_PATTERN.search(normalized_page_text)
        )

        if has_enactment:
            toc_active = False

        page_is_toc = toc_active and not has_enactment

        classified_blocks = []

        for block in blocks:
            original_text = get_block_text(block)
            normalized_text = normalize_for_matching(original_text)

            if not normalized_text:
                region = "unknown"

            elif page_is_toc:
                region = "table_of_contents"

            elif is_schedule_heading(normalized_text):
                schedule_started = True
                body_started = True
                region = "schedule"

            elif schedule_started:
                if is_footnote_block(normalized_text):
                    region = "footnotes"
                else:
                    region = "schedule"

            elif is_footnote_block(normalized_text):
                region = "footnotes"

            elif LONG_TITLE_PATTERN.search(normalized_text):
                preamble_active = True
                region = "preamble"

            elif preamble_active:
                region = "preamble"

            elif ENACTMENT_PATTERN.search(normalized_text):
                region = "preamble"

            elif not body_started and (
                is_chapter_heading(normalized_text)
                or is_section_heading(normalized_text)
            ):
                body_started = True
                region = "main_body"

            elif body_started:
                region = "main_body"

            else:
                region = "front_matter"

            # The enactment statement is the final part of the preamble.
            if ENACTMENT_PATTERN.search(normalized_text):
                preamble_active = False

            classified_blocks.append({
                "order": block.get("order"),
                "original_text": original_text,
                "normalized_text": normalized_text,
                "region": region,
                "bbox": block.get("bbox"),
            })

        block_regions = {
            block["region"]
            for block in classified_blocks
            if block["region"] != "unknown"
        }

        if page_is_toc:
            page_region = "table_of_contents"
        elif len(block_regions) == 1:
            page_region = next(iter(block_regions))
        elif len(block_regions) > 1:
            page_region = "mixed"
        else:
            page_region = "unknown"

        results.append({
            "page_number": page_number,
            "region": page_region,
            "blocks": classified_blocks,
        })

    if not results:
        warnings.append("No extracted pages were available.")

    return {
        "document_title": extraction.get("document_title"),
        "source_format": extraction.get("source_format"),
        "total_pages": len(results),
        "pages": results,
        "warnings": warnings,
    }
