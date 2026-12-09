"""LLM klient přes lokální Claude Code CLI (`claude -p`) a tvoje předplatné Claude.

Jen pro osobní použití na vlastním počítači (ukázka, prototyp): aplikace volá tvoje
přihlášené Claude Code. Pokud by aplikaci používali další lidé, použij Claude API
(`LLM_PROVIDER=anthropic`) nebo lokální model (`LLM_PROVIDER=ollama`).

Bezpečnost: Claude Code běží s `--tools ""` (žádné nástroje – nemůže spouštět příkazy
ani číst/měnit soubory), s vlastním systémovým promptem místo programátorského,
bez načítání nastavení/MCP serverů a v prázdném dočasném adresáři.

Konverzace: CLI v režimu `-p` přijímá jen uživatelské zprávy, proto se historie
předá jako přepis rozhovoru v jedné zprávě. Fotky materiálů jdou jako `image` bloky,
PDF jako `document` bloky.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import shutil
import tempfile

from ..config import Settings
from .base import FilePart, LLMMessage, LLMRequest, TextPart
from .media import LLMError, prepare_image

log = logging.getLogger(__name__)

IMAGE_MAX_SIDE = 2000
IMAGE_MAX_BYTES = 3_500_000
DEFAULT_SYSTEM = "Jsi Ukazálek, trpělivý asistent pro děti s vývojovou dysfázií. Odpovídej česky."
ROLE_LABELS = {"user": "Dítě", "assistant": "Ukazálek"}


def _file_block(part: FilePart) -> dict:
    if part.is_image:
        media_type, data = prepare_image(part, max_side=IMAGE_MAX_SIDE, max_bytes=IMAGE_MAX_BYTES)
        return {"type": "image", "source": {"type": "base64", "media_type": media_type,
                                            "data": base64.standard_b64encode(data).decode()}}
    if part.media_type == "application/pdf":
        return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                               "data": base64.standard_b64encode(part.path.read_bytes()).decode()}}
    raise LLMError(f"Nepodporovaný typ přílohy pro LLM: {part.name} ({part.media_type})")


def _text(m: LLMMessage) -> str:
    return "\n\n".join(p.text for p in m.parts if isinstance(p, TextPart) and p.text.strip())


def build_prompt_content(messages: list[LLMMessage]) -> list[dict]:
    """Celý kontext jako obsah jedné uživatelské zprávy.

    První zpráva (custom prompt + profil dítěte + materiály) jde celá i s přílohami,
    zbytek konverzace jako přepis. U plánu (jediná zpráva) se pošle beze změny.
    """
    first, rest = messages[0], messages[1:]
    content = [_file_block(p) for p in first.parts if isinstance(p, FilePart)]
    text = _text(first)
    if rest:
        transcript = []
        for i, m in enumerate(rest):
            label = "Ukazálek – plán výuky" if i == 0 and m.role == "assistant" else ROLE_LABELS[m.role]
            transcript.append(f"**{label}:**\n{_text(m)}")
        text = (
            "# Podklady\n\n" + text
            + "\n\n# Dosavadní průběh\n\n" + "\n\n".join(transcript)
            + "\n\n# Úkol\nNapiš jen další odpověď Ukazálka dítěti – bez označení mluvčího a bez komentářů navíc."
        )
    content.append({"type": "text", "text": text})
    return content


class ClaudeCodeLLMClient:
    def __init__(self, settings: Settings):
        self.bin = shutil.which(settings.claude_code_bin) or settings.claude_code_bin
        # vlastní nastavení: LLM_MODEL bývá nastavené pro Ollamu (např. gemma3:4b)
        self.model = settings.claude_code_model or None  # None = výchozí model tvého účtu
        self.effort = {"plan": settings.llm_effort_plan, "chat": settings.llm_effort_chat}
        self.timeout = settings.claude_code_timeout

    async def generate(self, request: LLMRequest) -> str:
        line = json.dumps({
            "type": "user",
            "message": {"role": "user", "content": build_prompt_content(request.messages)},
        })
        args = [
            self.bin, "-p",
            "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
            "--tools", "",  # žádné nástroje: jen odpovídá textem
            "--system-prompt", request.system or DEFAULT_SYSTEM,
            "--setting-sources", "", "--strict-mcp-config",
            "--no-session-persistence",
            "--effort", self.effort[request.purpose],
        ]
        if self.model:
            args += ["--model", self.model]

        with tempfile.TemporaryDirectory(prefix="ukazalek-") as cwd:
            try:
                proc = await asyncio.create_subprocess_exec(
                    *args, cwd=cwd,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                )
            except FileNotFoundError as e:
                raise LLMError(
                    "Claude Code CLI („claude“) nenalezeno. Nainstaluj ho (brew install --cask claude-code) "
                    "a spusť backend mimo Docker – v kontejneru tvoje přihlášení není."
                ) from e
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(line.encode() + b"\n"), self.timeout)
            except asyncio.TimeoutError as e:
                proc.kill()
                raise LLMError("Claude Code neodpověděl včas, zkus to prosím znovu") from e

        result = None
        for raw in stdout.decode(errors="replace").splitlines():
            try:
                event = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "result":
                result = event
        if result is None:
            raise LLMError(f"Claude Code skončil bez odpovědi (kód {proc.returncode}): {stderr.decode()[-300:]}")

        text = (result.get("result") or "").strip()
        if result.get("is_error"):
            if "login" in text.lower():
                raise LLMError("Claude Code není přihlášené. V terminálu spusť: claude auth login")
            raise LLMError(f"Claude Code: {text or result.get('subtype')}")

        usage = result.get("usage") or {}
        log.info(
            "claude-code purpose=%s in=%s cache_read=%s out=%s duration=%.1fs",
            request.purpose, usage.get("input_tokens"), usage.get("cache_read_input_tokens"),
            usage.get("output_tokens"), (result.get("duration_ms") or 0) / 1000,
        )
        if not text:
            raise LLMError("Claude Code vrátil prázdnou odpověď")
        return text
