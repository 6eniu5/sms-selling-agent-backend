from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class Note(SQLModel, table=True):
    """Reference entity. It exists only to prove the stack is wired end-to-end
    (DB -> API -> React) and to serve as a copy-paste template for real entities.

    Replace it with your own models, or copy this vertical-slice pattern
    (model -> schema -> crud -> router -> test -> frontend). See CLAUDE.md ->
    "Adding a feature".
    """

    __tablename__ = "notes"

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=4000)
    created_at: datetime = Field(default_factory=utcnow, nullable=False)
