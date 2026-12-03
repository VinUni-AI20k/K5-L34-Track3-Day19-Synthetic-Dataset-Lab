"""OpenRouter LLM client for quadratic equation dataset generation."""

from __future__ import annotations

import os
from pathlib import Path

import requests
from dotenv import load_dotenv

_SOLUTION_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SOLUTION_DIR.parent

# Load solution/.env first, then repo root .env without overriding shell env vars.
load_dotenv(_SOLUTION_DIR / ".env", override=False)
load_dotenv(_REPO_ROOT / ".env", override=False)

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = os.getenv("OPENROUTER_MODEL") or "liquid/lfm-3-1.7b:free"

_TARGET_HINTS = {
    "hai_nghiem": 'Hãy sinh một phương trình MỚI thuộc loại "hai_nghiem" (delta > 0, x1 < x2). Chỉ trả về đúng 1 JSON object.',
    "nghiem_kep": 'Hãy sinh một phương trình MỚI thuộc loại "nghiem_kep" (delta == 0, x1 == x2). Chỉ trả về đúng 1 JSON object.',
    "vo_nghiem": 'Hãy sinh một phương trình MỚI thuộc loại "vo_nghiem" (delta < 0, x1 = null, x2 = null). Chỉ trả về đúng 1 JSON object.',
}


class ModelError(RuntimeError):
    """Raised when calling the LLM provider fails or returns an invalid payload."""


def generate(
    instructions: str,
    target_type: str | None = None,
    *,
    question: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 2048,
    reasoning_effort: str | None = None,
    timeout: int = 60,
) -> str:
    """Call OpenRouter chat completions and return the raw text response verbatim."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise ModelError("Missing OPENROUTER_API_KEY in environment or .env")

    selected_model = (model or DEFAULT_MODEL).strip()
    if not selected_model:
        raise ModelError("Missing OpenRouter model identifier")

    if question is not None:
        user_msg = (
            f"{question}\n"
            "Chỉ trả về đúng 1 đối tượng JSON theo quy định, không thêm Markdown hay giải thích."
        )
    elif target_type is None:
        user_msg = "Hãy sinh một mẫu phương trình bậc hai MỚI đúng định dạng JSON. Chỉ trả về đúng 1 JSON object."
    elif target_type in _TARGET_HINTS:
        user_msg = _TARGET_HINTS[target_type]
    else:
        raise ValueError(f"Unsupported target_type: {target_type!r}")

    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": user_msg},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if reasoning_effort == "none":
        payload["reasoning"] = {"enabled": False}
    elif reasoning_effort in ("minimal", "low", "medium", "high"):
        payload["reasoning"] = {"effort": reasoning_effort}
    elif reasoning_effort is not None:
        raise ValueError(f"Unsupported reasoning_effort: {reasoning_effort!r}")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Connection": "close",
    }

    try:
        resp = requests.post(
            OPENROUTER_CHAT_URL,
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise ModelError(f"Request error: {type(exc).__name__}: {exc}") from exc

    if resp.status_code != 200:
        detail = _extract_error_detail(resp)
        raise ModelError(f"HTTP {resp.status_code}: {detail}")

    try:
        body = resp.json()
        choice = body["choices"][0]
        content = choice["message"]["content"]
        finish_reason = choice.get("finish_reason")
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ModelError(f"Unexpected response structure: {type(exc).__name__}") from exc

    if not isinstance(content, str):
        raise ModelError(f"Model returned non-string content (finish_reason={finish_reason})")

    return content


def _extract_error_detail(resp: requests.Response) -> str:
    """Extract a short, safe error message without exposing request headers/keys."""
    try:
        data = resp.json()
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            msg = data["error"].get("message")
            if isinstance(msg, str) and msg.strip():
                return msg.strip()[:300]
    except ValueError:
        pass
    return (resp.text or resp.reason or "Unknown error").strip()[:300]
