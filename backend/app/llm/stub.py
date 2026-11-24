"""Simulovaný LLM klient – vrací šablonové odpovědi, dokud není napojeno skutečné API."""

from __future__ import annotations

from .base import FilePart, LLMRequest


class StubLLMClient:
    async def generate(self, request: LLMRequest) -> str:
        meta = request.metadata
        name = meta.get("child_name", "kamaráde")
        if request.purpose == "plan":
            files = sum(isinstance(p, FilePart) for m in request.messages for p in m.parts)
            return (
                f"**Plán výuky – {meta.get('exercise_title', '')}** _(simulovaná odpověď, LLM zatím není napojen)_\n\n"
                f"Pro: {name}, {meta.get('child_age', '?')} let · příloh: {files}\n\n"
                "1. **Motivace** (1 min) – k čemu je látka dobrá v životě.\n"
                "2. **Výklad** (5–7 min) – 3 až 5 klíčových pojmů, každý s obrázkem a otázkou.\n"
                "3. **Procvičení** (2–3 min) – přiřazování, třídění, doplňování.\n"
                "4. **Shrnutí** (1 min) – klíčové pojmy s obrázky.\n"
                "5. **Test** (1–3 min) – otázky z celé látky s okamžitou zpětnou vazbou.\n"
                "6. **Kontrolní otázky** – nejdřív odpověď dítěte, pak správná odpověď."
            )

        last = request.messages[-1].text if request.messages else ""
        phase = meta.get("phase")
        if phase == "test":
            prefix = "🧪 Test: "
        else:
            prefix = ""
        return (
            f"{prefix}Ahoj {name}! Tohle je simulovaná odpověď – LLM zatím není napojen. "
            f"Napsal(a) jsi: „{last[:200]}“. "
            f"(V kontextu je {len(request.messages)} zpráv.)"
        )
