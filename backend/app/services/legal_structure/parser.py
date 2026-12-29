from typing import Any

from pydantic import BaseModel, Field

from app.services.legal_structure.hierarchy_builder import (
    LegalHierarchy,
    build_chapter_hierarchy,
)
from app.services.legal_structure.region_detector import detect_document_regions
from app.services.legal_structure.provision_extractor import (
    LegalProvision,
    extract_provision_text,
)
from app.services.legal_structure.nested_structure import (
    ScheduleProvision,
    extract_schedules,
    parse_nested_provisions,
)
from app.services.legal_structure.section_detector import (
    SectionHeading,
    detect_section_headings,
)


class ParsedLegalDocument(BaseModel):
    # Keep extraction as supplied so normalized structural output never
    # replaces the source text or layout metadata.
    extraction: dict[str, Any]
    regions: dict[str, Any]
    sections: list[SectionHeading]
    provisions: list[LegalProvision]
    schedules: list[ScheduleProvision] = Field(default_factory=list)
    hierarchy: LegalHierarchy
    warnings: list[str] = Field(default_factory=list)


def parse_legal_document(
    extraction: dict[str, Any],
    document_type: str = "ACT",
) -> ParsedLegalDocument:
    """Run region detection, section detection, and chapter grouping."""
    regions = detect_document_regions(extraction)
    normalized_document_type = document_type.upper()
    if normalized_document_type == "RULE":
        provision_type = "RULE"
    elif normalized_document_type == "REGULATION":
        provision_type = "REGULATION"
    else:
        provision_type = "SECTION"
    sections = detect_section_headings(regions, provision_type=provision_type)
    provision_result = extract_provision_text(regions, sections)
    for provision in provision_result.provisions:
        provision.structure = parse_nested_provisions(provision)
    schedules = extract_schedules(regions)
    hierarchy = build_chapter_hierarchy(regions, sections)

    return ParsedLegalDocument(
        extraction=extraction,
        regions=regions,
        sections=sections,
        provisions=provision_result.provisions,
        schedules=schedules,
        hierarchy=hierarchy,
        warnings=[
            *regions.get("warnings", []),
            *provision_result.warnings,
            *hierarchy.warnings,
        ],
    )
