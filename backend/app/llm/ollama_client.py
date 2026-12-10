"""LLM klient pro lokální modely přes Ollama (zdarma, běží na vlastním počítači).

Ollama: https://ollama.com – po instalaci stačí `ollama pull gemma3:12b`.
Volá se REST endpoint `POST /api/chat`:
- obrázky stránek jdou v poli `images` (base64), PDF se vykreslí po stránkách do obrázků,
- `num_ctx` je nastavené explicitně – výchozí okno Ollamy je malé a dlouhý kontext
  (materiály + plán + konverzace) by se jinak potichu ořízl.
"""

from __future__ import annotations

import base64
import logging
import re

import httpx

from ..config import Settings
from .base import FilePart, LLMRequest, TextPart
from .media import LLMError, pdf_to_images, prepare_image

log = logging.getLogger(__name__)

DEFAULT_MODEL = "gemma3:12b"
IMAGE_MAX_SIDE = 1600  # lokální modely obrázky stejně zmenšují; menší = rychlejší
IMAGE_MAX_BYTES = 2_000_000
PDF_MAX_PAGES = 10
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _images(part: FilePart) -> list[str]:
    if part.is_image:
        _, data = prepare_image(part, max_side=IMAGE_MAX_SIDE, max_bytes=IMAGE_MAX_BYTES, always_resize=True)
        pages = [data]
    elif part.media_type == "application/pdf":
        pages = pdf_to_images(part, max_pages=PDF_MAX_PAGES, max_side=IMAGE_MAX_SIDE, max_bytes=IMAGE_MAX_BYTES)
    else:
        raise LLMError(f"Nepodporovaný typ přílohy pro LLM: {part.name} ({part.media_type})")
    return [base64.standard_b64encode(p).decode() for p in pages]


def to_ollama_messages(request: LLMRequest) -> list[dict]:
    out: list[dict] = []
    if request.system:
        out.append({"role": "system", "content": request.system})
    for m in request.messages:
        msg: dict = {
            "role": m.role,
            "content": "\n\n".join(p.text for p in m.parts if isinstance(p, TextPart) and p.text.strip()),
        }
        images = [img for p in m.parts if isinstance(p, FilePart) for img in _images(p)]
        if images:
            msg["images"] = images
        out.append(msg)
    return out


class OllamaLLMClient:
    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.llm_model or DEFAULT_MODEL
        self.num_ctx = settings.ollama_num_ctx
        # lokální model může u dlouhého plánu běžet i několik minut
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(settings.ollama_timeout, connect=5.0))

    async def generate(self, request: LLMRequest) -> str:
        payload = {
            "model": self.model,
            "messages": to_ollama_messages(request),
            "stream": False,
            "keep_alive": "30m",  # model zůstane v paměti mezi zprávami dítěte
            "options": {"num_ctx": self.num_ctx},
        }
        if request.purpose == "plan":
            payload["format"] = "json"  # tutoriál je JSON – Ollama pak nevrátí nic jiného
        try:
            r = await self.client.post(f"{self.base_url}/api/chat", json=payload)
        except httpx.ConnectError as e:
            raise LLMError(
                f"Ollama neběží na {self.base_url}. Spusť aplikaci Ollama (nebo `ollama serve`)."
            ) from e
        except httpx.TimeoutException as e:
            raise LLMError("Lokální model odpovídá příliš dlouho. Zkus menší model nebo méně materiálů.") from e

        if r.status_code == 404:
            raise LLMError(f"Model {self.model!r} není stažený. Spusť v terminálu: ollama pull {self.model}")
        if r.status_code >= 400:
            try:
                detail = r.json().get("error", r.text)
            except ValueError:
                detail = r.text
            raise LLMError(f"Chyba Ollamy ({r.status_code}): {detail}")

        data = r.json()
        log.info(
            "ollama %s purpose=%s prompt_tokens=%s out_tokens=%s total=%.1fs",
            self.model, request.purpose, data.get("prompt_eval_count"), data.get("eval_count"),
            (data.get("total_duration") or 0) / 1e9,
        )
        if (data.get("prompt_eval_count") or 0) >= self.num_ctx:
            log.warning("kontext (%s tokenů) dosáhl OLLAMA_NUM_CTX=%s – starší část se mohla oříznout",
                        data.get("prompt_eval_count"), self.num_ctx)

        text = _THINK_RE.sub("", data.get("message", {}).get("content", "")).strip()
        if not text:
            raise LLMError("Lokální model vrátil prázdnou odpověď")
        if data.get("done_reason") == "length":
            text += "\n\n_(odpověď byla zkrácena)_"
        return text
