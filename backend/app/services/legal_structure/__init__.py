from app.services.legal_structure.normalizer import (
    normalize_for_matching,
)

from app.services.legal_structure.region_detector import (
    detect_document_regions,
)

from .section_detector import (
    SectionHeading,
    detect_section_headings,
)
from .hierarchy_builder import (
    ChapterNode,
    LegalHierarchy,
    build_chapter_hierarchy,
)
from .parser import ParsedLegalDocument, parse_legal_document
from .provision_extractor import (
    LegalProvision,
    ProvisionExtractionResult,
    ProvisionSourceSpan,
    extract_provision_text,
)
from .provision_storage import persist_legal_provisions

__all__ = [
    "normalize_for_matching",
    "detect_document_regions",
    "SectionHeading",
    "detect_section_headings",
    "ChapterNode",
    "LegalHierarchy",
    "build_chapter_hierarchy",
    "ParsedLegalDocument",
    "parse_legal_document",
    "LegalProvision",
    "ProvisionExtractionResult",
    "ProvisionSourceSpan",
    "extract_provision_text",
    "persist_legal_provisions",
]
