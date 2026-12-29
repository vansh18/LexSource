from app.services.legal_structure.provision_extractor import extract_provision_text
from app.services.legal_structure.section_detector import detect_section_headings


def make_block(order, text, region="main_body"):
    return {
        "order": order,
        "original_text": text,
        "normalized_text": text,
        "region": region,
    }


def test_reconstructs_multi_block_provisions_and_keeps_footnotes():
    document = {
        "pages": [
            {
                "page_number": 1,
                "blocks": [
                    make_block(0, "1. First provision."),
                    make_block(1, "First body text."),
                    make_block(2, "1. Subs. by Act 10 of 2009.", "footnotes"),
                    make_block(3, "2. Second provision."),
                    make_block(4, "Second body text."),
                    make_block(5, "THE FIRST SCHEDULE", "schedule"),
                ],
            },
            {
                "page_number": 2,
                "blocks": [make_block(0, "Continued schedule text.", "schedule")],
            },
        ]
    }
    sections = detect_section_headings(document)

    result = extract_provision_text(document, sections)

    assert len(result.provisions) == 2
    first, second = result.provisions
    assert [span.text for span in first.source_spans] == [
        "1. First provision.",
        "First body text.",
        "1. Subs. by Act 10 of 2009.",
    ]
    assert first.source_spans[-1].region == "footnotes"
    assert "Subs. by Act 10 of 2009" in first.original_text
    assert second.original_text == "2. Second provision.\nSecond body text."
    assert all(span.region != "schedule" for provision in result.provisions for span in provision.source_spans)
    assert result.warnings == []


def test_splits_two_provisions_inside_one_block_at_exact_offsets():
    text = "1. First provision.\nFirst body.\n2. Second provision.\nSecond body."
    document = {
        "pages": [{
            "page_number": 1,
            "blocks": [make_block(0, text)],
        }]
    }
    sections = detect_section_headings(document)

    result = extract_provision_text(document, sections)

    assert [provision.section.section_number for provision in result.provisions] == ["1", "2"]
    assert result.provisions[0].original_text == "1. First provision.\nFirst body.\n"
    assert result.provisions[1].original_text == "2. Second provision.\nSecond body."
    assert result.provisions[0].source_spans[0].end_offset == text.index("2.")
    assert result.provisions[1].source_spans[0].start_offset == text.index("2.")
