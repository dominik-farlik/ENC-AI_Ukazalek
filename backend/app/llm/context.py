"""Skládání kontextu pro volání LLM z uložené historie cvičení.

Struktura každého chatového volání:
  system   = CHAT_SYSTEM_PROMPT + profil dítěte + instrukce pro aktuální fázi
  messages = [plan_request (custom PLAN_PROMPT + profil + materiály + přílohy),
              plan (odpověď LLM),
              ... posledních CONTEXT_MAX_MESSAGES zpráv konverzace]

Úvodní požadavek s materiály a plán se posílají vždy, takže LLM má látku i plán
k dispozici po celou dobu konverzace. Vše se ukládá do SQLite, kontext se tedy dá
kdykoli zrekonstruovat (i po restartu serveru).
"""

from __future__ import annotations

from ..config import get_settings
from ..models import Exercise, MaterialKind, Message, MessageKind, Phase
from .base import FilePart, LLMMessage, LLMRequest, Part, TextPart

PHASE_INSTRUCTIONS: dict[Phase, str] = {
    Phase.learning: (
        "Aktuální fáze: VÝUKA. Postupuj podle plánu (motivace → výklad pojmů → procvičení → shrnutí). "
        "Vždy jen jeden pojem a jedna otázka najednou. Po dvou chybných odpovědích vysvětli pojem znovu "
        "jiným příkladem."
    ),
    Phase.test: (
        "Aktuální fáze: TEST. Pokládej otázky z celé látky po jedné a dávej okamžitou vlídnou zpětnou vazbu. "
        "Na konci polož kontrolní otázky – správnou odpověď prozraď až poté, co se dítě pokusí odpovědět samo."
    ),
    Phase.done: "Cvičení je dokončené. Pochval dítě a odpovídej jen na doplňující otázky k látce.",
}

PHASE_START_MESSAGES: dict[Phase, str] = {
    Phase.learning: "[Dítě je připravené. Začni výuku podle plánu – první krok: motivace.]",
    Phase.test: "[Výuka skončila. Začni test.]",
    Phase.done: "[Cvičení je u konce. Krátce shrň, co se dítě naučilo, a pochval ho.]",
}


def folder_path(exercise: Exercise) -> list[str]:
    path: list[str] = []
    folder = exercise.folder
    while folder is not None:
        path.append(folder.name)
        folder = folder.parent
    return list(reversed(path))


def child_profile_text(exercise: Exercise) -> str:
    child = exercise.child
    lines = [
        f"Jméno: {child.name}",
        f"Věk: přibližně {child.age} let (rok narození {child.birth_year})",
    ]
    if child.notes.strip():
        lines.append(f"Poznámky rodiče k dítěti: {child.notes.strip()}")
    path = folder_path(exercise)
    if path:
        lines.append(f"Zařazení látky: {' / '.join(path)}")
    return "\n".join(lines)


def build_plan_request_text(exercise: Exercise) -> str:
    """Text úvodní (skryté) zprávy. Custom PLAN_PROMPT je vždy na začátku, před materiály."""
    settings = get_settings()
    sections = [
        settings.get_plan_prompt(),
        "## Dítě\n" + child_profile_text(exercise),
        f"## Cvičení\nNázev: {exercise.title}"
        + (f"\nPoznámka dospělého: {exercise.parent_note.strip()}" if exercise.parent_note.strip() else ""),
    ]

    files = [m for m in exercise.materials if m.kind != MaterialKind.text]
    texts = [m for m in exercise.materials if m.kind == MaterialKind.text]
    mat = ["## Materiály"]
    if files:
        mat.append(
            f"Přiloženo souborů: {len(files)} ({', '.join(m.original_name for m in files)})."
        )
    for m in texts:
        mat.append(f"### {m.original_name}\n{m.text_content or ''}")
    if not files and not texts:
        mat.append("(žádné materiály)")
    sections.append("\n\n".join(mat))
    return "\n\n".join(sections)


def material_file_parts(exercise: Exercise) -> list[Part]:
    upload_dir = get_settings().upload_path
    return [
        FilePart(path=upload_dir / m.stored_name, media_type=m.mime_type, name=m.original_name)
        for m in exercise.materials
        if m.kind != MaterialKind.text and m.stored_name
    ]


def _to_llm_message(exercise: Exercise, msg: Message) -> LLMMessage:
    parts: list[Part] = [TextPart(msg.content)]
    if msg.kind == MessageKind.plan_request:
        parts += material_file_parts(exercise)
    return LLMMessage(role=msg.role.value, parts=parts)


def _merge_same_role(messages: list[LLMMessage]) -> list[LLMMessage]:
    """Některá API vyžadují střídání user/assistant – sousední zprávy stejné role sloučíme."""
    merged: list[LLMMessage] = []
    for m in messages:
        if merged and merged[-1].role == m.role:
            merged[-1].parts.extend(m.parts)
        else:
            merged.append(LLMMessage(role=m.role, parts=list(m.parts)))
    return merged


def _metadata(exercise: Exercise) -> dict:
    return {
        "exercise_id": exercise.id,
        "exercise_title": exercise.title,
        "child_name": exercise.child.name,
        "child_age": exercise.child.age,
        "phase": exercise.phase.value,
    }


def build_plan_request(exercise: Exercise, plan_request: Message) -> LLMRequest:
    return LLMRequest(
        purpose="plan",
        system=None,
        messages=[_to_llm_message(exercise, plan_request)],
        metadata=_metadata(exercise),
    )


def build_chat_request(exercise: Exercise) -> LLMRequest:
    settings = get_settings()
    msgs = list(exercise.messages)
    head = [m for m in msgs if m.kind in (MessageKind.plan_request, MessageKind.plan)]
    tail = [m for m in msgs if m.kind not in (MessageKind.plan_request, MessageKind.plan)]
    if settings.context_max_messages > 0:
        tail = tail[-settings.context_max_messages :]

    system_parts = [settings.get_chat_system_prompt(), "## Dítě\n" + child_profile_text(exercise)]
    if exercise.phase in PHASE_INSTRUCTIONS:
        system_parts.append(PHASE_INSTRUCTIONS[exercise.phase])

    return LLMRequest(
        purpose="chat",
        system="\n\n".join(system_parts),
        messages=_merge_same_role([_to_llm_message(exercise, m) for m in head + tail]),
        metadata=_metadata(exercise),
    )
