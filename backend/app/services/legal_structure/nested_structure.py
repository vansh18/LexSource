import re
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from app.services.legal_structure.provision_extractor import (
    LegalProvision,
    ProvisionSourceSpan,
)


STRUCTURE_MARKER = re.compile(
    r"^[ \t]*(?:[-–—]\s*)?(?:"
    r"\(\s*(?P<label>\d+|[a-z]|[ivxlcdm]+)\s*\)"
    r"|(?P<keyword>Provided\s+that|Provided\s+further\s+that|"
    r"Explanation(?:\s+\d+)?))\s*[:.\-–—]*",
    re.IGNORECASE | re.MULTILINE,
)

SCHEDULE_HEADING = re.compile(
    r"^[ \t]*(?:(?:THE\s+)?(?P<word>FIRST|SECOND|THIRD|FOURTH|FIFTH|"
    r"SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|\d+)\s+SCHEDULE|"
    r"SCHEDULE\s+(?P<roman>[IVXLCDM]+|\d+)|"
    r"(?P<bare>(?:THE\s+)?SCHEDULE)\s*\.?\s*$)[^\r\n]*",
    re.IGNORECASE | re.MULTILINE,
)


class NestedProvision(BaseModel):
    provision_type: str
    provision_number: str | None = None
    text: str
    source_spans: list[ProvisionSourceSpan] = Field(default_factory=list)
    children: list["NestedProvision"] = Field(default_factory=list)


class ScheduleProvision(BaseModel):
    provision_number: str
    title: str
    original_text: str
    page_number: int
    block_order: int
    source_spans: list[ProvisionSourceSpan] = Field(default_factory=list)
    structure: list[NestedProvision] = Field(default_factory=list)


@dataclass
class _Marker:
    start: int
    end: int
    provision_type: str
    provision_number: str | None
    depth: int
    parent_index: int | None
    children: list[int] = field(default_factory=list)


def _spans_for_range(
    provision: LegalProvision,
    start: int,
    end: int,
) -> list[ProvisionSourceSpan]:
    result: list[ProvisionSourceSpan] = []
    cursor = 0
    for span in provision.source_spans:
        span_start = cursor
        span_end = span_start + len(span.text)
        overlap_start = max(start, span_start)
        overlap_end = min(end, span_end)
        if overlap_start < overlap_end:
            local_start = overlap_start - span_start
            local_end = overlap_end - span_start
            result.append(ProvisionSourceSpan(
                page_number=span.page_number,
                block_order=span.block_order,
                region=span.region,
                start_offset=span.start_offset + local_start,
                end_offset=span.start_offset + local_end,
                text=span.text[local_start:local_end],
                bbox=span.bbox,
            ))
        cursor = span_end + 1  # LegalProvision joins source blocks with "\n".
    return result


def parse_nested_provisions(provision: LegalProvision) -> list[NestedProvision]:
    """Detect conventional nested numbering within a section's exact text."""
    text = provision.original_text
    markers: list[_Marker] = []
    stack: list[int] = []

    for match in STRUCTURE_MARKER.finditer(text):
        label = match.group("label")
        keyword = match.group("keyword")
        if keyword:
            parent_index = stack[-1] if stack else None
            markers.append(_Marker(
                start=match.start(),
                end=match.end(),
                provision_type=(
                    "EXPLANATION"
                    if keyword.lower().startswith("explanation")
                    else "PROVISO"
                ),
                provision_number=None,
                depth=(markers[parent_index].depth + 1 if parent_index is not None else 1),
                parent_index=parent_index,
            ))
            if parent_index is not None:
                markers[parent_index].children.append(len(markers) - 1)
            continue

        if label is None:
            continue
        if label.isdigit():
            provision_type = "SUBSECTION"
            depth = 1
            stack = []
            parent_index = None
        elif len(label) == 1 and label.isalpha() and label.lower() not in {"i", "v", "x"}:
            provision_type = "CLAUSE"
            while stack and markers[stack[-1]].depth >= 2:
                stack.pop()
            parent_index = stack[-1] if stack else None
            depth = 2 if parent_index is not None else 1
        else:
            provision_type = "SUB_CLAUSE" if stack else "CLAUSE"
            while stack and markers[stack[-1]].depth >= 3:
                stack.pop()
            parent_index = stack[-1] if stack else None
            depth = 3 if parent_index is not None else 1

        markers.append(_Marker(
            start=match.start(),
            end=match.end(),
            provision_type=provision_type,
            provision_number=label,
            depth=depth,
            parent_index=parent_index,
        ))
        marker_index = len(markers) - 1
        if parent_index is not None:
            markers[parent_index].children.append(marker_index)
        if provision_type in {"SUBSECTION", "CLAUSE", "SUB_CLAUSE"}:
            stack.append(marker_index)

    def make_node(index: int) -> NestedProvision:
        marker = markers[index]
        next_sibling_or_ancestor = len(text)
        for candidate in markers[index + 1:]:
            if candidate.depth <= marker.depth:
                next_sibling_or_ancestor = candidate.start
                break
        spans = _spans_for_range(provision, marker.start, next_sibling_or_ancestor)
        return NestedProvision(
            provision_type=marker.provision_type,
            provision_number=marker.provision_number,
            text=text[marker.start:next_sibling_or_ancestor],
            source_spans=spans,
            children=[make_node(child) for child in marker.children],
        )

    return [
        make_node(index)
        for index, marker in enumerate(markers)
        if marker.parent_index is None
    ]


