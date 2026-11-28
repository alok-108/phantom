"""Tests for zero-dependency OpenAI-compatible and Ollama LLM providers."""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.request

import pytest

from phantom.cli import main
from phantom.generator.provider import (
    OpenAICompatibleProvider,
    ProviderError,
    get_provider,
    is_local_url,
    provider_is_local,
)


class _FakeResponse:
    def __init__(self, body: dict) -> None:
        self._data = json.dumps(body).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        pass


def test_is_local_url_and_provider_is_local(monkeypatch):
    assert is_local_url("http://localhost:11434/v1") is True
    assert is_local_url("http://127.0.0.1:8000/v1") is True
    assert is_local_url("https://api.openai.com/v1") is False
    assert is_local_url("file:///etc/passwd") is False

    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert provider_is_local("ollama") is True
    assert provider_is_local("openai") is False
    assert provider_is_local("openai", base_url="http://localhost:8080/v1") is True
    assert provider_is_local("ollama", base_url="https://remote-ollama.example.com") is False
    assert provider_is_local("gemini") is False


def test_openai_provider_requires_key_for_remote_and_rejects_bad_scheme(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)

    with pytest.raises(ProviderError, match="OPENAI_API_KEY is not set"):
        OpenAICompatibleProvider()

    with pytest.raises(ProviderError, match="Invalid base URL"):
        OpenAICompatibleProvider(api_key="sk-test12345678901234", base_url="file:///tmp")


def test_openai_provider_complete_and_redacts_api_key(monkeypatch):
    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout=60.0):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResponse({"choices": [{"message": {"content": '{"instructions": []}'}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    prov = OpenAICompatibleProvider(
        api_key="sk-secret-key-1234567890",
        model="gpt-4o-mini",
        base_url="https://api.openai.com/v1",
    )
    out = prov.complete("annotate this")
    assert out == '{"instructions": []}'
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-secret-key-1234567890"
    assert captured["body"]["model"] == "gpt-4o-mini"

    # Verify HTTP errors redact the secret key
    def fail_urlopen(req, timeout=60.0):
        raise urllib.error.HTTPError(
            req.full_url,
            401,
            "Unauthorized",
            {},
            io.BytesIO(b"bad key sk-secret-key-1234567890"),
        )

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)
    with pytest.raises(ProviderError) as exc_info:
        prov.complete("annotate this")
    assert "sk-secret-key-1234567890" not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_ollama_provider_needs_no_key_and_runs_without_allow_remote(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    prov = get_provider("ollama", model="qwen2.5-coder")
    assert isinstance(prov, OpenAICompatibleProvider)
    assert prov.name == "ollama"
    assert prov.model == "qwen2.5-coder"
    assert prov.base_url == "http://localhost:11434/v1"

    plan_json = json.dumps(
        {
            "instructions": [
                {
                    "instruction_type": "diagnostic.note",
                    "arguments": [{"type": "string", "value": "from ollama"}],
                    "encoding": "comment",
                    "rationale": "add a note",
                }
            ],
            "limitations": [],
        }
    )

    def fake_urlopen(req, timeout=60.0):
        return _FakeResponse({"choices": [{"message": {"content": plan_json}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    src = tmp_path / "sample.py"
    src.write_text("print('hello')\n", encoding="utf-8")
    out = tmp_path / "sample_out.py"

    # Notice: NO --allow-remote needed because Ollama is localhost!
    rc = main(
        [
            "generate",
            str(src),
            "--provider",
            "ollama",
            "--model",
            "qwen2.5-coder",
            "--intent",
            "add diagnostic note",
            "--placement",
            "beginning",
            "--encoding",
            "comment",
            "-o",
            str(out),
        ]
    )
    assert rc == 0
    assert 'diagnostic.note("from ollama")' in out.read_text(encoding="utf-8")
    assert "Candidate written" in capsys.readouterr().out
