import re
from typing import Any

PII_PATTERNS = (
    re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b(?:\+?\d[\d\s().-]{7,}\d)\b"),
)


def redact_pii_text(value: str) -> str:
    redacted = value
    for pattern in PII_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    return redacted


def sanitize_untrusted_text(value: str, max_chars: int = 4000) -> str:
    value = redact_pii_text(value.strip())
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    if len(value) > max_chars:
        value = value[:max_chars] + "..."
    return value


def strip_guest_identity(document: dict[str, Any]) -> dict[str, Any]:
    result = dict(document)
    result.pop("customer", None)
    result.pop("name", None)
    result.pop("email", None)
    result.pop("phone", None)
    result.pop("password", None)
    result.pop("passwordHash", None)
    return result
