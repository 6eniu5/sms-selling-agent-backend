from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlmodel import Session

from ..db import get_session
from ..redis_client import redis_client

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict:
    """Liveness: the process is up. Used by the frontend status dot."""
    return {"status": "ok"}


@router.get("/readiness")
def readiness(session: Session = Depends(get_session)) -> dict:
    """Readiness: can we reach our dependencies (DB + Redis)?"""
    checks: dict[str, str] = {}

    try:
        session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - report, don't crash the probe
        checks["database"] = "unreachable"

    try:
        redis_client.ping()
        checks["redis"] = "ok"
    except Exception:  # noqa: BLE001
        checks["redis"] = "unreachable"

    status = "ok" if all(v == "ok" for v in checks.values()) else "degraded"
    return {"status": status, "checks": checks}
