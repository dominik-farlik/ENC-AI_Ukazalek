"""Testy Claude Code klienta s podvrženým `claude` binárním souborem."""

import asyncio
import json
import stat
import sys

import pytest
from PIL import Image

from app.config import Settings
from app.llm.base import FilePart, LLMMessage, LLMRequest, TextPart
from app.llm.claude_code_client import ClaudeCodeLLMClient, build_prompt_content
from app.llm.media import LLMError


def _fake_claude(tmp_path, result: dict):
    """Skript, který uloží argumenty a stdin a vypíše stream-json výstup jako skutečné CLI."""
    script = tmp_path / "claude"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"open({str(tmp_path / 'args.json')!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        f"open({str(tmp_path / 'stdin.json')!r}, 'w').write(sys.stdin.read())\n"
        "print(json.dumps({'type': 'system', 'subtype': 'init'}))\n"
        f"print(json.dumps({result!r}))\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def _chat_request(tmp_path):
    img = tmp_path / "strana.png"
    Image.new("RGB", (200, 100), "white").save(img)
    return LLMRequest(purpose="chat", system="SYS", messages=[
        LLMMessage("user", [TextPart("PROMPT + materiály"), FilePart(img, "image/png", "strana.png")]),
        LLMMessage("assistant", [TextPart("PLÁN")]),
        LLMMessage("user", [TextPart("jádro")]),
    ])


def test_prompt_content_transcript(tmp_path):
    content = build_prompt_content(_chat_request(tmp_path).messages)
    assert [b["type"] for b in content] == ["image", "text"]
    text = content[1]["text"]
    assert text.index("PROMPT + materiály") < text.index("Ukazálek – plán výuky") < text.index("PLÁN")
    assert "**Dítě:**\njádro" in text and "# Úkol" in text

    plan_only = build_prompt_content([LLMMessage("user", [TextPart("JEN PROMPT")])])
    assert plan_only == [{"type": "text", "text": "JEN PROMPT"}]


def test_generate_ok(tmp_path):
    fake = _fake_claude(tmp_path, {"type": "result", "subtype": "success", "is_error": False,
                                   "result": "Ahoj Honzo!", "usage": {}, "duration_ms": 1200})
    client = ClaudeCodeLLMClient(Settings(claude_code_bin=str(fake), llm_effort_chat="low", llm_model="gemma3:4b"))
    assert asyncio.run(client.generate(_chat_request(tmp_path))) == "Ahoj Honzo!"

    args = json.loads((tmp_path / "args.json").read_text())
    assert args[args.index("--tools") + 1] == ""  # žádné nástroje
    assert args[args.index("--system-prompt") + 1] == "SYS"
    assert args[args.index("--effort") + 1] == "low"
    assert "--no-session-persistence" in args and "--bare" not in args
    assert "--model" not in args  # LLM_MODEL (pro Ollamu) se do Claude Code neposílá
    sent = json.loads((tmp_path / "stdin.json").read_text())
    assert sent["type"] == "user" and sent["message"]["content"][0]["type"] == "image"


def test_generate_errors(tmp_path):
    fake = _fake_claude(tmp_path, {"type": "result", "subtype": "success", "is_error": True,
                                   "result": "Not logged in · Please run /login"})
    with pytest.raises(LLMError, match="claude auth login"):
        asyncio.run(ClaudeCodeLLMClient(Settings(claude_code_bin=str(fake))).generate(_chat_request(tmp_path)))

    missing = ClaudeCodeLLMClient(Settings(claude_code_bin=str(tmp_path / "neexistuje")))
    with pytest.raises(LLMError, match="nenalezeno"):
        asyncio.run(missing.generate(_chat_request(tmp_path)))
