from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Phase(str, enum.Enum):
    """Fáze cvičení podle dokumentu: nahrání materiálů → plán → výuka → test → hotovo."""

    materials = "materials"
    plan = "plan"
    learning = "learning"
    test = "test"
    done = "done"


class Role(str, enum.Enum):
    user = "user"
    assistant = "assistant"


class MessageKind(str, enum.Enum):
    plan_request = "plan_request"  # skrytá zpráva: custom prompt + profil dítěte + materiály
    plan = "plan"  # odpověď LLM s plánem výuky
    chat = "chat"  # běžná konverzace dítěte s LLM
    phase_change = "phase_change"  # informace pro LLM, že se změnila fáze (např. začíná test)


class MaterialKind(str, enum.Enum):
    image = "image"
    pdf = "pdf"
    text = "text"
    file = "file"


class Child(Base):
    __tablename__ = "children"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    birth_year: Mapped[int] = mapped_column(Integer)
    notes: Mapped[str] = mapped_column(Text, default="")  # volitelné poznámky rodiče pro LLM
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    folders: Mapped[list[Folder]] = relationship(back_populates="child", cascade="all, delete-orphan")
    exercises: Mapped[list[Exercise]] = relationship(back_populates="child", cascade="all, delete-orphan")

    @property
    def age(self) -> int:
        """Přibližný věk (z roku narození)."""
        return datetime.now().year - self.birth_year


class Folder(Base):
    """Libovolně zanořitelná složka (ročník / předmět / téma …)."""

    __tablename__ = "folders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("folders.id", ondelete="CASCADE"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    child: Mapped[Child] = relationship(back_populates="folders")
    parent: Mapped[Folder | None] = relationship(remote_side="Folder.id", back_populates="children")
    children: Mapped[list[Folder]] = relationship(back_populates="parent", cascade="all, delete-orphan")
    exercises: Mapped[list[Exercise]] = relationship(back_populates="folder", cascade="all, delete-orphan")


class Exercise(Base):
    """Jedno cvičení = jedna konverzace dítěte s LLM nad nahranými materiály."""

    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("children.id", ondelete="CASCADE"), index=True)
    folder_id: Mapped[int | None] = mapped_column(
        ForeignKey("folders.id", ondelete="CASCADE"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    parent_note: Mapped[str] = mapped_column(Text, default="")  # poznámka dospělého k látce
    phase: Mapped[Phase] = mapped_column(Enum(Phase), default=Phase.materials)
    plan: Mapped[str | None] = mapped_column(Text, nullable=True)
    tutorial: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON interaktivního tutoriálu
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    child: Mapped[Child] = relationship(back_populates="exercises")
    folder: Mapped[Folder | None] = relationship(back_populates="exercises")
    materials: Mapped[list[Material]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan", order_by="Material.id"
    )
    messages: Mapped[list[Message]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan", order_by="Message.id"
    )


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), index=True)
    kind: Mapped[MaterialKind] = mapped_column(Enum(MaterialKind))
    original_name: Mapped[str] = mapped_column(String(300), default="")
    stored_name: Mapped[str | None] = mapped_column(String(300), nullable=True)  # soubor v UPLOAD_DIR
    mime_type: Mapped[str] = mapped_column(String(100), default="text/plain")
    size: Mapped[int] = mapped_column(Integer, default=0)
    text_content: Mapped[str | None] = mapped_column(Text, nullable=True)  # pro vložený text
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    exercise: Mapped[Exercise] = relationship(back_populates="materials")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), index=True)
    role: Mapped[Role] = mapped_column(Enum(Role))
    kind: Mapped[MessageKind] = mapped_column(Enum(MessageKind), default=MessageKind.chat)
    phase: Mapped[Phase] = mapped_column(Enum(Phase))
    content: Mapped[str] = mapped_column(Text)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)  # zobrazit dítěti v chatu?
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    exercise: Mapped[Exercise] = relationship(back_populates="messages")
