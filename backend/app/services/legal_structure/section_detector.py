import re
from typing import Any

from pydantic import BaseModel


class SectionHeading(BaseModel):
    provision_type: str = "SECTION"
    section_number: str
    title: str
    heading_text: str
    page_number: int
    block_order: int
    source_start_offset: int = 0
    is_omitted: bool = False


# Matches headings such as:
# 1. Short title...
# 66A. Punishment for...
# 1 / [66A. Punishment for...]
SECTION_HEADING_PATTERN = re.compile(
    r"""
    ^[ \t]*
    (?:\d+\s*\[\s*)?     # Optional amendment footnote marker
    (?P<number>\d+(?:-[A-Z]|[A-Z])?)  # Section number, e.g. 1, 66A, 3-A
    \s*\.\s*
    (?P<title>[^\r\n]*)
    """,
    re.IGNORECASE | re.MULTILINE | re.VERBOSE,
)

# A section number may appear alone in one block, with its title
# appearing in the following block.
STANDALONE_SECTION_PATTERN = re.compile(
    r"^\s*(?:\d+\s*/\s*\[\s*)?(?P<number>\d+(?:-[A-Z]|[A-Z])?)\s*\.?\s*$",
    re.IGNORECASE,
)


def _clean_for_matching(text: str) -> str:
    """
    Clean layout artefacts for matching only.

    The original extracted text is never modified.
    """
    text = text.replace("\u00a0", " ")
    text = text.replace("\u2013", "-").replace("\u2014", "-")

    # The PDF extractor can place slashes between words/spans.
    text = re.sub(r"\s*/\s*", " ", text)

    # Collapse repeated whitespace and line breaks.
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def _get_heading_candidates(
    text: str,
) -> list[tuple[str, str, int]]:
    """Find section headings with offsets into the original block text."""
    lines = text.splitlines(keepends=True)
    candidates: list[tuple[str, str, int]] = []
    offset = 0
    line_index = 0

    while line_index < len(lines):
        raw_line = lines[line_index]
        line = raw_line.rstrip("\r\n")
        cleaned = _clean_for_matching(line)
        match = SECTION_HEADING_PATTERN.match(cleaned)
        start_offset = offset
        consumed_lines = 1

        # PDF extraction may split an amendment marker or heading title
        # across lines, e.g. "1\\n[66A. ..." or "43.\\n6 [Penalty ...".
        needs_next_line = (
            match is None and bool(re.fullmatch(r"\d+", cleaned))
        ) or (
            match is not None and not match.group("title").strip()
        )
        if needs_next_line and line_index + 1 < len(lines):
            next_line = _clean_for_matching(
                lines[line_index + 1].rstrip("\r\n")
            )
            is_next_section = bool(
                re.match(r"^(?:\d+\s*\[\s*)?\d+(?:-[A-Z]|[A-Z])?\s*\.", next_line)
            )
            is_subsection = bool(re.match(r"^\(\s*\d+", next_line))
            if next_line and not is_next_section and not is_subsection:
                combined = _clean_for_matching(f"{cleaned} {next_line}")
                combined_match = SECTION_HEADING_PATTERN.match(combined)
                if combined_match:
                    match = combined_match
                    consumed_lines = 2

        if match:
            title = match.group("title").strip()
            prefix = "".join(lines[:line_index])
            is_act_year_reference = bool(
                re.fullmatch(r"\d{4}", match.group("number"))
                and title.startswith("]")
                and re.search(r"\bAct\s+\d+\s+of\s*$", prefix, re.IGNORECASE)
            )
            if title and not is_act_year_reference:
                candidates.append((
                    match.group("number").upper(),
                    title,
                    start_offset,
                ))

        for consumed_line in lines[line_index:line_index + consumed_lines]:
            offset += len(consumed_line)
        line_index += consumed_lines

    return candidates


