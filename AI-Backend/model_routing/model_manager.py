import os
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
from google.genai.errors import ServerError
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import (
    _FIXED_SAMPLING_AND_NO_PREFILL_MODELS,
    GoogleAPIError,
)

from model_routing.model_config import FALLBACK_MODELS, MODEL_CONFIG

# Load .env from workspace root or AI-Backend directory.
load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")

LEGACY_MODEL_ALIASES = {
    "qwen2.5:3b": "general_model",
    "qwen2.5vl:3b": "vision_model",
}

PLACEHOLDER_KEYS = {"your_gemini_api_key_here", "YOUR_GEMINI_API_KEY"}


def resolve_api_key() -> str:
    """Return the Google Gemini API key from .env or environment variables."""
    api_key = (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key and api_key not in PLACEHOLDER_KEYS:
        return api_key

    raise ValueError(
        "Gemini API key is not configured. Set GOOGLE_API_KEY in the .env file "
        "at the project root (https://aistudio.google.com/apikey)."
    )


def _resolve_model_id(model_name: str) -> str:
    """Resolve a role name or legacy tag to a Gemini model ID."""
    if model_name in LEGACY_MODEL_ALIASES:
        model_name = LEGACY_MODEL_ALIASES[model_name]
    return MODEL_CONFIG.get(model_name, model_name)


def _build_chat_model(
    model_id: str,
    api_key: str,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
    thinking_level: str | None = "low",
    timeout: int = 30,
    max_retries: int = 2,
) -> ChatGoogleGenerativeAI:
    """Instantiate a single ChatGoogleGenerativeAI instance."""
    kwargs = {
        "model": model_id,
        "google_api_key": api_key,
        "timeout": timeout,
        "max_retries": max_retries,
    }
    if temperature is not None and model_id not in _FIXED_SAMPLING_AND_NO_PREFILL_MODELS:
        kwargs["temperature"] = temperature
    if thinking_level is not None and model_id.startswith(("gemini-3", "gemini-4")):
        kwargs["thinking_level"] = thinking_level
    if max_output_tokens is not None:
        kwargs["max_output_tokens"] = max_output_tokens

    return ChatGoogleGenerativeAI(**kwargs)


def get_model(
    model_name: str,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
    thinking_level: str | None = "low",
    timeout: int = 30,
    max_retries: int = 2,
):
    """Create a Google Gemini chat model with automatic fallback for transient API errors."""
    api_key = resolve_api_key()
    model_id = _resolve_model_id(model_name)

    primary = _build_chat_model(
        model_id=model_id,
        api_key=api_key,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        thinking_level=thinking_level,
        timeout=timeout,
        max_retries=max_retries,
    )

    fallback_id = FALLBACK_MODELS.get(model_id)
    if not fallback_id:
        return primary

    fallback = _build_chat_model(
        model_id=fallback_id,
        api_key=api_key,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        thinking_level=thinking_level,
        timeout=timeout,
        max_retries=max_retries,
    )
    return primary.with_fallbacks(
        [fallback],
        exceptions_to_handle=(GoogleAPIError, ServerError, TimeoutError, ConnectionError),
    )
