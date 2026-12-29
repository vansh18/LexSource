from types import SimpleNamespace

from app.services.retrieval.chunking import _citation_label


def test_chunk_citation_label_preserves_regulation_wording():
    provision = SimpleNamespace(provision_type="REGULATION", provision_number="3")

    assert _citation_label(provision) == "Regulation 3"
