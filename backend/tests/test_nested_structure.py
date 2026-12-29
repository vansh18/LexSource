from app.services.legal_structure.nested_structure import (
    extract_schedules,
    parse_nested_provisions,
)
from app.services.legal_structure.provision_extractor import (
    LegalProvision,
    ProvisionSourceSpan,
)
from app.services.legal_structure.section_detector import SectionHeading


def test_nested_provisions_preserve_parenting_and_source_offsets():
    text = (
        "1. Duties\n(1) A person shall act;\n(a) with care;\n"
        "(i) maintain records;\nProvided that records may be electronic.\n"
        "Explanation. For this section, person includes an entity."
    )
    provision = LegalProvision(
        section=SectionHeading(
            section_number="1", title="Duties", heading_text="1. Duties",
            page_number=1, block_order=0,
        ),
        original_text=text,
        source_spans=[ProvisionSourceSpan(
            page_number=1, block_order=0, region="main_body",
            start_offset=0, end_offset=len(text), text=text,
        )],
    )

    nodes = parse_nested_provisions(provision)

    assert [node.provision_type for node in nodes] == ["SUBSECTION"]
    assert nodes[0].children[0].provision_type == "CLAUSE"
    assert nodes[0].children[0].children[0].provision_type == "SUB_CLAUSE"
    assert [node.provision_type for node in nodes[0].children[0].children[0].children] == [
        "PROVISO", "EXPLANATION",
    ]
    assert nodes[0].source_spans[0].start_offset == text.index("(1)")
    assert "(i) maintain records" in nodes[0].children[0].text


def test_schedule_paragraphs_keep_their_source_spans():
    schedule_text = "THE FIRST SCHEDULE\n1. First item\n2. Second item"
    classified = {"pages": [{"page_number": 1, "blocks": [{
        "order": 4, "region": "schedule", "original_text": schedule_text,
    }]}]}

    schedules = extract_schedules(classified)

    assert len(schedules) == 1
    assert schedules[0].provision_number == "I"
    assert [node.provision_number for node in schedules[0].structure] == ["1", "2"]
    assert schedules[0].structure[0].source_spans[0].start_offset == schedule_text.index("1.")


def test_roman_schedule_heading_is_extracted_and_normalized():
    schedule_text = "Schedule IV – 1.5%\n1. First item"
    classified = {"pages": [{"page_number": 1, "blocks": [{
        "order": 1, "region": "schedule", "original_text": schedule_text,
    }]}]}

    schedules = extract_schedules(classified)

    assert len(schedules) == 1
    assert schedules[0].provision_number == "IV"


def test_unnumbered_schedule_heading_is_extracted():
    classified = {"pages": [{"page_number": 1, "blocks": [
        {"order": 0, "region": "main_body", "original_text": "42. Power to amend Schedule."},
        {"order": 1, "region": "schedule", "original_text": "THE SCHEDULE"},
        {"order": 2, "region": "schedule", "original_text": "Penalty for breach."},
    ]}]}

    schedules = extract_schedules(classified)

    assert len(schedules) == 1
    assert schedules[0].provision_number == "SCHEDULE"
    assert "Penalty for breach" in schedules[0].original_text