def _is_standalone_section_number(text: str) -> str | None:
    cleaned = _clean_for_matching(text)
    match = STANDALONE_SECTION_PATTERN.match(cleaned)

    if not match:
        return None

    return match.group("number").upper()


def _is_omitted(text: str) -> bool:
    return bool(
        re.search(
            r"\bomitted\b",
            text,
            re.IGNORECASE,
        )
    )


def _is_amendment_note(title: str) -> bool:
    """
    Identify amendment-history notes that resemble numbered headings.
    """
    return bool(
        re.match(
            r"^\s*(?:subs(?:tituted)?|ins(?:erted)?|omitted|"
            r"the\s+words|for\s+the\s+words|after\s+the\s+words|"
            r"\d{1,2}(?:st|nd|rd|th)\s+"
            r"(?:January|February|March|April|May|June|July|August|"
            r"September|October|November|December)\b)",
            title,
            re.IGNORECASE,
        )
    )


def detect_section_headings(
    classified_document: dict[str, Any],
    provision_type: str = "SECTION",
) -> list[SectionHeading]:
    """
    Detect section headings from the region-detection output.

    Only blocks classified as main_body are considered.
    Table of contents, front matter, preamble, footnotes and
    schedules are excluded.

    The function preserves page and block references so that
    later stages can reconstruct each section's exact text.
    """
    detected: list[SectionHeading] = []

    pages = sorted(
        classified_document.get("pages", []),
        key=lambda page: page.get("page_number", 0),
    )

    pending_number: tuple[str, int, int] | None = None

    for page in pages:
        page_number = page.get("page_number", 0)
        blocks = sorted(
            page.get("blocks", []),
            key=lambda block: block.get("order", 0),
        )

        for block in blocks:
            if block.get("region") != "main_body":
                continue

            original_text = block.get("original_text", "")
            normalized_text = block.get("normalized_text", original_text)

            if not normalized_text.strip():
                continue

            # Handle a section number that appeared alone in
            # the previous block. Use this block as its title.
            if pending_number is not None:
                number, heading_page, heading_order = pending_number
                title_text = _clean_for_matching(normalized_text)

                # Do not mistake a subsection or another section
                # heading for the title of the pending section.
                looks_like_numbered_content = re.match(
                    r"^(?:\(\s*\d+|(?:\d+(?:-[A-Z]|[A-Z])?)\s*\.)",
                    title_text,
                )

                if (
                    title_text
                    and not looks_like_numbered_content
                    and title_text.startswith("[")
                ):
                    detected.append(
                        SectionHeading(
                            provision_type=provision_type,
                            section_number=number,
                            title=title_text.strip(" []"),
                            heading_text=f"{number}. {title_text}",
                            page_number=heading_page,
                            block_order=heading_order,
                            is_omitted=_is_omitted(original_text),
                        )
                    )
                    pending_number = None
                    continue

                # The next block was not a safe title match.
                pending_number = None

            candidates = _get_heading_candidates(original_text or normalized_text)

            if candidates:
                accepted = [
                    candidate
                    for candidate in candidates
                    if not _is_amendment_note(candidate[1])
                ]

                for candidate_index, (number, title, start_offset) in enumerate(accepted):
                    segment_end = (
                        accepted[candidate_index + 1][2]
                        if candidate_index + 1 < len(accepted)
                        else len(original_text)
                    )
                    section_source = original_text[start_offset:segment_end]
                    detected.append(
                        SectionHeading(
                            provision_type=provision_type,
                            section_number=number,
                            title=title,
                            heading_text=normalized_text.strip(),
                            page_number=page_number,
                            block_order=block.get("order", 0),
                            source_start_offset=start_offset,
                            is_omitted=_is_omitted(section_source),
                        )
                    )
                continue

            standalone_number = _is_standalone_section_number(normalized_text)
            if standalone_number:
                pending_number = (
                    standalone_number,
                    page_number,
                    block.get("order", 0),
                )

    return detected
