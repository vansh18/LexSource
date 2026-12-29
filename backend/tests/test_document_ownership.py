from uuid import uuid4

from sqlalchemy import create_mock_engine
from sqlalchemy.orm import Session

from app.models.document import LegalDocument
from app.services.retrieval.hybrid_search import _apply_visibility


def _sql_for_visibility(user_id, *, official_only=False):
    engine = create_mock_engine("postgresql+psycopg://", lambda *_args, **_kwargs: None)
    with Session(bind=engine) as db:
        query = _apply_visibility(db.query(LegalDocument), user_id, official_only)
        return str(query.statement.compile(
            dialect=engine.dialect,
            compile_kwargs={"literal_binds": True},
        ))


def test_private_corpus_query_includes_official_and_only_current_users_documents():
    user_id, other_user_id = uuid4(), uuid4()

    sql = _sql_for_visibility(user_id)

    assert "collection_type = 'OFFICIAL'" in sql
    assert f"owner_user_id = '{user_id}'" in sql
    assert str(other_user_id) not in sql


def test_official_only_search_excludes_all_user_owned_documents():
    sql = _sql_for_visibility(uuid4(), official_only=True)

    assert "collection_type = 'OFFICIAL'" in sql
    assert "OR legal_documents.owner_user_id" not in sql
