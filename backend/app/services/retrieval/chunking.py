"""Create repeatable retrieval chunks while retaining legal citations."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.legal_provision import DocumentProvision, LegalChunk


# Keep chunks well below the embedding model's 512-token input limit.
MAX_CHUNK_CHARACTERS = 900
CHUNK_OVERLAP_CHARACTERS = 100


def split_provision_text(
    text: str,
    max_characters: int = MAX_CHUNK_CHARACTERS,
    overlap_characters: int = CHUNK_OVERLAP_CHARACTERS,
) -> list[tuple[int, int]]:
    """Return exact character ranges, preferring paragraph boundaries.

    Short provisions stay intact. Long provisions split near a newline or
    whitespace boundary and overlap slightly so context survives the split.
    """
    if max_characters < 1:
        raise ValueError("max_characters must be positive")
    if overlap_characters < 0 or overlap_characters >= max_characters:
        raise ValueError("overlap must be non-negative and smaller than chunk size")
    if not text:
        return []

    ranges: list[tuple[int, int]] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + max_characters, length)
        if end < length:
            lower_bound = start + max(1, max_characters // 2)
            boundary = max(
                text.rfind("\n", lower_bound, end),
                text.rfind(" ", lower_bound, end),
            )
            if boundary > start:
                end = boundary

        ranges.append((start, end))
        if end >= length:
            break
        start = max(start + 1, end - overlap_characters)

    return ranges


def _source_spans_for_range(
    source_spans: list[dict],
    start: int,
    end: int,
) -> list[dict]:
    selected: list[dict] = []
    cursor = 0
    for source_span in source_spans:
        span_text = source_span.get("text", "")
        span_start = cursor
        span_end = span_start + len(span_text)
        overlap_start = max(start, span_start)
        overlap_end = min(end, span_end)
        if overlap_start < overlap_end:
            local_start = overlap_start - span_start
            local_end = overlap_end - span_start
            mapped = dict(source_span)
            mapped["start_offset"] = source_span["start_offset"] + local_start
            mapped["end_offset"] = source_span["start_offset"] + local_end
            mapped["text"] = span_text[local_start:local_end]
            selected.append(mapped)
        cursor = span_end + 1  # provision text joins source blocks with newline
    return selected


def _citation_label(provision: DocumentProvision) -> str:
    if provision.provision_type == "SCHEDULE":
        if provision.provision_number.upper() == "SCHEDULE":
            return "Schedule"
        return f"Schedule {provision.provision_number}"
    label = {
        "RULE": "Rule",
        "REGULATION": "Regulation",
    }.get(provision.provision_type, "Section")
    return f"{label} {provision.provision_number}"


def rebuild_chunks_for_version(db: Session, version_id: UUID) -> int:
    """Idempotently rebuild all retrieval chunks for one document version."""
    provisions = (
        db.query(DocumentProvision)
        .filter(DocumentProvision.document_version_id == version_id)
        .order_by(DocumentProvision.sort_order, DocumentProvision.id)
        .all()
    )
    db.query(LegalChunk).filter(
        LegalChunk.document_version_id == version_id
    ).delete(synchronize_session=False)

    chunks: list[LegalChunk] = []
    for provision in provisions:
        text = provision.original_text or ""
        ranges = split_provision_text(text)
        citation_label = _citation_label(provision)
        total_chunks = len(ranges)

        for chunk_index, (start, end) in enumerate(ranges):
            source_text = text[start:end]
            if not source_text.strip():
                continue
            metadata = {
                "document_version_id": str(version_id),
                "provision_id": str(provision.id),
                "provision_type": provision.provision_type,
                "provision_number": provision.provision_number,
                "citation_label": citation_label,
                "title": provision.title,
                "chapter_number": provision.chapter_number,
                "page_number": provision.page_number,
                "is_omitted": provision.is_omitted,
                "chunk_index": chunk_index,
                "chunk_count": total_chunks,
            }
            chunks.append(LegalChunk(
                document_version_id=version_id,
                provision_id=provision.id,
                chunk_index=chunk_index,
                content=f"{citation_label}: {provision.title}\n{source_text.strip()}",
                source_text=source_text,
                citation_label=citation_label,
                source_spans=_source_spans_for_range(
                    provision.source_spans or [], start, end,
                ),
                metadata_json=metadata,
            ))

    db.add_all(chunks)
    db.flush()
    return len(chunks)
