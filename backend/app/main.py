import logging
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.database.session import engine
from app.database.session import SessionLocal
from app.models.usage_log import UsageLog
from app.models.user import User
from app.services.auth import decode_access_token
from app.services.model_settings import get_model_settings

from app.api.documents import router as documents_router
from app.api.extraction import router as extraction_router
from app.api.search import router as search_router
from app.api.answers import router as answers_router
from app.api.research_threads import router as research_threads_router
from app.api.library import router as library_router
from app.api.auth import router as auth_router
from app.api.evaluation import router as evaluation_router
from app.api.settings import router as settings_router
from app.api.usage import router as usage_router


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Cited legal research assistant for Indian "
        "IT and data protection law."
    )
)

app.include_router(documents_router)
app.include_router(extraction_router)
app.include_router(search_router)
app.include_router(answers_router)
app.include_router(research_threads_router)
app.include_router(library_router)
app.include_router(auth_router)
app.include_router(evaluation_router)
app.include_router(settings_router)
app.include_router(usage_router)

logger = logging.getLogger(__name__)


@app.middleware("http")
async def authenticate_and_log_api_usage(request, call_next):
    path = request.url.path
    is_api = path.startswith("/api/v1/")
    is_public_auth = path in {"/api/v1/auth/register", "/api/v1/auth/login"}
    user = None
    if is_api and not is_public_auth and request.method != "OPTIONS":
        authorization = request.headers.get("authorization", "")
        if not authorization.lower().startswith("bearer "):
            return JSONResponse({"detail": "Sign in to continue."}, status_code=401)
        try:
            user_id = decode_access_token(authorization[7:].strip())
            with SessionLocal() as auth_db:
                user = auth_db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
                if user is not None:
                    request.state.user = user
                    request.state.auth_user_id = user.id
        except Exception:
            user = None
        if user is None:
            return JSONResponse({"detail": "Session is invalid or expired."}, status_code=401)

    started = time.perf_counter()
    response = None
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        if is_api and not is_public_auth and request.method != "OPTIONS" and user is not None:
            try:
                runtime = get_model_settings()
                with SessionLocal() as usage_db:
                    usage_db.add(UsageLog(
                        user_id=user.id,
                        method=request.method,
                        endpoint=path[:255],
                        status_code=status_code,
                        latency_ms=max(0, round((time.perf_counter() - started) * 1000)),
                        model=runtime.get("model"),
                        succeeded=status_code < 400,
                    ))
                    usage_db.commit()
            except Exception:
                logger.exception("Could not save API usage log")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to LexSource AI",
        "version": settings.APP_VERSION
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME
    }


@app.get("/health/db")
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        return {
            "status": "unhealthy",
            "database": "disconnected"
        }
