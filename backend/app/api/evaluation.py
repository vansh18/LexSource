import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.document import LegalDocument
from app.models.document_version import DocumentVersion
from app.models.user import User
from app.database.session import SessionLocal
from app.services.auth import get_current_user
from app.services.retrieval.hybrid_search import hybrid_search
from app.services.retrieval.embeddings import embed_queries
from app.services.answer_generation import (
    AnswerModelNotConfigured,
    AnswerProviderError,
    generate_grounded_answer,
)


router = APIRouter(prefix="/api/v1/evaluation", tags=["Evaluation"])
DATASET = Path(__file__).resolve().parents[3] / "evaluation" / "benchmark_40.json"
REFUSAL_DATASET = Path(__file__).resolve().parents[3] / "evaluation" / "refusal_10.json"
TOP_K = 10


def _matched_expected_labels(expected_labels: set[str], retrieved_labels: list[str]) -> set[str]:
    """Allow a generic expected "Schedule" to match a numbered Schedule citation."""
    found = expected_labels.intersection(retrieved_labels)
    if "Schedule" in expected_labels and any(
        label.lower().startswith("schedule") for label in retrieved_labels
    ):
        found.add("Schedule")
    return found


def _refusal_metrics(rows: list[dict]) -> dict[str, int | float]:
    answerable = [row for row in rows if row["expected_answerable"]]
    unanswerable = [row for row in rows if not row["expected_answerable"]]
    answered = lambda row: row["actual_status"] == "ANSWERED"
    refused_count = sum(not answered(row) for row in rows)
    correct = sum(answered(row) == row["expected_answerable"] for row in rows)
    correct_refusals = sum(not answered(row) for row in unanswerable)
    false_answers = len(unanswerable) - correct_refusals
    return {
        "question_count": len(rows),
        "answerable_count": len(answerable),
        "unanswerable_count": len(unanswerable),
        "correct_classifications": correct,
        "classification_accuracy": round(correct / len(rows), 4) if rows else 0.0,
        "refusal_rate": round(refused_count / len(rows), 4) if rows else 0.0,
        "correct_refusals": correct_refusals,
        "unanswerable_refusal_recall": (
            round(correct_refusals / len(unanswerable), 4) if unanswerable else 0.0
        ),
        "false_answers": false_answers,
        "unanswerable_false_answer_rate": (
            round(false_answers / len(unanswerable), 4) if unanswerable else 0.0
        ),
    }


@router.post("/run")
def run_citation_evaluation(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if not DATASET.is_file():
        raise HTTPException(status_code=500, detail="Bundled 40-question evaluation set is missing.")
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    if len(dataset) != 40:
        raise HTTPException(status_code=500, detail="Evaluation set must contain exactly 40 questions.")

    try:
        query_vectors = embed_queries([item["question"] for item in dataset])
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The local query embedding model could not run the evaluation.") from exc

    source_versions = (
        db.query(DocumentVersion.original_filename, LegalDocument.id)
        .join(LegalDocument, LegalDocument.id == DocumentVersion.document_id)
        .filter(
            DocumentVersion.is_current.is_(True),
            DocumentVersion.original_filename.in_({item["source_pdf"] for item in dataset}),
        )
        .all()
    )
    source_ids = {filename: document_id for filename, document_id in source_versions}

    def retrieve(pair):
        item, query_vector = pair
        with SessionLocal() as search_db:
            return hybrid_search(
                search_db, item["question"], limit=TOP_K,
                semantic_query_vector=query_vector, official_only=True,
            )

    # The independent searches are read-only. A small bounded pool reduces
    # wall time while keeping database load and connection use predictable.
    with ThreadPoolExecutor(max_workers=5) as pool:
        retrievals = list(pool.map(retrieve, zip(dataset, query_vectors, strict=True)))

    correct_pairs = 0
    expected_pairs = 0
    all_questions_correct = 0
    rows = []
    for item, retrieval in zip(dataset, retrievals, strict=True):
        expected_labels = set(item["expected_sections"])
        expected_pairs += len(expected_labels)
        source_id = source_ids.get(item["source_pdf"])
        matching = [hit for hit in retrieval["results"] if source_id is not None and hit["document_id"] == source_id]
        retrieved_labels = list(dict.fromkeys(hit["citation_label"] for hit in matching))
        found = _matched_expected_labels(expected_labels, retrieved_labels)
        correct_pairs += len(found)
        question_correct = expected_labels.issubset(found)
        all_questions_correct += int(question_correct)
        rows.append({
            "id": item["id"],
            "question": item["question"],
            "source_pdf": item["source_pdf"],
            "expected_sections": sorted(expected_labels),
            "retrieved_sections": retrieved_labels,
            "matched_sections": sorted(found),
            "missing_sections": sorted(expected_labels - found),
            "correct": question_correct,
            "search_mode": retrieval["search_mode"],
        })

    return {
        "question_count": len(rows),
        "citation_pair_count": expected_pairs,
        "correct_citation_pairs": correct_pairs,
        "citation_accuracy": round(correct_pairs / expected_pairs, 4) if expected_pairs else 0.0,
        "fully_correct_questions": all_questions_correct,
        "question_accuracy": round(all_questions_correct / len(rows), 4) if rows else 0.0,
        "top_k": TOP_K,
        "results": rows,
    }


@router.post("/run-refusal")
def run_refusal_evaluation(
    _user: User = Depends(get_current_user),
):
    if not REFUSAL_DATASET.is_file():
        raise HTTPException(status_code=500, detail="Bundled refusal evaluation set is missing.")
    dataset = json.loads(REFUSAL_DATASET.read_text(encoding="utf-8"))
    if len(dataset) != 10:
        raise HTTPException(status_code=500, detail="Refusal evaluation set must contain exactly 10 questions.")

    rows = []
    with SessionLocal() as answer_db:
        for item in dataset:
            try:
                result = generate_grounded_answer(
                    answer_db,
                    item["question"],
                    result_limit=5,
                    user_id=_user.id,
                    official_only=True,
                )
            except AnswerModelNotConfigured as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
            except AnswerProviderError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
            rows.append({
                "id": item["id"],
                "question": item["question"],
                "expected_answerable": item["expected_answerable"],
                "actual_status": result["status"],
                "refusal_reason": result.get("refusal_reason"),
                "citation_count": len(result.get("citations", [])),
            })

    return {**_refusal_metrics(rows), "results": rows}
