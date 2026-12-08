"""Optional hosted LLM over an OpenAI-compatible chat API (configs/llm.yaml).

The platform works without it: `LlmClient.from_config` returns None when no key is set, and
`chat_json` returns None on any failure, so every caller must have a rule-based fallback.
The API key is read from the environment at call time and never logged; errors pass through
redaction. User-supplied or collected text goes in the user message only, never in the system
message.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Protocol

import httpx

from app.core.config_files import LlmConfig
from app.core.redaction import redact_text

log = logging.getLogger(__name__)


class JsonChat(Protocol):
    model: str

    def chat_json(self, system: str, user: str) -> dict[str, Any] | None: ...


class LlmClient:
    def __init__(self, config: LlmConfig, transport: httpx.BaseTransport | None = None) -> None:
        self._config = config
        self._transport = transport
        self.model = config.model

    @classmethod
    def from_config(cls, config: LlmConfig) -> LlmClient | None:
        return cls(config) if config.active else None

    def chat_json(self, system: str, user: str) -> dict[str, Any] | None:
        """Ask for a JSON object. Returns None if the call fails or the reply isn't a JSON object."""
        key = os.environ.get(self._config.api_key_env, "").strip()
        if not key:
            return None
        body = {
            "model": self._config.model,
            "temperature": self._config.temperature,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            with httpx.Client(timeout=self._config.timeout_seconds, transport=self._transport) as client:
                resp = client.post(
                    self._config.base_url.rstrip("/") + "/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {key}"},
                )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
        except Exception as exc:  # any failure means "no LLM answer"; the caller falls back
            log.warning("LLM call failed: %s", redact_text(f"{type(exc).__name__}: {exc}")[:300])
            return None
        return parsed if isinstance(parsed, dict) else None
