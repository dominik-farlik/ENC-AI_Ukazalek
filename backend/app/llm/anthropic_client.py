"""LLM klient pro Claude API (oficiální SDK `anthropic`).

Převádí poskytovatelsky neutrální `LLMRequest` do Messages API:
- obrázky stránek → `image` bloky (base64), PDF → `document` bloky,
- přílohy jdou v každé zprávě před text (tak s nimi model pracuje nejlépe),
- automatické prompt caching: materiály s obrázky jsou na začátku konverzace,
  takže se při dalších zprávách čtou z cache (levnější a rychlejší),
- streaming + `get_final_message()` kvůli dlouhým vstupům (víc fotek) bez HTTP timeoutu.
"""

from __future__ import annotations

import base64
import logging

import anthropic

from ..config import Settings
from .base import FilePart, LLMMessage, LLMRequest, TextPart
from .media import LLMError, prepare_image

log = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-5"

MAX_IMAGE_BYTES = 3_500_000  # limit API je 5 MB po base64 kódování
MAX_IMAGE_SIDE = 2000  # větší rozlišení model stejně zmenší

REFUSAL_TEXT = (
    "Promiň, na tohle ti teď neumím odpovědět. Zkusíme pokračovat v učení? "
    "Kdyžtak požádej o pomoc dospělého."
)


def _file_block(part: FilePart) -> dict:
    if part.is_image:
        media_type, data = prepare_image(part, max_side=MAX_IMAGE_SIDE, max_bytes=MAX_IMAGE_BYTES)
        return {
            "type": "image",
            "source": {"type": "base64", "media_type": media_type, "data": base64.standard_b64encode(data).decode()},
        }
    if part.media_type == "application/pdf":
        return {
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": base64.standard_b64encode(part.path.read_bytes()).decode(),
            },
            "title": part.name or "materiál.pdf",
        }
    raise LLMError(f"Nepodporovaný typ přílohy pro LLM: {part.name} ({part.media_type})")


def to_anthropic_messages(messages: list[LLMMessage]) -> list[dict]:
    out = []
    for m in messages:
        files = [_file_block(p) for p in m.parts if isinstance(p, FilePart)]
        texts = [{"type": "text", "text": p.text} for p in m.parts if isinstance(p, TextPart) and p.text.strip()]
        out.append({"role": m.role, "content": files + texts})
    return out


class AnthropicLLMClient:
    def __init__(self, settings: Settings):
        # Bez klíče SDK zkusí ANTHROPIC_API_KEY z prostředí nebo profil z `ant auth login`.
        key = settings.llm_api_key or settings.anthropic_api_key
        kwargs = {"api_key": key} if key else {}
        self.client = anthropic.AsyncAnthropic(**kwargs)
        self.model = settings.llm_model or DEFAULT_MODEL
        self.effort = {"plan": settings.llm_effort_plan, "chat": settings.llm_effort_chat}
        self.max_tokens = {"plan": 32000, "chat": 16000}
        self.fallbacks = settings.llm_fallbacks

    async def generate(self, request: LLMRequest) -> str:
        params: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens[request.purpose],
            "messages": to_anthropic_messages(request.messages),
            "output_config": {"effort": self.effort[request.purpose]},
            "cache_control": {"type": "ephemeral"},
        }
        if request.system:
            params["system"] = request.system

        try:
            if self.fallbacks:
                # Server-side fallback: když model žádost odmítne, API ji zopakuje na záložním modelu.
                stream = self.client.beta.messages.stream(
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params
                )
            else:
                stream = self.client.messages.stream(**params)
            async with stream as s:
                message = await s.get_final_message()
        except anthropic.AuthenticationError as e:
            raise LLMError("Neplatný API klíč pro Claude (ANTHROPIC_API_KEY / LLM_API_KEY)") from e
        except anthropic.PermissionDeniedError as e:
            raise LLMError("API klíč nemá oprávnění k tomuto modelu") from e
        except anthropic.NotFoundError as e:
            raise LLMError(f"Model {self.model!r} nenalezen – zkontroluj LLM_MODEL") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Claude je teď přetížený, zkus to prosím za chvíli") from e
        except anthropic.BadRequestError as e:
            raise LLMError(f"Claude odmítl požadavek: {e.message}") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Chyba Claude API ({e.status_code}), zkus to prosím znovu") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("Nepodařilo se spojit s Claude API") from e
        except TypeError as e:
            if "authentication" not in str(e):
                raise
            raise LLMError("Chybí API klíč pro Claude – nastav ANTHROPIC_API_KEY v backend/.env") from e

        usage = message.usage
        log.info(
            "claude %s purpose=%s stop=%s in=%s cache_read=%s cache_write=%s out=%s request_id=%s",
            message.model, request.purpose, message.stop_reason, usage.input_tokens,
            usage.cache_read_input_tokens, usage.cache_creation_input_tokens, usage.output_tokens,
            message._request_id,
        )

        if message.stop_reason == "refusal":
            log.warning("claude refusal: %s", message.stop_details)
            return REFUSAL_TEXT

        text = "\n\n".join(b.text for b in message.content if b.type == "text").strip()
        if not text:
            raise LLMError("Claude vrátil prázdnou odpověď")
        if message.stop_reason == "max_tokens":
            text += "\n\n_(odpověď byla zkrácena)_"
        return text
