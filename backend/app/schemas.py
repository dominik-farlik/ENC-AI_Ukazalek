from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import MaterialKind, MessageKind, Phase, Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _check_birth_year(v: int | None) -> int | None:
    if v is not None and not (1990 <= v <= date.today().year):
        raise ValueError("Neplatný rok narození")
    return v


# --- Children ---
class ChildCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    birth_year: int
    notes: str = ""

    _v = field_validator("birth_year")(_check_birth_year)


class ChildUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_year: int | None = None
    notes: str | None = None

    _v = field_validator("birth_year")(_check_birth_year)


class ChildOut(ORM):
    id: int
    name: str
    birth_year: int
    notes: str
    age: int
    created_at: datetime


# --- Folders ---
class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    parent_id: int | None = None


class FolderUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    parent_id: int | None = None
    move_to_root: bool = False  # parent_id=None je nejednoznačné, proto explicitní příznak


class FolderOut(ORM):
    id: int
    child_id: int
    parent_id: int | None
    name: str
    created_at: datetime


# --- Materials ---
class MaterialOut(ORM):
    id: int
    kind: MaterialKind
    original_name: str
    mime_type: str
    size: int
    text_content: str | None
    created_at: datetime


class TextMaterialCreate(BaseModel):
    text: str = Field(min_length=1)
    name: str = "Vložený text"


# --- Messages ---
class MessageOut(ORM):
    id: int
    role: Role
    kind: MessageKind
    phase: Phase
    content: str
    visible: bool
    created_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ChatTurnOut(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut


# --- Exercises ---
class ExerciseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    folder_id: int | None = None
    parent_note: str = ""


class ExerciseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    parent_note: str | None = None
    folder_id: int | None = None
    move_to_root: bool = False


class ExerciseSummary(ORM):
    id: int
    child_id: int
    folder_id: int | None
    title: str
    phase: Phase
    created_at: datetime
    updated_at: datetime


class ExerciseOut(ExerciseSummary):
    parent_note: str
    plan: str | None
    tutorial: dict | None = None  # interaktivní tutoriál (viz app/tutorial.py)
    folder_path: list[str]
    materials: list[MaterialOut]
    messages: list[MessageOut]


class PhaseChange(BaseModel):
    phase: Phase
