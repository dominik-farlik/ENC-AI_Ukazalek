"""Testy Ollama klienta s podvrženým HTTP serverem (bez běžící Ollamy)."""

import asyncio
import base64
import io
import json

import httpx
import pytest
from PIL import Image

from app.config import Settings
from app.llm.base import FilePart, LLMMessage, LLMRequest, TextPart
from app.llm.media import LLMError
from app.llm.ollama_client import OllamaLLMClient, to_ollama_messages


def _req(tmp_path):
    img = tmp_path / "strana.png"
    Image.new("RGB", (3000, 2000), (200, 100, 50)).save(img)
    pdf = tmp_path / "list.pdf"
    Image.new("RGB", (600, 800), (255, 255, 255)).save(pdf, format="PDF")
    return LLMRequest(
        purpose="plan",
        system="SYS",
        messages=[LLMMessage("user", [
            TextPart("PROMPT"),
            FilePart(img, "image/png", "strana.png"),
            FilePart(pdf, "application/pdf", "list.pdf"),
        ])],
    )


def test_messages_format(tmp_path):
    msgs = to_ollama_messages(_req(tmp_path))
    assert msgs[0] == {"role": "system", "content": "SYS"}
    assert msgs[1]["content"] == "PROMPT"
    assert len(msgs[1]["images"]) == 2  # obrázek + 1 stránka PDF
    first = Image.open(io.BytesIO(base64.b64decode(msgs[1]["images"][0])))
    assert max(first.size) <= 1600  # zmenšeno


def _client(handler, **settings):
    c = OllamaLLMClient(Settings(**settings))
    c.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return c


def test_generate_ok(tmp_path):
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": "<think>hmm</think>Ahoj Honzo!"},
            "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 20, "total_duration": 2e9,
        })

    out = asyncio.run(_client(handler, ollama_num_ctx=8192).generate(_req(tmp_path)))
    assert out == "Ahoj Honzo!"
    assert seen["model"] == "gemma3:12b" and seen["stream"] is False
    assert seen["options"]["num_ctx"] == 8192


def test_generate_errors(tmp_path):
    missing = _client(lambda r: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(LLMError, match="ollama pull gemma3:12b"):
        asyncio.run(missing.generate(_req(tmp_path)))

    def refuse(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMError, match="Ollama neběží"):
        asyncio.run(_client(refuse).generate(_req(tmp_path)))
