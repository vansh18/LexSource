"""Keyword and semantic retrieval for current legal document versions."""
from collections import Counter
import logging
import re
from threading import Lock
import time
from typing import Any
from uuid import UUID

import numpy as np

from sqlalchemy import desc, func, literal_column, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import CollectionType, DocumentType, LegalDocument
from app.models.document_version import DocumentVersion
from app.models.legal_provision import DocumentProvision, LegalChunk
from app.services.retrieval.embeddings import embed_query


logger = logging.getLogger(__name__)
RRF_CONSTANT = 60
SEMANTIC_WEIGHT = 0.55
KEYWORD_WEIGHT = 0.45
MAX_CANDIDATES_PER_METHOD = 200
MAX_CHUNKS_PER_PROVISION = 2
SEMANTIC_SNAPSHOT_TTL_SECONDS = 30
TERM_COVERAGE_WEIGHT = 0.012
_semantic_snapshot_cache: dict[
    tuple,
    tuple[tuple, float, list[tuple[dict[str, Any], np.ndarray]], np.ndarray],
] = {}
_semantic_snapshot_lock = Lock()
_QUERY_STOP_WORDS = {
    "a", "an", "and", "are", "as", "about", "after", "be", "by", "can", "does",
    "do", "for", "from", "how", "in", "is", "it", "may", "must", "of", "on",
    "or", "the", "their", "them", "to", "under", "what", "when", "which", "who",
    "with",
}


def _apply_visibility(query: Any, user_id: UUID | None, official_only: bool) -> Any:
    if official_only or user_id is None:
        return query.filter(LegalDocument.collection_type == CollectionType.OFFICIAL)
    return query.filter(or_(
        LegalDocument.collection_type == CollectionType.OFFICIAL,
        LegalDocument.owner_user_id == user_id,
    ))


def _base_query(
    db: Session,
    document_type: DocumentType | None,
    user_id: UUID | None,
    official_only: bool,
) -> Any:
    query = (
        db.query(LegalChunk, DocumentProvision, LegalDocument, DocumentVersion)
        .join(DocumentProvision, LegalChunk.provision_id == DocumentProvision.id)
        .join(DocumentVersion, LegalChunk.document_version_id == DocumentVersion.id)
        .join(LegalDocument, DocumentVersion.document_id == LegalDocument.id)
        .filter(DocumentVersion.is_current.is_(True))
    )
    query = _apply_visibility(query, user_id, official_only)
    if document_type is not None:
        query = query.filter(LegalDocument.document_type == document_type)
    return query


def _lexical_query(query: str) -> Any | None:
    terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query, flags=re.UNICODE)))
    if not terms:
        return None

    config = literal_column("'simple'")
    tsquery = None
    for term in terms:
        term_query = func.plainto_tsquery(config, term)
        tsquery = term_query if tsquery is None else tsquery.op("||")(term_query)
    return tsquery


def _semantic_rows(
    db: Session,
    document_type: DocumentType | None,
    dimensions: int,
    user_id: UUID | None,
    official_only: bool,
) -> tuple[list[tuple[dict[str, Any], np.ndarray]], np.ndarray]:
    """Reuse the current embedded corpus snapshot across searches.

    JSON embeddings cannot use a vector index, so retrieval scores this small
    corpus in process. The signature detects re-embedding, chunk replacement,
    and current-version changes before a cached snapshot is reused.
    """
    with _semantic_snapshot_lock:
        return _load_semantic_rows(db, document_type, dimensions, user_id, official_only)


