"""Reusable Google Gemini client built on the official `google-genai` SDK.

Reads configuration exclusively from environment variables (`.env`):
- GEMINI_API_KEY
- GEMINI_MODEL

Never hardcodes API keys or assumes an unverified Gemini model name.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"
_MANAGED_ENV_KEYS = ("GEMINI_API_KEY", "GEMINI_MODEL")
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
            status_message="The `google-genai` SDK is not installed in the active environment.",
        )

    missing_items: list[str] = []
    if not key_present:
        missing_items.append("GEMINI_API_KEY")
    if not model_configured:
        missing_items.append("GEMINI_MODEL")

    if missing_items:
        return GeminiConfig(
            api_key_present=key_present,
            model_name=raw_model if model_configured else None,
            model_configured=model_configured,
            sdk_available=True,
            is_ready=False,
            status_message=(
                f"Gemini is not configured yet (missing: {', '.join(missing_items)}). "
                "Copy `.env.example` to `.env` and add your API key and an available model name."
            ),
        )

    return GeminiConfig(
        api_key_present=True,
        model_name=raw_model,
        model_configured=True,
        sdk_available=True,
        is_ready=True,
        status_message=f"Gemini configured with model `{raw_model}`.",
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
            "Authentication failed. Please check that `GEMINI_API_KEY` in your `.env` file "
            "is valid and active.",
        )
    if status_code == 429 or "quota" in lower or "rate limit" in lower or "resource_exhausted" in lower:
        return (
            "quota_limit",
            "Gemini API quota or rate limit exceeded. Wait briefly and try again, or check your "
            "API usage limits.",
        )
    if status_code == 404 or "not found" in lower or "invalid model" in lower or "model_not_found" in lower:
        return (
            "model_error",
            "The configured `GEMINI_MODEL` was not found or is not available to your API key. "
            "Check available models for your key and update `GEMINI_MODEL` in `.env`.",
        )
    if status_code == 403 or "permission" in lower:
        return (
            "permission_denied",
            "Permission denied by the Gemini API. Verify that your API key has access to the "
            "configured model.",
        )
    if "connection" in lower or "timeout" in lower or "dns" in lower or "network" in lower:
        return (
            "network_error",
            "Could not reach the Gemini API. Check your internet connection and try again.",
        )

    return ("api_error", f"Gemini API request failed: {raw_msg}")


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
            "network_error": "Network Error",
        }
        return GeminiConnectionStatus(
            connected=False,
            status_label=label_map.get(err_type, "API Error"),
            model=config.model_name,
            message=err_msg,
            error_type=err_type,
        )


def generate_text(
    prompt: str,
    system_instruction: Optional[str] = None,
    temperature: float = 0.4,
) -> GeminiResponse:
    """Generate text using the configured Gemini model with clean error handling."""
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

        response = client.models.generate_content(
            model=config.model_name,
            contents=prompt,
            config=gen_config,
        )
        text = getattr(response, "text", None) or ""
        if not text.strip():
            return GeminiResponse(
                success=False,
                model=config.model_name,
                error="Gemini returned an empty response. Please try refining your prompt.",
                error_type="empty_response",
            )

        return GeminiResponse(
            success=True,
            text=text.strip(),
            model=config.model_name,
        )
    except Exception as exc:
        err_type, err_msg = _classify_api_error(exc)
        return GeminiResponse(
            success=False,
            model=config.model_name,
            error=err_msg,
            error_type=err_type,
        )

