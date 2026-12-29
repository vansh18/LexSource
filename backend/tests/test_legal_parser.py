from app.services.legal_structure import parse_legal_document


def test_parser_combines_regions_sections_and_hierarchy_without_mutating_source():
    extraction = {
        "document_title": "Example Act",
        "source_format": "HTML",
        "total_pages": 1,
        "total_blocks": 3,
        "full_text": "CHAPTER I\n1. Short title.",
        "pages": [{
            "page_number": 1,
            "text": "CHAPTER I\n1. Short title.",
            "blocks": [
                {"order": 0, "text": "CHAPTER I", "bbox": None},
                {"order": 1, "text": "1. Short title.", "bbox": None},
            ],
        }],
        "warnings": [],
    }
    original = {
        **extraction,
        "pages": [{**extraction["pages"][0], "blocks": [dict(b) for b in extraction["pages"][0]["blocks"]]}],
    }

    parsed = parse_legal_document(extraction)

    assert parsed.extraction == original
    assert parsed.extraction["full_text"] == "CHAPTER I\n1. Short title."
    assert parsed.regions["pages"][0]["blocks"][0]["region"] == "main_body"
    assert [section.section_number for section in parsed.sections] == ["1"]
    assert [chapter.chapter_number for chapter in parsed.hierarchy.chapters] == ["I"]
    assert [section.section_number for section in parsed.hierarchy.chapters[0].sections] == ["1"]
    assert len(parsed.provisions) == 1
    assert parsed.provisions[0].original_text == "1. Short title."
    assert parsed.provisions[0].source_spans[0].text == "1. Short title."


def test_schedule_heading_without_the_is_not_parsed_as_rules():
    extraction = {
        "document_title": "Example Rules",
        "source_format": "PDF",
        "full_text": "1. Short title.\nSIXTH SCHEDULE\n1. Classes of officials.",
        "pages": [{
            "page_number": 1,
            "text": "1. Short title.\nSIXTH SCHEDULE\n1. Classes of officials.",
            "blocks": [
                {"order": 0, "text": "1. Short title."},
                {"order": 1, "text": "SIXTH SCHEDULE"},
                {"order": 2, "text": "1. Classes of officials."},
            ],
        }],
    }

    parsed = parse_legal_document(extraction, document_type="RULE")

    assert [provision.section.section_number for provision in parsed.provisions] == ["1"]
    assert parsed.provisions[0].section.provision_type == "RULE"
    assert len(parsed.schedules) == 1
    assert parsed.schedules[0].provision_number == "VI"
    assert parsed.schedules[0].structure[0].provision_number == "1"


def test_regulations_keep_regulation_citation_type():
    extraction = {
        "document_title": "Example Regulations",
        "source_format": "PDF",
        "full_text": "1. Definitions.\n2. Prohibition.",
        "pages": [{
            "page_number": 1,
            "text": "1. Definitions.\n2. Prohibition.",
            "blocks": [
                {"order": 0, "text": "1. Definitions."},
                {"order": 1, "text": "2. Prohibition."},
            ],
        }],
    }

    parsed = parse_legal_document(extraction, document_type="REGULATION")

    assert [section.provision_type for section in parsed.sections] == [
        "REGULATION", "REGULATION",
    ]