def _load_semantic_rows(
    db: Session,
    document_type: DocumentType | None,
    dimensions: int,
    user_id: UUID | None,
    official_only: bool,
) -> tuple[list[tuple[dict[str, Any], np.ndarray]], np.ndarray]:
    model_name = settings.EMBEDDING_MODEL
    cache_key = (
        id(db.get_bind()), document_type.value if document_type else None,
        str(user_id) if user_id else None, official_only, model_name, dimensions,
    )
    cached = _semantic_snapshot_cache.get(cache_key)
    if cached is not None and time.monotonic() - cached[1] < SEMANTIC_SNAPSHOT_TTL_SECONDS:
        return cached[2], cached[3]

    signature_query = (
        db.query(
            func.count(LegalChunk.id),
            func.count(func.distinct(DocumentVersion.id)),
            func.max(LegalChunk.embedded_at),
        )
        .join(DocumentProvision, LegalChunk.provision_id == DocumentProvision.id)
        .join(DocumentVersion, LegalChunk.document_version_id == DocumentVersion.id)
        .join(LegalDocument, DocumentVersion.document_id == LegalDocument.id)
        .filter(
            DocumentVersion.is_current.is_(True),
            LegalChunk.embedding.is_not(None),
            LegalChunk.embedding_model == model_name,
            LegalChunk.embedding_dimensions == dimensions,
        )
    )
    if document_type is not None:
        signature_query = signature_query.filter(LegalDocument.document_type == document_type)
    signature_query = _apply_visibility(signature_query, user_id, official_only)
    signature = tuple(signature_query.one())
    if cached is not None and cached[0] == signature:
        return cached[2], cached[3]

    base = _base_query(db, document_type, user_id, official_only)
    rows = (
        base.filter(
            LegalChunk.embedding.is_not(None),
            LegalChunk.embedding_model == model_name,
            LegalChunk.embedding_dimensions == dimensions,
        )
        .all()
    )
    snapshot = []
    for chunk, provision, document, version in rows:
        embedding = chunk.embedding
        if not isinstance(embedding, list) or len(embedding) != dimensions:
            continue
        # Cache plain values rather than ORM objects. The session that loaded
        # these rows is closed after the request, so cached ORM instances can
        # become detached/expired before a later request reuses this snapshot.
        payload = _candidate_payload(chunk, provision, document, version)
        snapshot.append((payload, np.asarray(embedding, dtype=np.float32)))
    matrix = (
        np.stack([vector for _row, vector in snapshot])
        if snapshot else np.empty((0, dimensions), dtype=np.float32)
    )
    _semantic_snapshot_cache[cache_key] = (signature, time.monotonic(), snapshot, matrix)
    return snapshot, matrix


def invalidate_semantic_snapshot_cache() -> None:
    """Drop cached vectors after corpus chunks or embeddings are updated."""
    with _semantic_snapshot_lock:
        _semantic_snapshot_cache.clear()


def _explicit_citation_references(query: str) -> set[str]:
    refs = re.findall(
        r"\b(section|rule|regulation|schedule)\s+([ivxlcdm]+|\d+[a-z]?)\b",
        query,
        flags=re.IGNORECASE,
    )
    return {f"{kind.lower()} {number.lower()}" for kind, number in refs}


def _query_term_coverage(query: str, text: str) -> float:
    query_terms = {
        term.lower() for term in re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if len(term) > 1 and term.lower() not in _QUERY_STOP_WORDS
    }
    if not query_terms:
        return 0.0
    text_terms = {term.lower() for term in re.findall(r"[^\W_]+", text, flags=re.UNICODE)}
    return len(query_terms.intersection(text_terms)) / len(query_terms)


def _candidate_payload(
    chunk: LegalChunk,
    provision: DocumentProvision,
    document: LegalDocument,
    version: DocumentVersion,
) -> dict[str, Any]:
    spans = chunk.source_spans or []
    pages = sorted({int(span["page_number"]) for span in spans if span.get("page_number")})
    citation = f"{document.title}, {chunk.citation_label}"
    return {
        "chunk_id": chunk.id,
        "document_id": document.id,
        "document_version_id": version.id,
        "provision_id": provision.id,
        "document_title": document.title,
        "document_type": document.document_type,
        "version_label": version.version_label,
        "citation": citation,
        "citation_label": chunk.citation_label,
        "provision_title": provision.title,
        # Answer generation can expand a matching chunk to the complete legal
        # provision, so a match on a section label does not hide the relevant
        # subsection in another chunk.
        "provision_text": provision.original_text,
        "text": chunk.source_text,
        "search_text": chunk.content,
        "source_url": version.source_url or document.source_url,
        "source_spans": spans,
        "page_numbers": pages or [provision.page_number],
        "semantic_score": None,
        "keyword_score": None,
        "matched_by": [],
    }


