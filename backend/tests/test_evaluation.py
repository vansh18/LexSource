from app.api.evaluation import _matched_expected_labels, _refusal_metrics
from app.services.retrieval.hybrid_search import _query_term_coverage


def test_generic_schedule_expectation_matches_numbered_schedule_citation():
    assert _matched_expected_labels(
        {"Section 33", "Schedule"},
        ["Schedule I", "Section 8"],
    ) == {"Schedule"}


def test_query_term_coverage_prefers_text_with_specific_question_terms():
    exact = _query_term_coverage(
        "What must an intermediary preserve and retain?",
        "An intermediary must preserve and retain information.",
    )
    vague = _query_term_coverage(
        "What must an intermediary preserve and retain?",
        "A person must keep documents available.",
    )
    assert exact > vague


def test_refusal_metrics_distinguish_correct_refusals_and_false_answers():
    report = _refusal_metrics([
        {"expected_answerable": True, "actual_status": "ANSWERED"},
        {"expected_answerable": True, "actual_status": "REFUSED"},
        {"expected_answerable": False, "actual_status": "REFUSED"},
        {"expected_answerable": False, "actual_status": "ANSWERED"},
    ])

    assert report["classification_accuracy"] == 0.5
    assert report["refusal_rate"] == 0.5
    assert report["correct_refusals"] == 1
    assert report["unanswerable_false_answer_rate"] == 0.5
