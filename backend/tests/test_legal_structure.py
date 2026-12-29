from app.services.legal_structure import (
    normalize_for_matching,
    detect_document_regions,
)


def make_block(order, text):
    return {
        "order": order,
        "text": text,
        "bbox": None,
        "block_type": "text",
    }


def make_page(number, text, blocks):
    return {
        "page_number": number,
        "text": text,
        "blocks": blocks,
    }


def test_heading_normalization():
    assert normalize_for_matching("P\nRELIMINARY") == "PRELIMINARY"
    assert normalize_for_matching("D\nUTIES") == "DUTIES"
    assert normalize_for_matching("N\nO. 21") == "NO. 21"


def test_toc_continues_across_pages():
    extraction = {
        "pages": [
            make_page(
                1,
                "ARRANGEMENT OF SECTIONS",
                [make_block(0, "ARRANGEMENT OF SECTIONS")],
            ),
            make_page(
                2,
                "1. Short title\n2. Definitions",
                [make_block(0, "1. Short title")],
            ),
            make_page(
                3,
                "BE it enacted by Parliament",
                [make_block(0, "BE it enacted by Parliament")],
            ),
        ]
    }

    result = detect_document_regions(extraction)

    assert result["pages"][0]["region"] == "table_of_contents"
    assert result["pages"][1]["region"] == "table_of_contents"
    assert result["pages"][2]["region"] == "preamble"


def test_preamble_and_main_body_are_separated():
    extraction = {
        "pages": [
            make_page(
                5,
                "BE it enacted by Parliament\nCHAPTER 1\n1. Short title",
                [
                    make_block(0, "THE INFORMATION TECHNOLOGY ACT, 2000"),
                    make_block(1, "BE it enacted by Parliament"),
                    make_block(2, "CHAPTER 1"),
                    make_block(3, "1. Short title, extent and application."),
                ],
            )
        ]
    }

    result = detect_document_regions(extraction)
    blocks = result["pages"][0]["blocks"]

    assert blocks[0]["region"] == "front_matter"
    assert blocks[1]["region"] == "preamble"
    assert blocks[2]["region"] == "main_body"
    assert blocks[3]["region"] == "main_body"


def test_footnotes_are_separated():
    extraction = {
        "pages": [
            make_page(
                14,
                "21. Licence\n1. Subs. by Act 10 of 2009",
                [
                    make_block(0, "21. Licence to issue certificates."),
                    make_block(1, "1. Subs. by Act 10 of 2009."),
                ],
            )
        ]
    }

    result = detect_document_regions(extraction)
    blocks = result["pages"][0]["blocks"]

    assert blocks[0]["region"] == "main_body"
    assert blocks[1]["region"] == "footnotes"


def test_mixed_legal_text_is_not_discarded_as_footnote():
    extraction = {
        "pages": [
            make_page(
                5,
                "BE it enacted by Parliament",
                [
                    make_block(0, "CHAPTER 1"),
                    make_block(
                        1,
                        "(c) an adjudicating officer appointed under "
                        "section 46;\n\n1. Subs. by Act 10 of 2009."
                    ),
                ],
            )
        ]
    }

    result = detect_document_regions(extraction)
    blocks = result["pages"][0]["blocks"]

    assert blocks[1]["region"] == "main_body"


def test_schedules_are_separated():
    extraction = {
        "pages": [
            make_page(
                36,
                "THE FIRST SCHEDULE\n1. A negotiable instrument",
                [
                    make_block(0, "1 [THE FIRST SCHEDULE"),
                    make_block(1, "1. A negotiable instrument"),
                ],
            )
        ]
    }

    result = detect_document_regions(extraction)
    blocks = result["pages"][0]["blocks"]

    assert blocks[0]["region"] == "schedule"
    assert blocks[1]["region"] == "schedule"


def test_unnumbered_schedule_heading_starts_schedule_region():
    extraction = {"pages": [make_page(24, "THE SCHEDULE", [
        make_block(0, "THE SCHEDULE"),
        make_block(1, "Penalty for breach."),
    ])]}

    result = detect_document_regions(extraction)
    blocks = result["pages"][0]["blocks"]

    assert [block["region"] for block in blocks] == ["schedule", "schedule"]