def hybrid_search(
    db: Session,
    query: str,
    *,
    limit: int = 5,
    document_type: DocumentType | None = None,
    semantic_query_vector: list[float] | None = None,
    user_id: UUID | None = None,
    official_only: bool = False,
) -> dict[str, Any]:
    """Rank lexical and semantic candidates using weighted reciprocal rank fusion."""
    candidates: dict[UUID, dict[str, Any]] = {}
    semantic_ranks: dict[UUID, int] = {}
    keyword_ranks: dict[UUID, int] = {}
    warnings: list[str] = []
    explicit_references = _explicit_citation_references(query)
    if semantic_query_vector is None:
        try:
            semantic_query_vector = embed_query(query)
        except Exception:
            logger.exception("Semantic query embedding failed; falling back to keywords")
            warnings.append(
                "Local semantic search is unavailable; results use keyword search only."
            )

    base = _base_query(db, document_type, user_id, official_only)
    if semantic_query_vector is not None:
        semantic_rows, semantic_matrix = _semantic_rows(
            db,
            document_type,
            len(semantic_query_vector),
            user_id,
            official_only,
        )
        query_vector = np.asarray(semantic_query_vector, dtype=np.float32)
        similarities = semantic_matrix @ query_vector
        scored = [
            (float(similarities[index]), payload)
            for index, (payload, _vector) in enumerate(semantic_rows)
        ]
        scored.sort(key=lambda item: item[0], reverse=True)
        for rank, (similarity, payload) in enumerate(
            scored[:MAX_CANDIDATES_PER_METHOD], start=1,
        ):
            chunk_id = payload["chunk_id"]
            candidates[chunk_id] = {
                **payload,
                "semantic_score": float(similarity),
                "matched_by": ["semantic"],
            }
            semantic_ranks[chunk_id] = rank

        if not semantic_rows:
            warnings.append(
                "No current chunks have embeddings for the configured model. "
                "Run the embedding command for the relevant documents."
            )

    tsquery = _lexical_query(query)
    if tsquery is not None:
        vector_expression = func.to_tsvector(
            literal_column("'simple'"),
            func.coalesce(LegalChunk.content, literal_column("''")),
        )
        rank_expression = func.ts_rank_cd(vector_expression, tsquery)
        lexical_rows = (
            base.with_entities(
                LegalChunk,
                DocumentProvision,
                LegalDocument,
                DocumentVersion,
                rank_expression.label("lexical_score"),
            )
            .filter(vector_expression.op("@@")(tsquery))
            .order_by(desc(rank_expression))
            .limit(MAX_CANDIDATES_PER_METHOD)
            .all()
        )
        for rank, row in enumerate(lexical_rows, start=1):
            chunk, provision, document, version, lexical_score = row
            if chunk.id not in candidates:
                candidates[chunk.id] = _candidate_payload(
                    chunk, provision, document, version,
                )
            candidates[chunk.id]["keyword_score"] = float(lexical_score)
            if "keyword" not in candidates[chunk.id]["matched_by"]:
                candidates[chunk.id]["matched_by"].append("keyword")
            keyword_ranks[chunk.id] = rank

    ranked: list[tuple[float, dict[str, Any]]] = []
    for chunk_id, result in candidates.items():
        score = (
            SEMANTIC_WEIGHT / (RRF_CONSTANT + semantic_ranks[chunk_id])
            if chunk_id in semantic_ranks else 0.0
        ) + (
            KEYWORD_WEIGHT / (RRF_CONSTANT + keyword_ranks[chunk_id])
            if chunk_id in keyword_ranks else 0.0
        )
        # Honor an explicit provision reference in the question. This is a
        # small tie-breaker for searches such as "what does Section 43A say?".
        citation_key = re.sub(r"\s+", " ", result["citation_label"].lower()).strip()
        if any(reference == citation_key for reference in explicit_references):
            score += 0.02
        score += TERM_COVERAGE_WEIGHT * _query_term_coverage(query, result["search_text"])
        result["hybrid_score"] = score
        ranked.append((score, result))

    ranked.sort(key=lambda item: item[0], reverse=True)
    results: list[dict[str, Any]] = []
    per_provision: Counter[UUID] = Counter()
    for _score, result in ranked:
        provision_id = result["provision_id"]
        if per_provision[provision_id] >= MAX_CHUNKS_PER_PROVISION:
            continue
        results.append(result)
        per_provision[provision_id] += 1
        if len(results) >= limit:
            break

    return {
        "query": query,
        "search_mode": (
            "HYBRID"
            if semantic_ranks and keyword_ranks
            else "SEMANTIC_ONLY"
            if semantic_ranks
            else "KEYWORD_ONLY"
            if keyword_ranks
            else "NO_MATCHES"
        ),
        "results": results,
        "warnings": warnings,
    }
