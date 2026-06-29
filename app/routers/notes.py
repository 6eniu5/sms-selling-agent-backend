from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from .. import crud
from ..db import get_session
from ..schemas import NoteCreate, NotePage, NoteRead

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.post("", response_model=NoteRead, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteCreate, session: Session = Depends(get_session)) -> NoteRead:
    return crud.create_note(session, payload)


@router.get("", response_model=NotePage)
def list_notes(
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> NotePage:
    rows, total = crud.list_notes(session, limit=limit, offset=offset)
    return NotePage(
        items=[NoteRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{note_id}", response_model=NoteRead)
def get_note(note_id: int, session: Session = Depends(get_session)) -> NoteRead:
    note = crud.get_note(session, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return note
