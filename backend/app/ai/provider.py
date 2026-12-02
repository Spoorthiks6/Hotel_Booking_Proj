from __future__ import absolute_import

import hashlib
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

PROMPT_DIR = Path(__file__).resolve().parents[3] / "ai" / "prompts"
PACKAGE_PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
_cache: dict[str, tuple[float, str]] = {}
_cache_lock = threading.Lock()
_rate_lock = threading.Lock()
_requests: dict[str, deque[float]] = defaultdict(deque)


def load_prompt(name: str) -> str:
    path = PROMPT_DIR / name
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    packaged = PACKAGE_PROMPT_DIR / name
    if packaged.is_file():
        return packaged.read_text(encoding="utf-8").strip()
    raise RuntimeError(f"Prompt file is missing: {name}")


def _cache_key(system_prompt: str, user_prompt: str) -> str:
    payload = f"{system_prompt}\n\n{user_prompt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def allow_request(subject: str) -> bool:
    now = time.monotonic()
    cutoff = now - 60
    with _rate_lock:
        bucket = _requests[subject]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= settings.ai_rate_limit_per_minute:
            return False
        bucket.append(now)
        return True


def get_cached_answer(system_prompt: str, user_prompt: str) -> str | None:
    key = _cache_key(system_prompt, user_prompt)
    with _cache_lock:
        item = _cache.get(key)
        if item is None:
            return None
        expires_at, answer = item
        if expires_at < time.monotonic():
            _cache.pop(key, None)
            return None
        return answer


def cache_answer(system_prompt: str, user_prompt: str, answer: str) -> None:
    key = _cache_key(system_prompt, user_prompt)
    with _cache_lock:
        _cache[key] = (
            time.monotonic() + settings.ai_cache_ttl_seconds,
            answer,
        )


def generate_text(system_prompt: str, user_prompt: str) -> str:
    cached = get_cached_answer(system_prompt, user_prompt)
    if cached is not None:
        return cached
    if not settings.ai_api_key:
        return (
            "AI generation is unavailable because no API key is configured. "
            "Please configure AI_API_KEY and try again."
        )
    if settings.ai_provider != "openai":
        return (
            "AI generation is unavailable because the configured provider is not "
            "supported by this deployment."
        )

    payload: dict[str, Any] = {
        "model": settings.ai_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    try:
        response = httpx.post(
            settings.ai_api_url,
            headers={
                "Authorization": f"Bearer {settings.ai_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=settings.ai_timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        answer = body["choices"][0]["message"]["content"].strip()
        if not answer:
            raise ValueError("AI provider returned an empty answer")
        cache_answer(system_prompt, user_prompt, answer)
        return answer
    except (httpx.HTTPError, httpx.TimeoutException, KeyError, TypeError, ValueError):
        return (
            "AI generation is temporarily unavailable due to a provider or network "
            "error. No unverified result is shown; please try again shortly."
        )
