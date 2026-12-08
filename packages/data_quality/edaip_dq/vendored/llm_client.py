import logging
import os
import requests
import time

# EDAIP: removed import-time `load_dotenv()` (global side effect; could read another project's .env).
# The API key is read from the environment variable named in the config, set by the platform.

logger = logging.getLogger(__name__)


class LLMClient:
    """
    Thin, safe wrapper around any LLM provider.
    Supports Ollama (local) and any OpenAI-compatible hosted API
    (Groq, OpenRouter, Hugging Face router, Together, ...).
    """

    def __init__(self, config: dict):
        self.enabled = config.get("enabled", False)
        self.provider = config.get("provider", "ollama")
        self.model = config.get("model", "llama2")
        # default timeout per call (seconds)
        self.timeout = config.get("timeout", 30)
        self.fast_timeout = config.get("fast_timeout", 3)  # Quick timeout for simple rules
        self.max_attempts = config.get("max_attempts", config.get("max_llm_attempts", 1))
        self.base_url = config.get("base_url", "http://localhost:11434").rstrip("/")
        self.api_key_env = config.get("api_key_env", "GROQ_API_KEY")
        self.api_key = os.getenv(self.api_key_env, "")
        self.temperature = config.get("temperature", 0.1)
        self._available = None

    @property
    def available(self) -> bool:
        """Check if LLM service is available."""
        if self._available is None:
            self._available = self._check_availability()
        return self._available

    def _check_availability(self) -> bool:
        """Check if the LLM service is reachable."""
        if not self.enabled:
            return False
        try:
            if self.provider == "ollama":
                response = requests.get(f"{self.base_url}/api/tags", timeout=5)
                return response.status_code == 200
            if self.provider == "openai_compatible":
                if not self.api_key:
                    logger.warning(f"LLM disabled: environment variable {self.api_key_env} is not set")
                    return False
                return True
            return False
        except Exception as e:
            logger.warning(f"LLM service unavailable: {e}")
            return False

    def is_complex_rule(self, text: str) -> bool:
        """Detect if rule requires LLM consultation (vs fast heuristic).
        Complex rules: conditional logic, multiple operations, domain-specific requirements"""
        complex_keywords = [
            'if ', 'conditional', 'based on', 'depends on',
            'calculate', 'aggregate', 'sum', 'average', 'count',
            'lookup', 'reference', 'join', 'merge',
            'mapping', 'mapping table',
            'validation rule', 'validation',
            'custom logic', 'complex',
            'when ', 'then ',
        ]
        text_lower = text.lower().strip()
        return any(kw in text_lower for kw in complex_keywords)

    def complete(self, prompt: str, timeout: int | None = None, force_llm: bool = False) -> str | None:
        """
        Returns LLM output or None if disabled/fails.
        force_llm=True: Wait longer for LLM (for complex rules)
        timeout override available for specific needs
        """
        if not self.enabled:
            return None

        if not self.available:
            logger.debug(f"LLM service not available (provider: {self.provider})")
            return None

        # Auto-detect timeout based on rule complexity
        if timeout is None:
            if force_llm or self.is_complex_rule(prompt):
                timeout = self.timeout  # Wait longer (5s) for complex rules
            else:
                timeout = self.fast_timeout  # Quick check (3s) for simple rules

        try:
            if self.provider == "ollama":
                return self._call_ollama(prompt, timeout=timeout)
            elif self.provider == "openai_compatible":
                return self._call_openai_compatible(prompt, timeout=timeout)
            else:
                logger.warning(f"Unknown provider: {self.provider}")
                return None
        except Exception as e:
            logger.error(f"Error calling LLM: {e}")
            return None

    def _call_ollama(self, prompt: str, timeout: int | None = None) -> str | None:
        """Call Ollama API with fast timeout - fail fast, fallback to heuristics."""
        call_timeout = timeout if timeout is not None else self.timeout
        max_attempts = self.max_attempts
        
        for attempt in range(1, max_attempts + 1):
            try:
                response = requests.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False
                    },
                    timeout=call_timeout
                )
                response.raise_for_status()
                result = response.json()
                return result.get("response", "")
            except requests.exceptions.Timeout:
                logger.debug(f"LLM timeout ({call_timeout}s) - will use heuristics")
                return None  # Fail fast, don't retry
            except requests.exceptions.RequestException as e:
                logger.debug(f"LLM failed: {e} - will use heuristics")
                return None  # Fail fast

    def _call_openai_compatible(self, prompt: str, timeout: int | None = None) -> str | None:
        """Call a hosted OpenAI-compatible chat completions endpoint."""
        call_timeout = timeout if timeout is not None else self.timeout
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
        }
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers, json=payload, timeout=call_timeout
                )
                if response.status_code == 429 and attempt < self.max_attempts:
                    wait = float(response.headers.get("retry-after", 2 * attempt))
                    logger.info(f"LLM rate-limited, retrying in {wait:.0f}s")
                    time.sleep(min(wait, 20))
                    continue
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
            except requests.exceptions.Timeout:
                logger.warning(f"LLM timeout ({call_timeout}s)")
                return None
            except (requests.exceptions.RequestException, KeyError, IndexError, ValueError) as e:
                logger.warning(f"LLM call failed: {e}")
                return None
        return None
