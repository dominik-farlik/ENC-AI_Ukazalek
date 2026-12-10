"""Interaktivní tutoriál: obsah vytvoří LLM jako JSON, frontend z něj vykreslí stránku.

LLM nepíše HTML ani JavaScript – jen data (mise, kartičky, písemka, tahák). Díky tomu
stránka vždy funguje stejně (přepínání misí, odhalování odpovědí, vyhodnocení písemky)
a obsah od LLM se nikdy nespouští jako kód.
"""

from __future__ import annotations

import json
import re

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


class Choice(BaseModel):
    """Otázka s výběrem odpovědi; `correct` je index správné možnosti."""

    question: str
    options: list[str] = Field(min_length=2, max_length=5)
    correct: int
    explanation: str = ""

    @model_validator(mode="after")
    def _correct_in_range(self):
        if not 0 <= self.correct < len(self.options):
            raise ValueError(f"correct={self.correct} mimo rozsah možností")
        return self


class Point(BaseModel):
    emoji: str = ""
    term: str
    text: str


class Callout(BaseModel):
    title: str = ""
    text: str


class DemoCase(BaseModel):
    text: str
    answer: int  # index kategorie
    explanation: str = ""


class Demo(BaseModel):
    """Klikací ukázka: dítě třídí případy do kategorií (např. JISTÉ / MOŽNÉ / NEMOŽNÉ)."""

    title: str
    intro: str = ""
    categories: list[str] = Field(min_length=2, max_length=5)
    cases: list[DemoCase] = Field(min_length=1)

    @model_validator(mode="after")
    def _answers_in_range(self):
        self.cases = [c for c in self.cases if 0 <= c.answer < len(self.categories)]
        if not self.cases:
            raise ValueError("ukázka nemá žádný platný případ")
        return self


class Lesson(BaseModel):
    title: str
    subtitle: str = ""
    minutes: int = 2
    scene: str = ""  # 3–5 emoji jako ilustrace
    intro: str
    points: list[Point] = Field(default_factory=list)
    example: str = ""
    diagram: str = ""  # jednoduché schéma textem / emoji
    callout: Callout | None = None
    demo: Demo | None = None
    question: Choice

    @field_validator("demo", mode="before")
    @classmethod
    def _drop_broken_demo(cls, v):
        # rozbitá ukázka nesmí shodit celý tutoriál
        try:
            return Demo.model_validate(v) if v else None
        except ValidationError:
            return None


class Card(BaseModel):
    topic: str = ""
    question: str
    answer: str


class Tutorial(BaseModel):
    title: str
    badge: str = ""
    emoji: str = "📚"
    material_overview: list[str] = Field(default_factory=list)  # pro dospělého: co v materiálu opravdu je
    source_note: str = ""
    lessons: list[Lesson] = Field(min_length=1)
    cards: list[Card] = Field(default_factory=list)
    test: list[Choice] = Field(default_factory=list)
    summary: list[str] = Field(default_factory=list)

    @field_validator("test", mode="before")
    @classmethod
    def _drop_broken_questions(cls, v):
        if not isinstance(v, list):
            return []
        ok = []
        for q in v:
            try:
                ok.append(Choice.model_validate(q))
            except ValidationError:
                pass
        return ok


