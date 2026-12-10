import json
import logging
import mimetypes
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import (
    check_folder_belongs,
    delete_stored_files,
    get_child,
    get_exercise,
    get_material,
    stored_files_for,
)
from ..llm import get_llm_client
from ..llm.context import (
    PHASE_START_MESSAGES,
    build_chat_request,
    build_plan_request,
    build_plan_request_text,
    folder_path,
)
from ..tutorial import Tutorial, parse_tutorial, tutorial_to_markdown
from ..models import Child, Exercise, Material, MaterialKind, Message, MessageKind, Phase, Role
from ..schemas import (
    ChatTurnOut,
    ExerciseCreate,
    ExerciseOut,
    ExerciseSummary,
    ExerciseUpdate,
    MaterialOut,
    MessageCreate,
    PhaseChange,
    TextMaterialCreate,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["exercises"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024
CHAT_PHASES = {Phase.learning, Phase.test, Phase.done}


def _out(ex: Exercise) -> ExerciseOut:
    data = ExerciseSummary.model_validate(ex).model_dump()
    return ExerciseOut(
        **data,
        parent_note=ex.parent_note,
        plan=ex.plan,
        tutorial=json.loads(ex.tutorial) if ex.tutorial else None,
        folder_path=folder_path(ex),
        materials=[MaterialOut.model_validate(m) for m in ex.materials],
        messages=ex.messages,
    )


def _ensure_materials_editable(ex: Exercise) -> None:
    if ex.phase not in (Phase.materials, Phase.plan):
        raise HTTPException(409, "Materiály už nelze měnit – výuka probíhá. Vytvoř nový plán.")


async def _call_llm(request) -> str:
    try:
        return await get_llm_client().generate(request)
    except Exception as e:  # noqa: BLE001 – chybu LLM vrátíme klientovi čitelně
        raise HTTPException(502, f"Chyba při volání LLM: {e}") from e


# --- Exercises CRUD ---
@router.get("/children/{child_id}/exercises", response_model=list[ExerciseSummary])
def list_exercises(child: Child = Depends(get_child), db: Session = Depends(get_db)):
    return db.scalars(
        select(Exercise).where(Exercise.child_id == child.id).order_by(Exercise.updated_at.desc())
    ).all()


@router.post("/children/{child_id}/exercises", response_model=ExerciseOut, status_code=201)
def create_exercise(data: ExerciseCreate, child: Child = Depends(get_child), db: Session = Depends(get_db)):
    check_folder_belongs(db, data.folder_id, child.id)
    ex = Exercise(child_id=child.id, title=data.title.strip(), folder_id=data.folder_id, parent_note=data.parent_note)
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return _out(ex)


@router.get("/exercises/{exercise_id}", response_model=ExerciseOut)
def read_exercise(ex: Exercise = Depends(get_exercise)):
    return _out(ex)


@router.patch("/exercises/{exercise_id}", response_model=ExerciseOut)
def update_exercise(data: ExerciseUpdate, ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    if data.title is not None:
        ex.title = data.title.strip()
    if data.parent_note is not None:
        ex.parent_note = data.parent_note
    if data.move_to_root:
        ex.folder_id = None
    elif data.folder_id is not None:
        check_folder_belongs(db, data.folder_id, ex.child_id)
        ex.folder_id = data.folder_id
    db.commit()
    db.refresh(ex)
    return _out(ex)


@router.delete("/exercises/{exercise_id}", status_code=204)
def delete_exercise(ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    files = stored_files_for(db, [ex.id])
    db.delete(ex)
    db.commit()
    delete_stored_files(files)


# --- Materials ---
def _kind_for(mime: str) -> MaterialKind:
    if mime.startswith("image/"):
        return MaterialKind.image
    if mime == "application/pdf":
        return MaterialKind.pdf
    return MaterialKind.file


@router.post("/exercises/{exercise_id}/materials", response_model=list[MaterialOut], status_code=201)
async def upload_materials(
    files: list[UploadFile] = File(...),
    ex: Exercise = Depends(get_exercise),
    db: Session = Depends(get_db),
):
    _ensure_materials_editable(ex)
    upload_dir = get_settings().upload_path / str(ex.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    created: list[Material] = []
    written: list[Path] = []
    try:
        for f in files:
            raw = await f.read()
            if len(raw) > MAX_UPLOAD_BYTES:
                raise HTTPException(413, f"Soubor {f.filename} je větší než 20 MB")
            name = f.filename or "soubor"
            mime = f.content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
            if mime.startswith("text/"):
                m = Material(
                    kind=MaterialKind.text,
                    original_name=name,
                    mime_type=mime,
                    size=len(raw),
                    text_content=raw.decode("utf-8", errors="replace"),
                )
            elif mime.startswith("image/") or mime == "application/pdf":
                stored = f"{ex.id}/{uuid.uuid4().hex}{Path(name).suffix.lower()}"
                path = get_settings().upload_path / stored
                path.write_bytes(raw)
                written.append(path)
                m = Material(kind=_kind_for(mime), original_name=name, stored_name=stored, mime_type=mime, size=len(raw))
            else:
                raise HTTPException(415, f"Nepodporovaný typ souboru: {name} ({mime})")
            ex.materials.append(m)
            created.append(m)
        db.commit()
    except Exception:
        db.rollback()
        for p in written:
            p.unlink(missing_ok=True)
        raise
    return created


@router.post("/exercises/{exercise_id}/materials/text", response_model=MaterialOut, status_code=201)
def add_text_material(data: TextMaterialCreate, ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    _ensure_materials_editable(ex)
    m = Material(
        kind=MaterialKind.text,
        original_name=data.name.strip() or "Vložený text",
        mime_type="text/plain",
        size=len(data.text.encode()),
        text_content=data.text,
    )
    ex.materials.append(m)
    db.commit()
    return m


@router.get("/materials/{material_id}/file")
def material_file(m: Material = Depends(get_material)):
    if not m.stored_name:
        raise HTTPException(404, "Materiál nemá soubor")
    path = get_settings().upload_path / m.stored_name
    if not path.exists():
        raise HTTPException(404, "Soubor chybí")
    return FileResponse(path, media_type=m.mime_type, filename=m.original_name, content_disposition_type="inline")


@router.delete("/materials/{material_id}", status_code=204)
def delete_material(m: Material = Depends(get_material), db: Session = Depends(get_db)):
    _ensure_materials_editable(m.exercise)
    name = m.stored_name
    db.delete(m)
    db.commit()
    if name:
        delete_stored_files([name])


# --- Plán, konverzace, fáze ---
async def _generate_tutorial(request) -> Tutorial:
    """Zavolá LLM a ověří JSON tutoriálu. Při neplatném výstupu to jednou zkusí znovu."""
    error = ""
    for attempt in (1, 2):
        text = await _call_llm(request)
        try:
            return parse_tutorial(text)
        except ValueError as e:
            error = str(e)
            log.warning("neplatný tutoriál (pokus %s): %s", attempt, error)
    raise HTTPException(502, f"LLM nevrátilo tutoriál ve správném formátu ({error}). Zkus plán vytvořit znovu.")


@router.post("/exercises/{exercise_id}/plan", response_model=ExerciseOut)
async def create_plan(ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    """Pošle custom prompt + profil dítěte + materiály do LLM a uloží plán.

    Opakované volání plán přegeneruje a smaže dosavadní konverzaci (začíná se znovu).
    """
    if not ex.materials:
        raise HTTPException(400, "Nejdřív nahraj materiály")

    request_msg = Message(
        role=Role.user,
        kind=MessageKind.plan_request,
        phase=Phase.plan,
        content=build_plan_request_text(ex),
        visible=False,
    )
    tutorial = await _generate_tutorial(build_plan_request(ex, request_msg))
    plan_text = tutorial_to_markdown(tutorial)

    ex.messages.clear()
    db.flush()
    ex.messages.append(request_msg)
    # do kontextu chatu jde čitelná podoba tutoriálu (méně tokenů než JSON)
    ex.messages.append(
        Message(role=Role.assistant, kind=MessageKind.plan, phase=Phase.plan, content=plan_text, visible=False)
    )
    ex.plan = plan_text
    ex.tutorial = tutorial.model_dump_json()
    ex.phase = Phase.plan
    db.commit()
    db.refresh(ex)
    return _out(ex)


@router.post("/exercises/{exercise_id}/phase", response_model=ExerciseOut)
async def change_phase(data: PhaseChange, ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    """Přepne fázi (výuka → test → hotovo). LLM dostane skrytou zprávu a zahájí novou fázi."""
    if data.phase not in CHAT_PHASES:
        raise HTTPException(400, "Na tuto fázi nelze přepnout ručně")
    if ex.plan is None:
        raise HTTPException(409, "Nejdřív je potřeba vytvořit plán")
    if data.phase == ex.phase:
        return _out(ex)

    try:
        ex.phase = data.phase
        ex.messages.append(
            Message(
                role=Role.user,
                kind=MessageKind.phase_change,
                phase=data.phase,
                content=PHASE_START_MESSAGES[data.phase],
                visible=False,
            )
        )
        reply = await _call_llm(build_chat_request(ex))
        ex.messages.append(Message(role=Role.assistant, kind=MessageKind.chat, phase=data.phase, content=reply))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(ex)
    return _out(ex)


@router.post("/exercises/{exercise_id}/messages", response_model=ChatTurnOut)
async def send_message(data: MessageCreate, ex: Exercise = Depends(get_exercise), db: Session = Depends(get_db)):
    if ex.phase not in CHAT_PHASES:
        raise HTTPException(409, "Konverzace začne po vytvoření plánu a spuštění výuky")
    try:
        user_msg = Message(role=Role.user, kind=MessageKind.chat, phase=ex.phase, content=data.content.strip())
        ex.messages.append(user_msg)
        reply = await _call_llm(build_chat_request(ex))
        assistant_msg = Message(role=Role.assistant, kind=MessageKind.chat, phase=ex.phase, content=reply)
        ex.messages.append(assistant_msg)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return ChatTurnOut(user_message=user_msg, assistant_message=assistant_msg)


@router.get("/exercises/{exercise_id}/context")
def preview_context(ex: Exercise = Depends(get_exercise)):
    """Ladicí náhled: přesně to, co by se právě teď poslalo do LLM."""
    if ex.plan is None:
        msg = Message(role=Role.user, kind=MessageKind.plan_request, phase=Phase.plan, content=build_plan_request_text(ex))
        return build_plan_request(ex, msg).to_debug_dict()
    return build_chat_request(ex).to_debug_dict()
