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
from ..tutorial import TUTORIAL_FORMAT
from .base import FilePart, LLMMessage, LLMRequest, Part, TextPart

PHASE_INSTRUCTIONS: dict[Phase, str] = {
    Phase.learning: (
        "Aktuální fáze: VÝUKA. Dítě prochází interaktivní tutoriál na stránce vedle chatu (mise, kartičky, "
        "písemka, tahák). Ty jsi pomocník v chatu: odpovídej na jeho otázky k látce krátce a jednoduše, "
        "v souladu s tutoriálem. U kontrolních otázek z misí napověz, ale správnou odpověď prozraď až po "
        "pokusu dítěte. Když neví, co dělat, poraď mu, kterou misi nebo kartičku si projít."
    ),
    Phase.test: (
        "Aktuální fáze: CVIČNÁ PÍSEMKA. Dítě vyplňuje písemku na stránce. Správné odpovědi na otázky "
        "z písemky neprozrazuj – jen napověz, ve které misi to najde. Po vyhodnocení mu rád vysvětlíš chyby."
    ),
    Phase.done: "Cvičení je dokončené. Pochval dítě a odpovídej jen na doplňující otázky k látce.",
}

# Pevná pravidla aplikace – přidávají se vždy, nezávisle na vlastních promptech z .env.
# Bez nich modely (hlavně menší lokální) odbíhají k obecným otázkám mimo látku.
PLAN_RULES = """## Pravidla pro tutoriál
- Do "material_overview" vypiš témata, pojmy, pravidla, příklady a zadání, které v materiálu opravdu jsou.
- Mise, kartičky i písemka vychází z tohoto obsahu. Otázky musí ověřovat látku z materiálu.
- Příklady z běžného života používej k vysvětlení, ne jako otázky mimo látku.
- Pokud materiál nejde přečíst nebo je skoro prázdný, napiš to do "source_note"."""

CHAT_RULES = """## Pravidla (platí vždy)
- Odpovídej jen k látce z materiálu a tutoriálu. Žádné obecné otázky mimo látku ani otázky na zážitky dítěte.
- Krátce: pár vět, nejvýš jedna otázka na konci.
- Piš přímo dítěti. Žádné poznámky v závorkách jako „(Počkej na odpověď)“ a žádné pokyny pro dospělého.
- Tlačítka a mise jsou na stránce vedle chatu – v chatu je nevytvářej, jen na ně odkaž.
- Když dítě napíše něco mimo téma nebo nesmysl, nic si k tomu nevymýšlej. Vlídně ho vrať k látce."""

PHASE_START_MESSAGES: dict[Phase, str] = {
    Phase.learning: (
        "[Dítě otevřelo interaktivní tutoriál. Pozdrav ho dvěma krátkými větami: o čem dnes bude řeč "
        "a že se tě tady může kdykoli na něco z látky zeptat.]"
    ),
    Phase.test: "[Dítě začíná cvičnou písemku na stránce. Krátce ho povzbuď jednou nebo dvěma větami.]",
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
    sections.append(PLAN_RULES)  # na konec – menší modely nejvíc dbají na to, co čtou naposled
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
    msg = _to_llm_message(exercise, plan_request)
    # formát výstupu (JSON) jen pro vytvoření tutoriálu – v chatu by model sváděl k odpovědím v JSON
    msg.parts.insert(1, TextPart(TUTORIAL_FORMAT))
    return LLMRequest(
        purpose="plan",
        system=None,
        messages=[msg],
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
    system_parts.append(CHAT_RULES)

    return LLMRequest(
        purpose="chat",
        system="\n\n".join(system_parts),
        messages=_merge_same_role([_to_llm_message(exercise, m) for m in head + tail]),
        metadata=_metadata(exercise),
    )
