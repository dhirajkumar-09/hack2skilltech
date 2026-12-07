"""Server-side Google Gemini AI integration with secure env loading and deterministic fallback."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import httpx


ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_MODEL = "gemini-2.5-flash"
# Cache permanent 401/403 rejections briefly per key so chat replies remain instant
_AUTH_FAILURE_CACHE: dict[str, tuple[float, str]] = {}


def load_local_env(env_path: Path = ENV_PATH) -> None:
    """Load key=value pairs from backend/.env into os.environ if not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def mask_api_key(key: str) -> str:
    """Return a non-sensitive masked preview of an API key."""
    if not key:
        return ""
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:7]}...{key[-4:]}"


def get_gemini_config() -> tuple[str, str]:
    load_local_env()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    return key, model


def save_gemini_key(api_key: str, model: str | None = None, env_path: Path = ENV_PATH) -> dict[str, Any]:
    """Persist a new API key to local gitignored backend/.env and test connectivity."""
    clean_key = api_key.strip().replace("\r", "").replace("\n", "")
    clean_model = (model or os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL).strip()
    os.environ["GEMINI_API_KEY"] = clean_key
    os.environ["GEMINI_MODEL"] = clean_model
    _AUTH_FAILURE_CACHE.pop(clean_key, None)
    env_path.write_text(
        f"GEMINI_API_KEY={clean_key}\nGEMINI_MODEL={clean_model}\n",
        encoding="utf-8",
    )
    return test_gemini_connection()


def _detect_provider(key: str, requested_model: str | None = None) -> tuple[str, str]:
    """Detect LLM provider from key prefix and select a sensible default model."""
    k = key.strip()
    if k.startswith("gsk_"):
        model = requested_model if requested_model and not requested_model.startswith("gemini") else "llama-3.3-70b-versatile"
        return "groq", model
    if k.startswith("sk-or-"):
        model = requested_model if requested_model and not requested_model.startswith("gemini") else "google/gemini-2.0-flash-001"
        return "openrouter", model
    if k.startswith("sk-"):
        model = requested_model if requested_model and not requested_model.startswith("gemini") else "gpt-4o-mini"
        return "openai", model
    model = requested_model or DEFAULT_MODEL
    return "gemini", model


def _call_provider(key: str, model: str, system_prompt: str | None, user_prompt: str, max_tokens: int = 420) -> tuple[int, str | None, str]:
    """Call Gemini, Groq, OpenAI, or OpenRouter uniformly. Returns (status_code, text_or_none, error_message)."""
    provider, resolved_model = _detect_provider(key, model)
    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{resolved_model}:generateContent"
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens},
        }
        if system_prompt:
            payload["system_instruction"] = {"parts": [{"text": system_prompt}]}
        res = httpx.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"}, json=payload, timeout=10.0)
        if res.status_code == 200:
            data = res.json()
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                return 200, text or None, ""
        err_msg = f"HTTP {res.status_code}"
        try:
            err_msg = res.json().get("error", {}).get("message", err_msg)
        except Exception:
            pass
        return res.status_code, None, err_msg

    # OpenAI-compatible chat completions (Groq / OpenAI / OpenRouter)
    endpoints = {
        "groq": "https://api.groq.com/openai/v1/chat/completions",
        "openai": "https://api.openai.com/v1/chat/completions",
        "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    }
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})
    res = httpx.post(
        endpoints[provider],
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": resolved_model, "messages": messages, "temperature": 0.2, "max_tokens": max_tokens},
        timeout=10.0,
    )
    if res.status_code == 200:
        data = res.json()
        choices = data.get("choices", [])
        if choices:
            text = (choices[0].get("message", {}).get("content") or "").strip()
            return 200, text or None, ""
    err_msg = f"HTTP {res.status_code}"
    try:
        err_msg = res.json().get("error", {}).get("message", err_msg)
    except Exception:
        pass
    return res.status_code, None, err_msg


def test_gemini_connection() -> dict[str, Any]:
    """Verify whether the configured AI API key can complete a minimal request."""
    key, model = get_gemini_config()
    if key:
        _AUTH_FAILURE_CACHE.pop(key, None)
    if not key or key == "your_gemini_api_key_here":
        return {
            "configured": False,
            "connected": False,
            "mode": "local_engine",
            "model": model,
            "masked_key": "",
            "status_code": None,
            "message": "No LLM API key configured; running deterministic local AI engine.",
        }

    provider, resolved_model = _detect_provider(key, model)
    try:
        status_code, _, err_msg = _call_provider(key, resolved_model, None, "Reply with OK", max_tokens=20)
        if status_code == 200:
            return {
                "configured": True,
                "connected": True,
                "mode": "gemini_live",
                "model": f"{provider}:{resolved_model}",
                "masked_key": mask_api_key(key),
                "status_code": 200,
                "message": f"Connected to {provider.title()} ({resolved_model}).",
            }
        return {
            "configured": True,
            "connected": False,
            "mode": "local_fallback",
            "model": resolved_model,
            "masked_key": mask_api_key(key),
            "status_code": status_code,
            "message": f"{provider.title()} key rejected ({err_msg}). Using deterministic local AI fallback.",
        }
    except Exception as exc:
        return {
            "configured": True,
            "connected": False,
            "mode": "local_fallback",
            "model": resolved_model,
            "masked_key": mask_api_key(key),
            "status_code": None,
            "message": f"{provider.title()} unreachable ({type(exc).__name__}). Using deterministic local AI fallback.",
        }


def query_gemini_with_context(question: str, network_context: str) -> tuple[str | None, dict[str, Any]]:
    """Query configured LLM grounded in live supply-chain telemetry. Returns (text_or_none, status_meta)."""
    key, model = get_gemini_config()
    if not key or key == "your_gemini_api_key_here":
        return None, {"engine_source": "local_engine", "model": model, "fallback_reason": "not_configured"}

    provider, resolved_model = _detect_provider(key, model)
    cached = _AUTH_FAILURE_CACHE.get(key)
    if cached and (time.monotonic() - cached[0]) < 120.0:
        return None, {"engine_source": "local_fallback", "model": resolved_model, "fallback_reason": cached[1]}

    system_prompt = (
        "You are Project MedSupply AI Copilot, a healthcare supply-chain intelligence assistant. "
        "Answer concisely using ONLY the live telemetry provided below. Highlight root causes, affected facilities, "
        "exact unit counts, expiry risks, and concrete transfer or procurement actions. Never invent numbers.\n\n"
        f"LIVE TELEMETRY:\n{network_context}"
    )

    try:
        status_code, text, err_msg = _call_provider(key, resolved_model, system_prompt, question, max_tokens=420)
        if status_code == 200 and text:
            return text, {"engine_source": "gemini_live", "model": f"{provider}:{resolved_model}"}
        if status_code in (401, 403):
            _AUTH_FAILURE_CACHE[key] = (time.monotonic(), err_msg)
        return None, {"engine_source": "local_fallback", "model": resolved_model, "fallback_reason": err_msg}
    except Exception as exc:
        return None, {"engine_source": "local_fallback", "model": resolved_model, "fallback_reason": type(exc).__name__}
