from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.search import SearchRequest, SearchResponse
from app.models.user import User
from app.services.auth import get_current_user
from app.services.retrieval.hybrid_search import hybrid_search


router = APIRouter(prefix="/api/v1/search", tags=["Search"])


@router.post("", response_model=SearchResponse)
def search_legal_corpus(
    request: SearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SearchResponse:
    query = request.query.strip()
    if len(query) < 2:
        raise HTTPException(status_code=422, detail="Query must contain at least 2 characters.")
    return hybrid_search(
        db,
        query,
        limit=request.limit,
        document_type=request.document_type,
        user_id=user.id,
    )
