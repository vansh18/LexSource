"""Local embedding generation for legal retrieval chunks."""
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import os
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.legal_provision import LegalChunk

# The default model is public. Hugging Face otherwise tries to attach a cached
# user token to public requests, which can emit warnings for expired logins.
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str) -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Local embedding dependencies are missing. Install backend requirements."
        ) from exc

    # The configured default is a public model. Avoid sending an unrelated
    # cached Hugging Face login token, which may be expired or revoked.
    return SentenceTransformer(model_name, device=device, token=False)


def get_embedding_model() -> Any:
    """Return the configured, process-cached local embedding model."""
    return _load_model(settings.EMBEDDING_MODEL, settings.EMBEDDING_DEVICE)


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _validate_model_input(model: Any, passages: list[str]) -> None:
    tokenizer = model.tokenizer
    max_length = int(model.max_seq_length)
    for index, passage in enumerate(passages):
        token_ids = tokenizer(
            passage,
            add_special_tokens=True,
            truncation=False,
        )["input_ids"]
        if len(token_ids) > max_length:
            raise ValueError(
                f"Chunk at batch position {index} is {len(token_ids)} tokens, "
                f"over the model limit of {max_length}. Rebuild chunks with a "
                "smaller chunk size before embedding."
            )


def generate_embeddings_for_version(
    db: Session,
    version_id: UUID,
    *,
    force: bool = False,
) -> dict[str, int | str]:
    """Generate and store normalized passage vectors for one version.

    Text is prefixed with ``passage:`` as required by the configured E5 model.
    Embeddings are stored as JSON arrays so a vector extension is not required.
    """
    model_name = settings.EMBEDDING_MODEL
    chunks = (
        db.query(LegalChunk)
        .filter(LegalChunk.document_version_id == version_id)
        .order_by(LegalChunk.provision_id, LegalChunk.chunk_index)
        .all()
    )
    if not chunks:
        return {"model": model_name, "dimensions": 0, "embedded_count": 0}

    pending = [
        chunk for chunk in chunks
        if force
        or chunk.embedding is None
        or chunk.embedding_model != model_name
        or chunk.embedding_text_hash != _text_hash(chunk.content)
    ]
    if not pending:
        dimensions = int(chunks[0].embedding_dimensions or 0)
        return {"model": model_name, "dimensions": dimensions, "embedded_count": 0}

    if settings.EMBEDDING_BATCH_SIZE < 1:
        raise ValueError("EMBEDDING_BATCH_SIZE must be at least 1")

    model = get_embedding_model()
    passages = [f"passage: {chunk.content}" for chunk in pending]
    _validate_model_input(model, passages)

    vectors = model.encode(
        passages,
        batch_size=settings.EMBEDDING_BATCH_SIZE,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    get_dimension = getattr(
        model,
        "get_embedding_dimension",
        model.get_sentence_embedding_dimension,
    )
    dimensions = int(get_dimension())
    if len(vectors) != len(pending):
        raise RuntimeError("Embedding model returned an unexpected number of vectors")

    embedded_at = datetime.now(timezone.utc)
    for chunk, vector in zip(pending, vectors, strict=True):
        values = [float(value) for value in vector.tolist()]
        if len(values) != dimensions:
            raise RuntimeError("Embedding model returned an unexpected vector size")
        chunk.embedding = values
        chunk.embedding_model = model_name
        chunk.embedding_dimensions = dimensions
        chunk.embedding_text_hash = _text_hash(chunk.content)
        chunk.embedded_at = embedded_at

    db.flush()
    return {
        "model": model_name,
        "dimensions": dimensions,
        "embedded_count": len(pending),
    }


def embed_query(text: str) -> list[float]:
    """Encode a search query with the matching E5 query prefix."""
    return embed_queries([text])[0]


def embed_queries(texts: list[str]) -> list[list[float]]:
    """Batch-encode multiple search queries with the E5 query prefix."""
    queries = [text.strip() for text in texts]
    if not queries or any(not query for query in queries):
        raise ValueError("Query texts must not be empty")
    model = get_embedding_model()
    prefixed_queries = [f"query: {query}" for query in queries]
    _validate_model_input(model, prefixed_queries)
    vectors = model.encode(
        prefixed_queries,
        batch_size=settings.EMBEDDING_BATCH_SIZE,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    if len(vectors) != len(queries):
        raise RuntimeError("Embedding model returned an unexpected number of query vectors")
    return [[float(value) for value in vector.tolist()] for vector in vectors]
