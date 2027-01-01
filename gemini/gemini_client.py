"""Reusable Google Gemini client built on the official `google-genai` SDK.

Reads configuration exclusively from environment variables (`.env`):
- GEMINI_API_KEY
- GEMINI_MODEL

Never hardcodes API keys or assumes an unverified Gemini model name.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values, load_dotenv

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"
_MANAGED_ENV_KEYS = ("GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODELS")
_DEFAULT_FALLBACK_MODELS: tuple[str, ...] = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
)
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}
_LOADED_ENV_MTIME: Optional[float] = None

try:
    from google import genai
    from google.genai import types as genai_types

    GENAI_SDK_AVAILABLE = True
except ImportError:
    genai = None
    genai_types = None
    GENAI_SDK_AVAILABLE = False

_PLACEHOLDER_KEYS = {"", "your_api_key_here", "replace_me", "api_key_here"}
_PLACEHOLDER_MODELS = {"", "your_available_model_name", "replace_me", "model_name_here"}


@dataclass
class GeminiConfig:
    """Validated Gemini environment configuration."""

    api_key_present: bool
    model_name: Optional[str]
    model_configured: bool
    sdk_available: bool
    is_ready: bool
    status_message: str


@dataclass
class GeminiResponse:
    """Structured outcome returned from a Gemini generation call."""

    success: bool
    text: str = ""
    model: Optional[str] = None
    error: Optional[str] = None
    error_type: Optional[str] = None


@dataclass
class GeminiConnectionStatus:
    """Result of a live Gemini API connectivity and model check."""

    connected: bool
    status_label: str
    model: Optional[str] = None
    message: str = ""
    error_type: Optional[str] = None


def _reload_env(force: bool = False) -> None:
    """Safely load `.env` and refresh Gemini variables when `.env` changes on disk.

    - Initial load preserves explicit shell environment variables (`override=False`).
    - If `.env` is modified (mtime changes) or `force=True`, only `GEMINI_API_KEY` and
      `GEMINI_MODEL` are refreshed from `.env` without logging or exposing secret values.
    """
    global _LOADED_ENV_MTIME

    if not ENV_PATH.is_file():
        if _LOADED_ENV_MTIME is None or force:
            load_dotenv(override=False)
        return

    try:
        current_mtime = ENV_PATH.stat().st_mtime
    except OSError:
        current_mtime = None

    if _LOADED_ENV_MTIME is None and not force:
        load_dotenv(dotenv_path=ENV_PATH, override=False)
        _LOADED_ENV_MTIME = current_mtime
        return

    if force or current_mtime != _LOADED_ENV_MTIME:
        parsed = dotenv_values(ENV_PATH)
        for key in _MANAGED_ENV_KEYS:
            if key in parsed and parsed[key] is not None:
                os.environ[key] = str(parsed[key])
            else:
                os.environ.pop(key, None)
        _LOADED_ENV_MTIME = current_mtime


def get_gemini_config() -> GeminiConfig:
    """Inspect environment variables and return configuration readiness."""
    _reload_env()

    raw_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    raw_model = (os.getenv("GEMINI_MODEL") or "").strip()

    key_present = raw_key.lower() not in _PLACEHOLDER_KEYS
    model_configured = raw_model.lower() not in _PLACEHOLDER_MODELS

    if not GENAI_SDK_AVAILABLE:
        return GeminiConfig(
            api_key_present=key_present,
            model_name=raw_model if model_configured else None,
            model_configured=model_configured,
            sdk_available=False,
            is_ready=False,
            status_message="The AI service is currently unavailable. Please try again later.",
        )

    missing_items: list[str] = []
    if not key_present:
        missing_items.append("GEMINI_API_KEY")
    if not model_configured:
        missing_items.append("GEMINI_MODEL")

    if missing_items:
        logger.info("Gemini not configured; missing: %s", ", ".join(missing_items))
        return GeminiConfig(
            api_key_present=key_present,
            model_name=raw_model if model_configured else None,
            model_configured=model_configured,
            sdk_available=True,
            is_ready=False,
            status_message="The AI guidance service is not currently available. Please try again later.",
        )

    return GeminiConfig(
        api_key_present=True,
        model_name=raw_model,
        model_configured=True,
        sdk_available=True,
        is_ready=True,
        status_message="AI guidance service is ready.",
    )


def is_gemini_configured() -> bool:
    """Return True only when SDK, API key, and model name are all properly set."""
    return get_gemini_config().is_ready


def get_client():
    """Initialize and return a `google.genai.Client` using `GEMINI_API_KEY`."""
    config = get_gemini_config()
    if not config.sdk_available:
        raise RuntimeError("The `google-genai` package is not installed.")
    if not config.api_key_present:
        raise ValueError("`GEMINI_API_KEY` is missing or still set to a placeholder value in `.env`.")

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return genai.Client(api_key=api_key)


def list_available_models(limit: int = 25) -> tuple[bool, list[str], Optional[str]]:
    """Query the Gemini API for model names accessible to the configured API key."""
    config = get_gemini_config()
    if not config.sdk_available:
        return False, [], "The `google-genai` SDK is not installed."
    if not config.api_key_present:
        return False, [], "Set `GEMINI_API_KEY` in `.env` before listing available models."

    try:
        client = get_client()
        names: list[str] = []
        for model in client.models.list():
            name = getattr(model, "name", None)
            if name:
                # Strip the leading 'models/' prefix if present for cleaner display.
                names.append(name.removeprefix("models/"))
            if len(names) >= limit:
                break
        return True, names, None
    except Exception as exc:
        return False, [], _friendly_api_error(exc)


def _redact_secret(text: str) -> str:
    """Remove the configured API key from any exception or diagnostic string."""
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if key and len(key) >= 8 and key in text:
        return text.replace(key, "[REDACTED]")
    return text


def _classify_api_error(exc: Exception) -> tuple[str, str]:
    """Classify and translate Gemini API exceptions into safe user-facing messages."""
    status_code = getattr(exc, "code", None)
    raw_msg = _redact_secret(str(exc))
    lower = raw_msg.lower()
    logger.warning("Gemini API error (code=%s): %s", status_code, raw_msg)

    if (
        status_code == 401
        or "api_key_invalid" in lower
        or "api key not valid" in lower
        or "api_key" in lower
        or "api key" in lower
        or "unauthenticated" in lower
    ):
        return (
            "invalid_api_key",
            "The AI service could not verify access right now. Please try again later.",
        )
    if status_code == 429 or "quota" in lower or "rate limit" in lower or "resource_exhausted" in lower:
        if "per day" in lower or "requests per day" in lower or "daily" in lower:
            return (
                "quota_limit",
                "The AI service has reached its daily usage limit. Please try again later.",
            )
        return (
            "quota_limit",
            "The AI service has reached its temporary usage limit. Please wait a moment and try again.",
        )
    if status_code == 404 or "not found" in lower or "invalid model" in lower or "model_not_found" in lower:
        return (
            "model_error",
            "The AI service is temporarily unavailable. Please try again later.",
        )
    if status_code == 403 or "permission" in lower:
        return (
            "permission_denied",
            "The AI service is currently unavailable. Please try again later.",
        )
    if (
        status_code == 503
        or "503" in lower
        or "unavailable" in lower
        or "high demand" in lower
        or "overloaded" in lower
    ):
        return (
            "service_unavailable",
            "The AI service is temporarily busy due to high demand. Please wait a moment and try again.",
        )
    if (
        "connection" in lower
        or "timeout" in lower
        or "dns" in lower
        or "network" in lower
        or "getaddrinfo" in lower
        or "errno 11001" in lower
        or "name or service not known" in lower
        or "failed to establish" in lower
    ):
        return (
            "network_error",
            "We couldn't reach the AI service right now. Please check your internet connection and try again.",
        )

    return ("api_error", "AI service is temporarily unavailable. Please try again later.")


def _friendly_api_error(exc: Exception) -> str:
    """Translate common Gemini API exceptions into clear user-facing guidance."""
    _, message = _classify_api_error(exc)
    return message


def verify_gemini_connection() -> GeminiConnectionStatus:
    """Run a real lightweight API check validating key access and configured model."""
    config = get_gemini_config()
    if not config.is_ready or not config.model_name:
        return GeminiConnectionStatus(
            connected=False,
            status_label="Setup Needed",
            model=config.model_name,
            message=config.status_message,
            error_type="configuration",
        )

    try:
        client = get_client()
        model_info = client.models.get(model=config.model_name)
        resolved = getattr(model_info, "name", config.model_name).removeprefix("models/")
        return GeminiConnectionStatus(
            connected=True,
            status_label="Connected",
            model=resolved,
            message=f"Live API check passed for model `{resolved}`.",
        )
    except Exception as exc:
        err_type, err_msg = _classify_api_error(exc)
        label_map = {
            "invalid_api_key": "Invalid Key",
            "quota_limit": "Quota Limit",
            "model_error": "Model Error",
            "permission_denied": "Access Denied",
            "service_unavailable": "Temporarily Busy",
            "network_error": "Network Error",
        }
        return GeminiConnectionStatus(
            connected=False,
            status_label=label_map.get(err_type, "API Error"),
            model=config.model_name,
            message=err_msg,
            error_type=err_type,
        )


def _get_candidate_models(primary_model: str, use_fallbacks: bool = True) -> list[str]:
    """Return ordered unique Gemini models: primary first, then healthy fallbacks.

    Models recently hitting quota limits are deprioritized (placed at the end)
    so repeated user clicks don't keep failing on an exhausted model.
    """
    candidates: list[str] = [primary_model]
    if use_fallbacks:
        raw_fallbacks = (os.getenv("GEMINI_FALLBACK_MODELS") or "").strip()
        if raw_fallbacks:
            extra = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]
        else:
            extra = list(_DEFAULT_FALLBACK_MODELS)
        for m in extra:
            if m and m not in candidates:
                candidates.append(m)

    now = time.monotonic()
    healthy = [m for m in candidates if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= now]
    cooling = [m for m in candidates if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) > now]
    return healthy + cooling


def _is_daily_quota_error(exc: Exception) -> bool:
    """Return True when a Gemini exception indicates daily request quota exhaustion."""
    lower = _redact_secret(str(exc)).lower()
    return "per day" in lower or "requests per day" in lower or "daily" in lower


def generate_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    temperature: float = 0.4,
    max_retries: int = 2,
    retry_delay: float = 1.0,
) -> GeminiResponse:
    """Generate text with automatic retry on 503 and fallback rotation on quota/overload errors."""
    config = get_gemini_config()
    if not config.is_ready or not config.model_name:
        return GeminiResponse(
            success=False,
            error=config.status_message,
            error_type="configuration",
        )

    if not prompt or not prompt.strip():
        return GeminiResponse(
            success=False,
            error="Prompt cannot be empty.",
            error_type="validation",
        )

    try:
        client = get_client()
        gen_config = None
        if genai_types is not None:
            kwargs = {"temperature": temperature}
            if system_instruction:
                kwargs["system_instruction"] = system_instruction
            gen_config = genai_types.GenerateContentConfig(**kwargs)
    except Exception as exc:
        err_type, err_msg = _classify_api_error(exc)
        return GeminiResponse(
            success=False,
            model=config.model_name,
            error=err_msg,
            error_type=err_type,
        )

    candidate_models = _get_candidate_models(config.model_name, use_fallbacks=True)
    last_err_type = "api_error"
    last_err_msg = "AI service is temporarily unavailable. Please try again later."
    last_model = config.model_name
    retryable_failover_types = {"quota_limit", "service_unavailable", "model_error"}

    for model_idx, model_name in enumerate(candidate_models):
        last_model = model_name
        # Retry transient 503 on the primary model; fail over quickly on fallback models.
        attempts = max(1, 1 + max_retries) if model_idx == 0 else 1

        for attempt in range(attempts):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=gen_config,
                )
                text = getattr(response, "text", None) or ""
                if not text.strip():
                    return GeminiResponse(
                        success=False,
                        model=model_name,
                        error="The AI service returned an empty response. Please try again.",
                        error_type="empty_response",
                    )

                # Clear any stale cooldown on success.
                _MODEL_COOLDOWN_UNTIL.pop(model_name, None)
                if model_idx > 0:
                    logger.info("Gemini request succeeded via fallback model '%s'.", model_name)
                return GeminiResponse(
                    success=True,
                    text=text.strip(),
                    model=model_name,
                )
            except Exception as exc:
                err_type, err_msg = _classify_api_error(exc)
                last_err_type, last_err_msg = err_type, err_msg

                if err_type == "quota_limit":
                    cooldown_secs = 3600.0 if _is_daily_quota_error(exc) else 60.0
                    _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + cooldown_secs
                    logger.warning(
                        "Gemini model '%s' hit quota limit; cooling down for %.0fs and trying fallback.",
                        model_name,
                        cooldown_secs,
                    )
                    break

                if err_type == "service_unavailable" and attempt < attempts - 1:
                    time.sleep(retry_delay * (2 ** attempt))
                    continue

                if err_type in retryable_failover_types:
                    logger.warning(
                        "Gemini model '%s' failed (%s); trying next fallback model if available.",
                        model_name,
                        err_type,
                    )
                    break

                # Non-retryable errors (e.g., invalid API key, permission denied) stop immediately.
                return GeminiResponse(
                    success=False,
                    model=model_name,
                    error=last_err_msg,
                    error_type=last_err_type,
                )

    return GeminiResponse(
        success=False,
        model=last_model,
        error=last_err_msg,
        error_type=last_err_type,
    )

