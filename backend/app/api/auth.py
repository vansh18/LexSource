import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.models.user import User
from app.models.research_thread import ResearchThread
from app.models.research_query import ResearchQuery
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services.auth import create_access_token, get_current_user, hash_password, verify_password


router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserResponse(id=user.id, email=user.email, is_admin=user.is_admin, created_at=user.created_at),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = str(request.email).strip().lower()
    if not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    is_first_user = db.query(User.id).limit(1).first() is None
    user = User(email=email, password_hash=hash_password(request.password), is_admin=is_first_user)
    db.add(user)
    try:
        db.flush()
        if is_first_user:
            db.query(ResearchThread).filter(ResearchThread.user_id.is_(None)).update(
                {ResearchThread.user_id: user.id}, synchronize_session=False,
            )
            db.query(ResearchQuery).filter(ResearchQuery.user_id.is_(None)).update(
                {ResearchQuery.user_id: user.id}, synchronize_session=False,
            )
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not create this account.")
    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = str(request.email).strip().lower()
    if not EMAIL_PATTERN.fullmatch(email):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if user is None or not user.is_active or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    return _token_response(user)


@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, is_admin=user.is_admin, created_at=user.created_at)
import re