def _is_descendant(markers: list[_Marker], candidate: int, ancestor: int) -> bool:
    parent = markers[candidate].parent_index
    while parent is not None:
        if parent == ancestor:
            return True
        parent = markers[parent].parent_index
    return False


def extract_schedules(classified_document: dict) -> list[ScheduleProvision]:
    blocks = [
        (page.get("page_number", 0), block)
        for page in sorted(
            classified_document.get("pages", []),
            key=lambda item: item.get("page_number", 0),
        )
        for block in sorted(page.get("blocks", []), key=lambda item: item.get("order", 0))
        if block.get("region") == "schedule"
    ]

    schedules: list[ScheduleProvision] = []
    current: ScheduleProvision | None = None
    for page_number, block in blocks:
        text = block.get("original_text", block.get("normalized_text", ""))
        match = SCHEDULE_HEADING.search(text)
        if match:
            if current is not None:
                current.structure = parse_schedule_paragraphs(current.original_text, current.source_spans)
                schedules.append(current)
            heading = match.group(0).strip()
            number = match.group("roman") or (match.group("word") or "SCHEDULE").upper()
            number = {
                "FIRST": "I", "SECOND": "II", "THIRD": "III", "FOURTH": "IV",
                "FIFTH": "V", "SIXTH": "VI", "SEVENTH": "VII", "EIGHTH": "VIII",
                "NINTH": "IX", "TENTH": "X",
            }.get(number.upper(), number.upper())
            current = ScheduleProvision(
                provision_number=number,
                title=heading,
                original_text=text,
                page_number=page_number,
                block_order=block.get("order", 0),
                source_spans=[ProvisionSourceSpan(
                    page_number=page_number,
                    block_order=block.get("order", 0),
                    region="schedule",
                    start_offset=0,
                    end_offset=len(text),
                    text=text,
                    bbox=block.get("bbox"),
                )],
            )
        elif current is not None:
            current.original_text += "\n" + text
            current.source_spans.append(ProvisionSourceSpan(
                page_number=page_number,
                block_order=block.get("order", 0),
                region="schedule",
                start_offset=0,
                end_offset=len(text),
                text=text,
                bbox=block.get("bbox"),
            ))

    if current is not None:
        current.structure = parse_schedule_paragraphs(current.original_text, current.source_spans)
        schedules.append(current)
    return schedules


def parse_schedule_paragraphs(
    text: str,
    source_spans: list[ProvisionSourceSpan],
) -> list[NestedProvision]:
    markers = list(re.finditer(r"^[ \t]*(?P<number>\d+)[.)]\s*", text, re.MULTILINE))
    paragraphs: list[NestedProvision] = []
    for index, match in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        paragraphs.append(NestedProvision(
            provision_type="PARAGRAPH",
            provision_number=match.group("number"),
            text=text[match.start():end],
            source_spans=_spans_for_text_range(source_spans, match.start(), end),
        ))
    return paragraphs


def _spans_for_text_range(
    source_spans: list[ProvisionSourceSpan], start: int, end: int,
) -> list[ProvisionSourceSpan]:
    result: list[ProvisionSourceSpan] = []
    cursor = 0
    for span in source_spans:
        span_start = cursor
        span_end = span_start + len(span.text)
        overlap_start, overlap_end = max(start, span_start), min(end, span_end)
        if overlap_start < overlap_end:
            local_start, local_end = overlap_start - span_start, overlap_end - span_start
            result.append(ProvisionSourceSpan(
                page_number=span.page_number,
                block_order=span.block_order,
                region=span.region,
                start_offset=span.start_offset + local_start,
                end_offset=span.start_offset + local_end,
                text=span.text[local_start:local_end],
                bbox=span.bbox,
            ))
        cursor = span_end + 1
    return result
