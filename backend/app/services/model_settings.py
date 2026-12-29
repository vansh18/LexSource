"""Runtime model endpoint settings persisted outside the source tree."""
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from app.core.config import settings


def settings_path() -> Path:
    configured = os.environ.get("MODEL_SETTINGS_FILE")
    return Path(configured) if configured else settings.UPLOAD_DIR.parent / "model_settings.json"


def get_model_settings() -> dict[str, str | bool | None]:
    base_url = settings.LLM_BASE_URL
    model = settings.LLM_MODEL
    path = settings_path()
    if path.is_file():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            base_url = saved.get("base_url") or base_url
            model = saved.get("model") or model
        except (OSError, ValueError, AttributeError):
            pass
    return {
        "base_url": base_url,
        "model": model,
        "api_key_configured": settings.LLM_API_KEY is not None,
    }


def save_model_settings(base_url: str, model: str) -> dict[str, str | bool | None]:
    base_url = base_url.strip().rstrip("/")
    model = model.strip()
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Enter an HTTP or HTTPS endpoint URL without embedded credentials.")
    if len(base_url) > 500 or not model or len(model) > 255:
        raise ValueError("Endpoint must be at most 500 characters and model name 1–255 characters.")
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps({"base_url": base_url, "model": model}, indent=2), encoding="utf-8")
    temp.replace(path)
    return get_model_settings()
