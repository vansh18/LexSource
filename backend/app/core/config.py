from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

class Settings(BaseSettings):
    APP_NAME: str = "LexSource AI"
    APP_VERSION: str = "0.1.2"

    DATABASE_URL: str

    FRONTEND_URL: str = "http://localhost:5173"

    UPLOAD_DIR: Path = Path(__file__).resolve().parents[3] / "data" / "uploads"

    MAX_UPLOAD_SIZE: int = 25 * 1024 * 1024

    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"
    EMBEDDING_DEVICE: str = "cpu"
    EMBEDDING_BATCH_SIZE: int = 16

    LLM_BASE_URL: str | None = None
    LLM_MODEL: str | None = None
    LLM_API_KEY: SecretStr | None = None
    LLM_TIMEOUT_SECONDS: float = 60.0
    AUTH_SECRET: SecretStr = SecretStr("lexsource-local-development-secret-change-me")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
