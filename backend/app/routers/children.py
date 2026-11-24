from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import delete_stored_files, get_child, stored_files_for
from ..models import Child, Exercise
from ..schemas import ChildCreate, ChildOut, ChildUpdate

router = APIRouter(prefix="/api/children", tags=["children"])


@router.get("", response_model=list[ChildOut])
def list_children(db: Session = Depends(get_db)):
    return db.scalars(select(Child).order_by(Child.name)).all()


@router.post("", response_model=ChildOut, status_code=201)
def create_child(data: ChildCreate, db: Session = Depends(get_db)):
    child = Child(**data.model_dump())
    db.add(child)
    db.commit()
    return child


@router.get("/{child_id}", response_model=ChildOut)
def read_child(child: Child = Depends(get_child)):
    return child


@router.patch("/{child_id}", response_model=ChildOut)
def update_child(data: ChildUpdate, child: Child = Depends(get_child), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(child, k, v)
    db.commit()
    return child


@router.delete("/{child_id}", status_code=204)
def delete_child(child: Child = Depends(get_child), db: Session = Depends(get_db)):
    ids = list(db.scalars(select(Exercise.id).where(Exercise.child_id == child.id)))
    files = stored_files_for(db, ids)
    db.delete(child)
    db.commit()
    delete_stored_files(files)
