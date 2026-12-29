from app.services.legal_structure.section_detector import (
    detect_section_headings,
)


def make_document(blocks):
    return {
        "pages": [
            {
                "page_number": 1,
                "blocks": blocks,
            }
        ]
    }


def make_block(order, text, region="main_body"):
    return {
        "order": order,
        "original_text": text,
        "normalized_text": text,
        "region": region,
    }


def test_detects_normal_section_heading():
    document = make_document([
        make_block(0, "1. Short title, extent and commencement."),
        make_block(1, "(1) This Act may be called the Example Act."),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "1"
    assert "Short title" in sections[0].title


def test_detects_alphabetic_section_number():
    document = make_document([
        make_block(
            0,
            "1 / [66A. Punishment for sending offensive messages.]",
        ),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "66A"


def test_detects_hyphenated_rule_number():
    document = make_document([
        make_block(0, "3-A. Promptness and Courtesy."),
        make_block(1, "A government servant shall attend to all communications promptly."),
    ])

    sections = detect_section_headings(document, provision_type="RULE")

    assert len(sections) == 1
    assert sections[0].section_number == "3-A"
    assert sections[0].provision_type == "RULE"


def test_detects_omitted_section():
    document = make_document([
        make_block(
            0,
            "20. [Controller to act as repository.] "
            "Omitted by the Amendment Act.",
        ),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "20"
    assert sections[0].is_omitted is True


def test_ignores_subsection_numbers():
    document = make_document([
        make_block(0, "1. Short title."),
        make_block(1, "(1) This Act may be called the Example Act."),
        make_block(2, "(2) It shall extend to India."),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "1"


def test_ignores_non_body_regions():
    document = make_document([
        make_block(0, "1. Table of contents entry.", "table_of_contents"),
        make_block(1, "2. A footnote.", "footnotes"),
        make_block(2, "3. A schedule entry.", "schedule"),
    ])

    sections = detect_section_headings(document)

    assert sections == []


def test_detects_section_number_and_title_in_separate_blocks():
    document = make_document([
        make_block(0, "20."),
        make_block(1, "[Controller to act as repository.]"),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "20"
    assert "Controller" in sections[0].title


def test_skips_amendment_note_and_continues_detection():
    document = make_document([
        make_block(0, "1. Subs. by Act 10 of 2009, s. 2."),
        make_block(1, "1. 17th October, 2000, vide notification No. G.S.R. 788 (E)."),
        make_block(2, "14. Secure electronic record."),
    ])

    sections = detect_section_headings(document)

    assert [section.section_number for section in sections] == ["14"]


def test_detects_heading_after_running_header_in_same_block():
    document = make_document([
        make_block(
            0,
            "SECURE ELECTRONIC RECORDS AND SECURE\n"
            "1 [ELECTRONIC SIGNATURE]\n"
            "14. Secure electronic record.\n"
            "-Where any security procedure has been applied.",
        ),
    ])

    sections = detect_section_headings(document)

    assert len(sections) == 1
    assert sections[0].section_number == "14"
    assert "Secure electronic record" in sections[0].title


def test_detects_multiple_headings_within_one_source_block_and_offsets():
    text = "1. First provision.\nFirst text.\n2. Second provision.\nSecond text."
    document = make_document([make_block(0, text)])

    sections = detect_section_headings(document)

    assert [section.section_number for section in sections] == ["1", "2"]
    assert [section.source_start_offset for section in sections] == [0, text.index("2.")]


def test_omitted_status_is_scoped_to_each_heading_in_shared_block():
    text = (
        "48. Appellate Tribunal.\n"
        "49. [Composition of Tribunal.] Omitted by Act 7 of 2017."
    )
    sections = detect_section_headings(make_document([make_block(0, text)]))

    assert [section.section_number for section in sections] == ["48", "49"]
    assert [section.is_omitted for section in sections] == [False, True]


def test_preserves_page_and_block_reference():
    document = {
        "pages": [
            {
                "page_number": 14,
                "blocks": [
                    make_block(7, "22. Application for licence."),
                ],
            }
        ]
    }

    sections = detect_section_headings(document)

    assert sections[0].page_number == 14
    assert sections[0].block_order == 7
