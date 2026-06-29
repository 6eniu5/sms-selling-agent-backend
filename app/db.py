from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings

settings = get_settings()

# pool_pre_ping avoids handing out dead connections after a DB restart.
engine = create_engine(settings.database_url, echo=False, pool_pre_ping=True)


def init_db() -> None:
    """Create tables from SQLModel metadata (dev convenience)."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a request-scoped DB session."""
    with Session(engine) as session:
        yield session
