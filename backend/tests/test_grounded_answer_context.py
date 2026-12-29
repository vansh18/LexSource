from unittest.mock import patch
from uuid import uuid4

from app.services.answer_generation.grounded_answer import (
    SYSTEM_PROMPT,
    generate_grounded_answer,
    _numbered_legal_references,
    _retrieval_query,
)


def test_follow_up_retrieval_keeps_prior_question_subject():
    context = [
        {
            "question": "What must a Data Fiduciary do after a personal data breach?",
            "answer": "Notify the Board and affected individuals.",
        }
    ]

    query = _retrieval_query("What if they fail to do so?", context)

    assert query == (
        "What must a Data Fiduciary do after a personal data breach?\n"
        "What if they fail to do so?"
    )
    assert "Notify the Board" not in query


def test_answer_prompt_treats_prior_answers_as_context_not_evidence():
    assert "prior assistant answers as" in SYSTEM_PROMPT
    assert "supported by the current source excerpts" in SYSTEM_PROMPT


def test_regulation_citations_are_included_in_claim_reference_checks():
    assert _numbered_legal_references(
        "The disclosure duty is set out in Regulation 7."
    ) == [("regulation", "7")]


def test_answer_generation_expands_a_retrieved_chunk_to_its_full_provision():
    provision_id = uuid4()
    version_id = uuid4()
    document_id = uuid4()
    full_text = "Section 6(1) requires consent to be free, specific, informed, unconditional and unambiguous."
    first_hit = {
        "provision_id": provision_id,
        "document_version_id": version_id,
        "document_id": document_id,
        "chunk_id": uuid4(),
        "citation": "DPDP Act, Section 6",
        "citation_label": "Section 6",
        "provision_title": "Consent",
        "page_numbers": [9],
        "text": "Later subsection of Section 6 only.",
        "provision_text": full_text,
    }
    duplicate_hit = {**first_hit, "chunk_id": uuid4(), "text": "Another later subsection."}
    captured_payload = {}

    def complete(*, system_prompt, user_payload):
        captured_payload.update(user_payload)
        return {
            "supported": True,
            "claims": [{"text": "Consent must be free, specific, informed, unconditional and unambiguous.", "source_ids": ["C1"]}],
        }

    with (
        patch(
            "app.services.answer_generation.grounded_answer.hybrid_search",
            return_value={"results": [first_hit, duplicate_hit], "warnings": []},
        ),
        patch(
            "app.services.answer_generation.grounded_answer.request_grounded_completion",
            side_effect=complete,
        ),
        patch(
            "app.services.answer_generation.grounded_answer._current_provisions_exist",
            return_value=True,
        ),
    ):
        answer = generate_grounded_answer(object(), "What conditions apply to consent?")

    assert answer["status"] == "ANSWERED"
    assert len(captured_payload["sources"]) == 1
    assert captured_payload["sources"][0]["text"] == full_text
    assert captured_payload["sources"][0]["text_scope"] == "complete provision"
    assert answer["citations"][0]["text"] == full_text