# Formát výstupu – aplikace ho přidává na konec plánovacího požadavku.
TUTORIAL_FORMAT = """## Formát výstupu
Aplikace z tvé odpovědi vykreslí interaktivní stránku: přepínání misí s ukazatelem postupu, tlačítka
„Zobrazit správnou odpověď“, kartičky s ukrytou odpovědí, písemku s vyhodnocením a opakováním, tahák.
O tlačítka a vzhled se postará aplikace – ty dodej jen obsah.

Odpověz POUZE jedním JSON objektem (bez dalšího textu, bez ```), přesně v tomto tvaru:
{
  "title": "poutavý název výukové expedice",
  "badge": "PŘEDMĚT · ROČNÍK",
  "emoji": "1–2 emoji k tématu",
  "material_overview": ["co materiál opravdu obsahuje – témata, pojmy, pravidla, zadání (pro dospělého)"],
  "source_note": "z čeho tutoriál vychází, co v materiálech chybělo nebo co bylo opraveno",
  "lessons": [
    {
      "title": "poutavý název mise",
      "subtitle": "o čem mise je",
      "minutes": 2,
      "scene": "3–5 emoji jako ilustrace",
      "intro": "krátký úvod, příklad ze života dítěte",
      "points": [{"emoji": "🔎", "term": "pojem", "text": "jednoduché vysvětlení"}],
      "example": "praktický příklad z každodenního života",
      "diagram": "volitelné jednoduché schéma textem a emoji (víc řádků přes \\n), jinak \\"\\"",
      "callout": {"title": "Pozor / Chyták / Zapamatuj si", "text": "důležité upozornění"},
      "demo": null,
      "question": {"question": "kontrolní otázka", "options": ["a", "b", "c"], "correct": 0, "explanation": "proč"}
    }
  ],
  "cards": [{"topic": "téma", "question": "otázka", "answer": "odpověď"}],
  "test": [{"question": "otázka", "options": ["a", "b", "c"], "correct": 1, "explanation": "krátké vysvětlení"}],
  "summary": ["nejdůležitější poznatek na písemku"]
}

- "correct" je index správné možnosti (0 = první). Správné odpovědi rozmisťuj na různé pozice.
- "demo" je volitelná klikací ukázka, kde dítě třídí případy do kategorií:
  {"title": "...", "intro": "...", "categories": ["🟢 JISTÉ", "🟡 MOŽNÉ", "🔴 NEMOŽNÉ"],
   "cases": [{"text": "případ", "answer": 0, "explanation": "proč"}]}
  Použij ji tam, kde se látka dá procvičit tříděním; jinak null.
- Počty: 4–6 misí, 15–20 kartiček, 10–15 otázek v písemce, 8–12 bodů v "summary".
- Texty piš pro dítě (kromě "material_overview" a "source_note"), krátké věty, jednoduchá čeština."""


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_tutorial(text: str) -> Tutorial:
    """Najde v odpovědi LLM JSON objekt a ověří ho. Vyhodí ValueError s popisem chyby."""
    raw = _FENCE.sub("", text.strip())
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("odpověď neobsahuje JSON objekt")
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as e:
        raise ValueError(f"neplatný JSON: {e}") from e
    try:
        return Tutorial.model_validate(data)
    except ValidationError as e:
        raise ValueError(f"JSON neodpovídá formátu: {e.errors()[:3]}") from e


def _letter(i: int) -> str:
    return "abcde"[i] if 0 <= i < 5 else str(i)


def tutorial_to_markdown(t: Tutorial) -> str:
    """Čitelná podoba tutoriálu – pro panel dospělého a jako plán v kontextu chatu."""
    out = [f"# {t.emoji} {t.title}".strip()]
    if t.badge:
        out.append(f"_{t.badge}_")
    if t.material_overview:
        out.append("## Obsah materiálu\n" + "\n".join(f"- {x}" for x in t.material_overview))
    if t.source_note:
        out.append(f"> {t.source_note}")
    for i, lesson in enumerate(t.lessons, 1):
        part = [f"## Mise {i} z {len(t.lessons)}: {lesson.title} ({lesson.minutes} min)"]
        if lesson.subtitle:
            part.append(f"_{lesson.subtitle}_")
        part.append(lesson.intro)
        part += [f"- **{p.term}**: {p.text}" for p in lesson.points]
        if lesson.example:
            part.append(f"Příklad: {lesson.example}")
        if lesson.callout:
            part.append(f"**{lesson.callout.title}** {lesson.callout.text}".strip())
        if lesson.demo:
            d = lesson.demo
            part.append(f"Ukázka „{d.title}“ ({' / '.join(d.categories)}): " + "; ".join(
                f"{c.text} → {d.categories[c.answer]}" for c in d.cases))
        q = lesson.question
        part.append(f"Kontrolní otázka: {q.question} ({', '.join(f'{_letter(j)}) {o}' for j, o in enumerate(q.options))}) "
                    f"– správně {_letter(q.correct)}. {q.explanation}".strip())
        out.append("\n".join(part))
    if t.cards:
        out.append("## Kartičky\n" + "\n".join(f"- {c.question} → {c.answer}" for c in t.cards))
    if t.test:
        out.append("## Cvičná písemka\n" + "\n".join(
            f"{i}. {q.question} – správně: {q.options[q.correct]}" for i, q in enumerate(t.test, 1)))
    if t.summary:
        out.append("## Co si musím zapamatovat\n" + "\n".join(f"- {s}" for s in t.summary))
    return "\n\n".join(out)
