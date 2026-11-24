from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import check_folder_belongs, delete_stored_files, get_child, get_folder, stored_files_for
from ..models import Child, Exercise, Folder
from ..schemas import FolderCreate, FolderOut, FolderUpdate

router = APIRouter(prefix="/api", tags=["folders"])


@router.get("/children/{child_id}/folders", response_model=list[FolderOut])
def list_folders(child: Child = Depends(get_child), db: Session = Depends(get_db)):
    """Plochý seznam všech složek dítěte; strom si sestaví frontend podle parent_id."""
    return db.scalars(select(Folder).where(Folder.child_id == child.id).order_by(Folder.name)).all()


@router.post("/children/{child_id}/folders", response_model=FolderOut, status_code=201)
def create_folder(data: FolderCreate, child: Child = Depends(get_child), db: Session = Depends(get_db)):
    check_folder_belongs(db, data.parent_id, child.id)
    folder = Folder(child_id=child.id, name=data.name.strip(), parent_id=data.parent_id)
    db.add(folder)
    db.commit()
    return folder


def _descendant_ids(db: Session, folder_id: int) -> list[int]:
    ids, frontier = [folder_id], [folder_id]
    while frontier:
        frontier = list(db.scalars(select(Folder.id).where(Folder.parent_id.in_(frontier))))
        ids += frontier
    return ids


@router.patch("/folders/{folder_id}", response_model=FolderOut)
def update_folder(data: FolderUpdate, folder: Folder = Depends(get_folder), db: Session = Depends(get_db)):
    if data.name is not None:
        folder.name = data.name.strip()
    if data.move_to_root:
        folder.parent_id = None
    elif data.parent_id is not None:
        check_folder_belongs(db, data.parent_id, folder.child_id)
        if data.parent_id in _descendant_ids(db, folder.id):
            raise HTTPException(400, "Složku nelze přesunout do sebe sama ani do své podsložky")
        folder.parent_id = data.parent_id
    db.commit()
    return folder


@router.delete("/folders/{folder_id}", status_code=204)
def delete_folder(folder: Folder = Depends(get_folder), db: Session = Depends(get_db)):
    """Smaže složku včetně podsložek a cvičení v nich."""
    folder_ids = _descendant_ids(db, folder.id)
    ex_ids = list(db.scalars(select(Exercise.id).where(Exercise.folder_id.in_(folder_ids))))
    files = stored_files_for(db, ex_ids)
    db.delete(folder)
    db.commit()
    delete_stored_files(files)
