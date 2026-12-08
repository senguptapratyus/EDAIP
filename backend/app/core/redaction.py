"""Remove secrets from text and structured data before it reaches logs or the audit log.

Two layers: key-based (any mapping key that looks like a credential is masked whatever its
value) and pattern-based (connection strings, bearer tokens and common API-key shapes inside
free text).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

MASK = "***"

_SECRET_KEY_RE = re.compile(
    r"(pass(word|wd)?|secret|token|api[_-]?key|credential|private[_-]?key|authorization|dsn|connection[_-]?string)",
    re.IGNORECASE,
)

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # scheme://user:password@host  ->  scheme://user:***@host
    (
        re.compile(r"(?P<pre>[a-z][a-z0-9+.\-]*://[^:/@\s]+:)[^@\s]+(?P<post>@)", re.IGNORECASE),
        r"\g<pre>***\g<post>",
    ),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-~+/]+=*"), r"\1 ***"),
    (re.compile(r"\b(sk|gsk|pk|rk)[-_][A-Za-z0-9_\-]{12,}\b"), MASK),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), MASK),
    (re.compile(r"\bnpg_[A-Za-z0-9]{8,}\b"), MASK),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token)\s*[=:]\s*[^\s,;&]+"), r"\1=***"),
]


def redact_text(text: str) -> str:
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def is_secret_key(key: str) -> bool:
    return bool(_SECRET_KEY_RE.search(key))


def redact(value: Any) -> Any:
    """Return a redacted deep copy of dicts/lists/strings; other values are returned unchanged."""
    if isinstance(value, Mapping):
        return {k: (MASK if isinstance(k, str) and is_secret_key(k) else redact(v)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value
