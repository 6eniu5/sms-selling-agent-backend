from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NoteCreate(BaseModel):
    """Request body for creating a Note. Validation lives at the boundary."""

    title: str = Field(min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=4000)


class NoteRead(BaseModel):
    """Response shape. Decoupled from the table model so the API contract can
    evolve independently of storage."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str | None
    created_at: datetime


class NotePage(BaseModel):
    """Offset-paginated list envelope. For large/append-heavy tables, switch to
    cursor-based pagination (keyset on created_at, id)."""

    items: list[NoteRead]
    total: int
    limit: int
    offset: int
