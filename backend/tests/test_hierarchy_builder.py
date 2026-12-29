from app.services.legal_structure.hierarchy_builder import (
    build_chapter_hierarchy,
)
from app.services.legal_structure.section_detector import SectionHeading


def make_block(order, text, region="main_body"):
    return {
        "order": order,
        "original_text": text,
        "normalized_text": text,
        "region": region,
    }


def make_section(number, page, order):
    return SectionHeading(
        section_number=number,
        title=f"Section {number}",
        heading_text=f"{number}. Section {number}",
        page_number=page,
        block_order=order,
    )


def test_groups_sections_under_preceding_chapter_and_keeps_source_refs():
    document = {
        "pages": [
            {
                "page_number": 2,
                "blocks": [
                    make_block(1, "CHAPTER I"),
                    make_block(2, "PRELIMINARY", "table_of_contents"),
                    make_block(3, "1. Short title."),
                ],
            },
            {
                "page_number": 3,
                "blocks": [
                    make_block(0, "2. Definitions."),
                    make_block(4, "CHAPTER II"),
                    make_block(5, "3. Authentication."),
                ],
            },
        ]
    }

    hierarchy = build_chapter_hierarchy(
        document,
        [make_section("3", 3, 5), make_section("1", 2, 3), make_section("2", 3, 0)],
    )

    assert [chapter.chapter_number for chapter in hierarchy.chapters] == ["I", "II"]
    assert [section.section_number for section in hierarchy.chapters[0].sections] == ["1", "2"]
    assert [section.section_number for section in hierarchy.chapters[1].sections] == ["3"]
    assert hierarchy.chapters[0].page_number == 2
    assert hierarchy.chapters[0].block_order == 1
    assert hierarchy.ungrouped_sections == []


def test_sections_before_first_chapter_remain_ungrouped():
    document = {
        "pages": [{
            "page_number": 1,
            "blocks": [make_block(1, "CHAPTER I")],
        }]
    }

    hierarchy = build_chapter_hierarchy(
        document,
        [make_section("1", 1, 0)],
    )

    assert [section.section_number for section in hierarchy.ungrouped_sections] == ["1"]
    assert hierarchy.chapters[0].sections == []


def test_section_in_same_block_as_chapter_is_assigned_to_that_chapter():
    document = {
        "pages": [{
            "page_number": 1,
            "blocks": [make_block(0, "CHAPTER I\n1. Short title.")],
        }]
    }

    hierarchy = build_chapter_hierarchy(
        document,
        [make_section("1", 1, 0)],
    )

    assert [section.section_number for section in hierarchy.chapters[0].sections] == ["1"]


def test_ignores_chapter_labels_outside_main_body():
    document = {
        "pages": [{
            "page_number": 1,
            "blocks": [
                make_block(0, "CHAPTER I", "table_of_contents"),
                make_block(1, "CHAPTER II", "schedule"),
            ],
        }]
    }

    hierarchy = build_chapter_hierarchy(document, [])

    assert hierarchy.chapters == []


def test_detects_chapter_with_missing_space_and_amendment_marker():
    document = {
        "pages": [{
            "page_number": 4,
            "blocks": [
                make_block(0, "CHAPTERVII"),
                make_block(1, "2 [CHAPTER XII"),
                make_block(2, "CHAPTER XIIA"),
            ],
        }]
    }

    hierarchy = build_chapter_hierarchy(document, [])

    assert [chapter.chapter_number for chapter in hierarchy.chapters] == ["VII", "XII", "XIIA"]
    assert hierarchy.chapters[1].heading_text == "2 [CHAPTER XII"


def test_flags_mixed_arabic_and_roman_chapter_labels_for_review():
    document = {
        "pages": [{
            "page_number": 1,
            "blocks": [
                make_block(0, "CHAPTER 1"),
                make_block(1, "CHAPTER II"),
            ],
        }]
    }

    hierarchy = build_chapter_hierarchy(document, [])

    assert len(hierarchy.warnings) == 1
    assert "verify the extracted chapter labels" in hierarchy.warnings[0]
