"""LLM providers for the Phantom generator.

Providers only turn a prompt into text. Their output is untrusted data: the
workflow parses it as a JSON plan and never evaluates it.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from collections.abc import Callable
from urllib.parse import urlparse

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OLLAMA_MODEL = "llama3.2"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class ProviderError(RuntimeError):
    """Raised when a provider is unavailable or a request fails."""


_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"sk-[0-9A-Za-z_\-]{16,}"),
    re.compile(r"gh[pousr]_[0-9A-Za-z]{20,}"),
    re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[=:]\s*\S+"),
)


def redact(text: str, extra_secrets: tuple[str, ...] = ()) -> str:
    """Mask credentials in text destined for logs or error messages."""
    for secret in extra_secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


class LLMProvider(ABC):
    """Minimal text-in, text-out provider interface."""

    name = "provider"

    @abstractmethod
    def complete(self, prompt: str) -> str:
        """Return the model's text response for a prompt."""


class GeminiProvider(LLMProvider):
    """Google Gemini via the optional `google-genai` package."""

    name = "gemini"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.timeout = timeout
        key = api_key or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ProviderError("GEMINI_API_KEY is not set")
        self.api_key: str = key
        self.model = model or os.environ.get("PHANTOM_GEMINI_MODEL", DEFAULT_GEMINI_MODEL)

    def complete(self, prompt: str) -> str:
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore
        except ImportError as exc:
            raise ProviderError(
                "google-genai is not installed; run: pip install 'phantom-lang[llm]'"
            ) from exc
        try:
            client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=int(self.timeout * 1000)),
            )
            response = client.models.generate_content(model=self.model, contents=prompt)
            return response.text or ""
        except Exception as exc:
            raise ProviderError(
                f"Gemini request failed: {redact(str(exc), (self.api_key,))}"
            ) from None


class StaticProvider(LLMProvider):
    """Returns a canned or computed response. Used for tests and offline runs."""

    name = "static"

    def __init__(self, response: str | Callable[[str], str]) -> None:
        self._response = response

    def complete(self, prompt: str) -> str:
        return self._response(prompt) if callable(self._response) else self._response


class RetryingProvider(LLMProvider):
    """Wraps a provider with bounded retries and exponential backoff."""

    def __init__(
        self,
        inner: LLMProvider,
        retries: int = 2,
        backoff: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.inner = inner
        self.name = inner.name
        self.retries = max(0, min(retries, 5))
        self.backoff = backoff
        self._sleep = sleep

    def complete(self, prompt: str) -> str:
        last: ProviderError | None = None
        for attempt in range(self.retries + 1):
            try:
                return self.inner.complete(prompt)
            except ProviderError as exc:
                last = exc
                if attempt < self.retries:
                    self._sleep(self.backoff * (2**attempt))
        assert last is not None
        raise last


def is_local_url(url: str) -> bool:
    """Return True if *url* targets a loopback address over HTTP(S)."""
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in _LOCAL_HOSTS


def _normalize_ollama_base_url(raw: str) -> str:
    url = raw.rstrip("/")
    if not url.endswith("/v1"):
        url = f"{url}/v1"
    return url


def provider_is_local(name: str, base_url: str | None = None) -> bool:
    """Return True when the selected provider sends requests only to localhost."""
    if name == "ollama":
        raw = base_url or os.environ.get("OLLAMA_HOST") or DEFAULT_OLLAMA_BASE_URL
        if "://" not in raw:
            raw = f"http://{raw}"
        return is_local_url(_normalize_ollama_base_url(raw))
    if name == "openai":
        url = base_url or os.environ.get("OPENAI_BASE_URL") or DEFAULT_OPENAI_BASE_URL
        return is_local_url(url)
    return False


class OpenAICompatibleProvider(LLMProvider):
    """Zero-dependency OpenAI-compatible HTTP provider (OpenAI, Ollama, OpenRouter, Groq, vLLM)."""

    name = "openai"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        *,
        provider_name: str = "openai",
        require_api_key: bool | None = None,
    ) -> None:
        self.name = provider_name
        self.timeout = timeout
        resolved_url = (base_url or os.environ.get("OPENAI_BASE_URL") or DEFAULT_OPENAI_BASE_URL).rstrip("/")
        parsed = urlparse(resolved_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ProviderError(f"Invalid base URL for {provider_name}: '{resolved_url}'")
        self.base_url = resolved_url

        local = is_local_url(resolved_url)
        needs_key = (not local) if require_api_key is None else require_api_key
        key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")
        if needs_key and not key:
            raise ProviderError("OPENAI_API_KEY is not set")
        self.api_key: str = key
        self.model = model or os.environ.get("PHANTOM_OPENAI_MODEL", DEFAULT_OPENAI_MODEL)

    @classmethod
    def for_ollama(
        cls,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ) -> OpenAICompatibleProvider:
        """Construct a provider targeting a local (or configured) Ollama server."""
        raw = base_url or os.environ.get("OLLAMA_HOST") or DEFAULT_OLLAMA_BASE_URL
        if "://" not in raw:
            raw = f"http://{raw}"
        resolved_url = _normalize_ollama_base_url(raw)
        resolved_model = model or os.environ.get("PHANTOM_OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
        return cls(
            api_key="",
            model=resolved_model,
            base_url=resolved_url,
            timeout=timeout,
            provider_name="ollama",
            require_api_key=False,
        )

    def complete(self, prompt: str) -> str:
        endpoint = f"{self.base_url}/chat/completions"
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
            }
        ).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
        secrets = (self.api_key,) if self.api_key else ()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", errors="replace")[:300]
            except Exception:
                detail = str(exc.reason)
            raise ProviderError(
                f"{self.name} HTTP {exc.code}: {redact(detail, secrets)}"
            ) from None
        except Exception as exc:
            raise ProviderError(
                f"{self.name} request failed: {redact(str(exc), secrets)}"
            ) from None

        try:
            data = json.loads(raw_body)
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices:
                raise ValueError("response contained no choices")
            message = choices[0].get("message") or {}
            content = message.get("content")
            if not isinstance(content, str):
                raise ValueError("response choice had no text content")
            return content
        except Exception as exc:
            raise ProviderError(
                f"{self.name} returned malformed response: {redact(str(exc), secrets)}"
            ) from None


def get_provider(
    name: str = "gemini",
    *,
    model: str | None = None,
    base_url: str | None = None,
) -> LLMProvider:
    """Construct a provider by name ('gemini', 'openai', or 'ollama')."""
    if name == "gemini":
        return GeminiProvider(model=model)
    if name == "openai":
        return OpenAICompatibleProvider(model=model, base_url=base_url)
    if name == "ollama":
        return OpenAICompatibleProvider.for_ollama(model=model, base_url=base_url)
    raise ProviderError(f"Unknown provider: '{name}' (supported: gemini, openai, ollama)")
