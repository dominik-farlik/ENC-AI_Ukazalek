"""Testy převodu kontextu do Claude API a parametrů volání (bez síťového spojení)."""

import asyncio
import base64
import io
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from app.config import Settings
from app.llm.anthropic_client import REFUSAL_TEXT, AnthropicLLMClient, to_anthropic_messages
from app.llm.base import FilePart, LLMMessage, LLMRequest, TextPart


def _png(path: Path, size=(100, 80), noise=False) -> Path:
    if noise:
        import os

        img = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
    else:
        img = Image.new("RGB", size, (255, 200, 90))
    img.save(path, format="PNG")
    return path


def test_converter_blocks_and_order(tmp_path):
    small = _png(tmp_path / "a.png")
    big = _png(tmp_path / "big.png", size=(3000, 2000), noise=True)  # > 3.5 MB → zmenšit na JPEG
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")

    msgs = to_anthropic_messages([
        LLMMessage("user", [
            TextPart("PROMPT"),
            FilePart(small, "image/png", "a.png"),
            FilePart(big, "image/png", "big.png"),
            FilePart(pdf, "application/pdf", "x.pdf"),
        ]),
        LLMMessage("assistant", [TextPart("plán")]),
    ])
    content = msgs[0]["content"]
    assert [b["type"] for b in content] == ["image", "image", "document", "text"]  # přílohy před textem
    assert content[0]["source"]["media_type"] == "image/png"
    assert content[1]["source"]["media_type"] == "image/jpeg"
    resized = Image.open(io.BytesIO(base64.b64decode(content[1]["source"]["data"])))
    assert max(resized.size) <= 2000
    assert content[3]["text"] == "PROMPT"
    assert msgs[1] == {"role": "assistant", "content": [{"type": "text", "text": "plán"}]}


class _FakeStream:
    def __init__(self, message):
        self.message = message

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get_final_message(self):
        return self.message


def _message(stop_reason="end_turn", texts=("Ahoj!",)):
    return SimpleNamespace(
        model="claude-opus-5-5",
        stop_reason=stop_reason,
        stop_details=None,
        content=[SimpleNamespace(type="thinking", thinking="")] + [SimpleNamespace(type="text", text=t) for t in texts],
        usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0),
        _request_id="req_test",
    )


def _client(monkeypatch, message, **settings):
    c = AnthropicLLMClient(Settings(anthropic_api_key="sk-test", **settings))
    calls = []

    def fake_stream(**params):
        calls.append(params)
        return _FakeStream(message)

    monkeypatch.setattr(c.client.beta.messages, "stream", fake_stream)
    monkeypatch.setattr(c.client.messages, "stream", fake_stream)
    return c, calls


def _req(purpose="chat"):
    return LLMRequest(purpose=purpose, system="SYS", messages=[LLMMessage("user", [TextPart("ahoj")])])


def test_generate_params(monkeypatch):
    c, calls = _client(monkeypatch, _message(texts=("Ahoj!", "Jak se máš?")))
    out = asyncio.run(c.generate(_req("chat")))
    assert out == "Ahoj!\n\nJak se máš?"  # jen textové bloky, thinking se ignoruje
    p = calls[0]
    assert p["model"] == "claude-opus-5-5"
    assert p["system"] == "SYS"
    assert p["output_config"] == {"effort": "medium"}
    assert p["cache_control"] == {"type": "ephemeral"}
    assert p["fallbacks"] == "default" and p["betas"] == ["server-side-fallback-2026-07-01"]
    assert "thinking" not in p and "temperature" not in p

    asyncio.run(c.generate(_req("plan")))
    assert calls[1]["output_config"] == {"effort": "high"}
    assert calls[1]["max_tokens"] == 32000


def test_generate_without_fallbacks_and_refusal(monkeypatch):
    c, calls = _client(monkeypatch, _message(stop_reason="refusal", texts=()), llm_fallbacks=False)
    assert asyncio.run(c.generate(_req())) == REFUSAL_TEXT
    assert "fallbacks" not in calls[0] and "betas" not in calls[0]
