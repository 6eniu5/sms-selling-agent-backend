"""Thin data-access layer. Routers stay HTTP-only; persistence logic lives here
so it is easy to test and reuse."""

from sqlalchemy import func
from sqlmodel import Session, select

from .models import Note
from .schemas import NoteCreate


def create_note(session: Session, data: NoteCreate) -> Note:
    note = Note(title=data.title, body=data.body)
    session.add(note)
    session.commit()
    session.refresh(note)
    return note


def get_note(session: Session, note_id: int) -> Note | None:
    return session.get(Note, note_id)


def list_notes(
    session: Session, limit: int = 50, offset: int = 0
) -> tuple[list[Note], int]:
    total = session.scalar(select(func.count()).select_from(Note)) or 0
    rows = session.exec(
        select(Note).order_by(Note.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return list(rows), int(total)
