"""Poskytovatelsky neutrální formát požadavku na LLM.

Kontext se skládá v `context.py` do `LLMRequest`. Konkrétní klient (OpenAI, Anthropic,
Gemini …) si ho pak převede do formátu svého API – např. obrázky z `FilePart.path`
načte a zakóduje do base64.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Protocol

Purpose = Literal["plan", "chat"]


@dataclass
class TextPart:
    text: str
    type: Literal["text"] = "text"


@dataclass
class FilePart:
    """Binární příloha (obrázek stránky učebnice, PDF …) uložená na disku."""

    path: Path
    media_type: str
    name: str = ""
    type: Literal["file"] = "file"

    @property
    def is_image(self) -> bool:
        return self.media_type.startswith("image/")


Part = TextPart | FilePart


@dataclass
class LLMMessage:
    role: Literal["user", "assistant"]
    parts: list[Part]

    @property
    def text(self) -> str:
        return "\n\n".join(p.text for p in self.parts if isinstance(p, TextPart))


@dataclass
class LLMRequest:
    purpose: Purpose
    system: str | None
    messages: list[LLMMessage]
    metadata: dict = field(default_factory=dict)

    def to_debug_dict(self) -> dict:
        """Čitelná podoba požadavku (bez binárních dat) – pro ladění kontextu."""

        def part(p: Part) -> dict:
            if isinstance(p, TextPart):
                return {"type": "text", "text": p.text}
            return {"type": "file", "name": p.name, "media_type": p.media_type, "path": str(p.path)}

        return {
            "purpose": self.purpose,
            "system": self.system,
            "metadata": self.metadata,
            "messages": [{"role": m.role, "parts": [part(p) for p in m.parts]} for m in self.messages],
        }


class LLMClient(Protocol):
    async def generate(self, request: LLMRequest) -> str:
        """Pošle požadavek do LLM a vrátí textovou odpověď asistenta."""
        ...
