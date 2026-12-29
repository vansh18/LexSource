from uuid import uuid4

from app.models.legal_provision import DocumentProvision
from app.services.legal_structure import parse_legal_document
from app.services.legal_structure.provision_storage import persist_legal_provisions


class FakeQuery:
    def __init__(self, db):
        self.db = db

    def filter(self, *_conditions):
        return self

    def delete(self, **_kwargs):
        self.db.deleted_existing = True


class FakeSession:
    def __init__(self):
        self.deleted_existing = False
        self.rows = []
        self.flushed = False

    def query(self, _model):
        return FakeQuery(self)

    def add_all(self, rows):
        self.rows.extend(rows)

    def flush(self):
        self.flushed = True


def test_persists_versioned_sections_with_exact_source_provenance():
    extraction = {
        "source_format": "HTML",
        "full_text": "CHAPTER I\n1. Short title.\nText.",
        "pages": [{
            "page_number": 1,
            "text": "CHAPTER I\n1. Short title.\nText.",
            "blocks": [
                {"order": 0, "text": "CHAPTER I", "bbox": None},
                {"order": 1, "text": "1. Short title.\nText.", "bbox": None},
            ],
        }],
    }
    parsed = parse_legal_document(extraction)
    session = FakeSession()
    version_id = uuid4()

    count = persist_legal_provisions(session, version_id, parsed)

    assert count == 1
    assert session.deleted_existing is True
    assert session.flushed is True
    row = session.rows[0]
    assert isinstance(row, DocumentProvision)
    assert row.document_version_id == version_id
    assert row.provision_number == "1"
    assert row.chapter_number == "I"
    assert row.original_text == "1. Short title.\nText."
    assert row.source_spans[0]["text"] == row.original_text
    assert row.parent_id is None


def test_duplicate_provision_numbers_keep_the_most_complete_text():
    extraction = {
        "source_format": "HTML",
        "full_text": "1. Short title.\nActual rule text in full.",
        "pages": [{
            "page_number": 1,
            "text": "1. Short title.\nActual rule text in full.",
            "blocks": [{
                "order": 0,
                "text": "1. Short title.\nActual rule text in full.",
                "bbox": None,
            }],
        }],
    }
    parsed = parse_legal_document(extraction, document_type="RULE")
    longer_copy = parsed.provisions[0].model_copy(deep=True)
    longer_copy.original_text += "\nAdditional substantive text."
    parsed.provisions.append(longer_copy)
    session = FakeSession()

    count = persist_legal_provisions(session, uuid4(), parsed)

    assert count == 1
    assert "Additional substantive text." in session.rows[0].original_text
    assert any("Repeated rule number 1" in warning for warning in session.rows[0].parser_warnings)
