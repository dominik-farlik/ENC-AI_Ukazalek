"""Simulovaný LLM klient – vrací šablonové odpovědi, dokud není napojeno skutečné API."""

from __future__ import annotations

import json

from .base import FilePart, LLMRequest


def _sample_tutorial(title: str, files: int) -> str:
    q = {"question": "Ukázková otázka?", "options": ["správně", "špatně", "také špatně"], "correct": 0,
         "explanation": "Simulovaná odpověď."}
    return json.dumps({
        "title": f"{title} (simulace)",
        "badge": "SIMULACE · LLM NENÍ NAPOJEN",
        "emoji": "🧪",
        "material_overview": [f"Příloh: {files}. Obsah se v simulaci nečte."],
        "source_note": "Simulovaný tutoriál – nastav LLM_PROVIDER pro skutečný obsah.",
        "lessons": [
            {"title": f"Mise {i}", "subtitle": "Ukázková mise", "minutes": 2, "scene": "🧪 📘 ✏️",
             "intro": "Tohle je ukázkový text mise.",
             "points": [{"emoji": "🔎", "term": "Pojem", "text": "Vysvětlení pojmu."}],
             "example": "Příklad ze života.", "diagram": "", "callout": {"title": "Pozor", "text": "Ukázka."},
             "demo": {"title": "Roztřiď", "intro": "Vyber kategorii.", "categories": ["🟢 ANO", "🔴 NE"],
                      "cases": [{"text": "Ukázkový případ", "answer": 0, "explanation": "Protože ano."}]} if i == 1 else None,
             "question": q}
            for i in (1, 2)
        ],
        "cards": [{"topic": "Pojmy", "question": "Kartička?", "answer": "Odpověď."}],
        "test": [q, q],
        "summary": ["Ukázkový poznatek."],
    }, ensure_ascii=False)


class StubLLMClient:
    async def generate(self, request: LLMRequest) -> str:
        meta = request.metadata
        name = meta.get("child_name", "kamaráde")
        if request.purpose == "plan":
            files = sum(isinstance(p, FilePart) for m in request.messages for p in m.parts)
            return _sample_tutorial(meta.get("exercise_title", ""), files)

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
