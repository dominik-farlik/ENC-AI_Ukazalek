from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Child, Exercise, Folder, Material


def get_child(child_id: int, db: Session = Depends(get_db)) -> Child:
    child = db.get(Child, child_id)
    if child is None:
        raise HTTPException(404, "Dítě nenalezeno")
    return child


def get_folder(folder_id: int, db: Session = Depends(get_db)) -> Folder:
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise HTTPException(404, "Složka nenalezena")
    return folder


def get_exercise(exercise_id: int, db: Session = Depends(get_db)) -> Exercise:
    ex = db.get(Exercise, exercise_id)
    if ex is None:
        raise HTTPException(404, "Cvičení nenalezeno")
    return ex


def get_material(material_id: int, db: Session = Depends(get_db)) -> Material:
    m = db.get(Material, material_id)
    if m is None:
        raise HTTPException(404, "Materiál nenalezen")
    return m


def check_folder_belongs(db: Session, folder_id: int | None, child_id: int) -> None:
    if folder_id is None:
        return
    folder = db.get(Folder, folder_id)
    if folder is None or folder.child_id != child_id:
        raise HTTPException(400, "Složka neexistuje nebo patří jinému dítěti")


def stored_files_for(db: Session, exercise_ids: list[int]) -> list[str]:
    if not exercise_ids:
        return []
    return [
        n
        for n in db.scalars(
            select(Material.stored_name).where(Material.exercise_id.in_(exercise_ids))
        )
        if n
    ]


def delete_stored_files(names: list[str]) -> None:
    base = get_settings().upload_path
    for name in names:
        (base / name).unlink(missing_ok=True)
