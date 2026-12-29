"""Small OpenAI-compatible chat client for configured local or hosted models."""
import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.services.model_settings import get_model_settings


class AnswerModelNotConfigured(RuntimeError):
    pass


class AnswerProviderError(RuntimeError):
    pass


def _provider_error_detail(response: httpx.Response) -> str:
    """Return a short provider error without exposing request headers or secrets."""
    try:
        body = response.json()
    except ValueError:
        body = None

    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict):
            message = error.get("message")
            code = error.get("code") or error.get("type")
            if isinstance(message, str) and message.strip():
                detail = message.strip()
                if isinstance(code, str) and code and code not in detail:
                    detail = f"{detail} ({code})"
                return detail[:500]

    return response.text.strip()[:500] or "The provider returned an empty error response."


def _chat_completions_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


def _extract_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AnswerProviderError("The configured model returned invalid JSON.") from exc
    if not isinstance(parsed, dict):
        raise AnswerProviderError("The configured model response must be a JSON object.")
    return parsed


def request_grounded_completion(
    *,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> dict[str, Any]:
    runtime = get_model_settings()
    base_url = runtime["base_url"]
    model = runtime["model"]
    if not base_url or not model:
        raise AnswerModelNotConfigured(
            "Set LLM_BASE_URL and LLM_MODEL in backend/.env to enable grounded answers."
        )

    headers = {"Content-Type": "application/json"}
    if settings.LLM_API_KEY is not None:
        headers["Authorization"] = (
            f"Bearer {settings.LLM_API_KEY.get_secret_value()}"
        )

    request_body = {
        "model": model,
        "max_completion_tokens": 900,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                # Retrieval payloads contain UUID primary keys. Convert UUIDs
                # to their canonical strings before sending them to the model.
                "content": json.dumps(user_payload, ensure_ascii=False, default=str),
            },
        ],
    }
    try:
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = client.post(
                _chat_completions_url(base_url),
                headers=headers,
                json=request_body,
            )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict)
            )
        if not isinstance(content, str):
            raise AnswerProviderError("The configured model returned no text content.")
        return _extract_json_object(content)
    except AnswerProviderError:
        raise
    except httpx.HTTPStatusError as exc:
        detail = _provider_error_detail(exc.response)
        raise AnswerProviderError(
            f"Answer provider returned HTTP {exc.response.status_code}: {detail}"
        ) from exc
    except httpx.TimeoutException as exc:
        raise AnswerProviderError(
            f"The answer provider request timed out after "
            f"{settings.LLM_TIMEOUT_SECONDS:g} seconds."
        ) from exc
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise AnswerProviderError(
            f"The configured answer model could not complete the request "
            f"({type(exc).__name__})."
        ) from exc
