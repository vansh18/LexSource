from typing import Any

from pydantic import BaseModel, Field

from app.services.legal_structure.section_detector import SectionHeading


class ProvisionSourceSpan(BaseModel):
    page_number: int
    block_order: int
    region: str
    start_offset: int
    end_offset: int
    text: str
    bbox: list[float] | None = None


class LegalProvision(BaseModel):
    section: SectionHeading
    original_text: str
    source_spans: list[ProvisionSourceSpan] = Field(default_factory=list)
    structure: list[Any] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ProvisionExtractionResult(BaseModel):
    provisions: list[LegalProvision] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def extract_provision_text(
    classified_document: dict[str, Any],
    sections: list[SectionHeading],
) -> ProvisionExtractionResult:
    """Reconstruct section text from exact source-block slices.

    Main-body and footnote blocks are retained. Footnotes can contain
    amendment history; they remain attached to the preceding section so
    their provenance is not lost. Other regions, including schedules, do
    not become part of an Act section.
    """
    ordered_blocks: list[tuple[int, int, str, str, list[float] | None]] = []
    for page in sorted(
        classified_document.get("pages", []),
        key=lambda item: item.get("page_number", 0),
    ):
        page_number = page.get("page_number", 0)
        for block in sorted(
            page.get("blocks", []),
            key=lambda item: item.get("order", 0),
        ):
            region = block.get("region", "unknown")
            if region not in {"main_body", "footnotes"}:
                continue
            text = block.get("original_text", block.get("normalized_text", ""))
            ordered_blocks.append((
                page_number,
                block.get("order", 0),
                region,
                text,
                block.get("bbox"),
            ))

    sorted_sections = sorted(
        sections,
        key=lambda item: (
            item.page_number,
            item.block_order,
            item.source_start_offset,
        ),
    )
    provisions: list[LegalProvision] = []
    global_warnings: list[str] = []

    for section_index, section in enumerate(sorted_sections):
        start_location = (
            section.page_number,
            section.block_order,
            section.source_start_offset,
        )
        next_section = (
            sorted_sections[section_index + 1]
            if section_index + 1 < len(sorted_sections)
            else None
        )
        end_location = (
            (
                next_section.page_number,
                next_section.block_order,
                next_section.source_start_offset,
            )
            if next_section is not None
            else None
        )

        start_index = next(
            (
                index
                for index, (page_number, block_order, _region, _text, _bbox)
                in enumerate(ordered_blocks)
                if (page_number, block_order) == start_location[:2]
            ),
            None,
        )
        warnings: list[str] = []
        spans: list[ProvisionSourceSpan] = []

        if start_index is None:
            warnings.append(
                f"Section {section.section_number} source block "
                f"({section.page_number}, {section.block_order}) was not found."
            )
            global_warnings.extend(warnings)
            provisions.append(LegalProvision(
                section=section,
                original_text="",
                warnings=warnings,
            ))
            continue

        for block_index in range(start_index, len(ordered_blocks)):
            page_number, block_order, region, block_text, bbox = ordered_blocks[block_index]
            block_location = (page_number, block_order)

            if end_location is not None and block_location > end_location[:2]:
                break

            start_offset = (
                section.source_start_offset
                if block_index == start_index
                else 0
            )
            end_offset = len(block_text)
            if end_location is not None and block_location == end_location[:2]:
                end_offset = end_location[2]

            start_offset = max(0, min(start_offset, len(block_text)))
            end_offset = max(start_offset, min(end_offset, len(block_text)))
            span_text = block_text[start_offset:end_offset]
            if span_text:
                spans.append(ProvisionSourceSpan(
                    page_number=page_number,
                    block_order=block_order,
                    region=region,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    text=span_text,
                    bbox=bbox,
                ))

            if end_location is not None and block_location == end_location[:2]:
                break

        if not spans:
            warnings.append(
                f"Section {section.section_number} produced no source text."
            )
            global_warnings.extend(warnings)

        provisions.append(LegalProvision(
            section=section,
            original_text="\n".join(span.text for span in spans),
            source_spans=spans,
            warnings=warnings,
        ))

    return ProvisionExtractionResult(
        provisions=provisions,
        warnings=global_warnings,
    )
