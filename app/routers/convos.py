"""Read endpoints for convo threads and their messages.

The frontend posts an SMS, then polls these to watch the agent's reply land —
the same way a buyer would see a reply text arrive.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session

from .. import crud
from ..db import get_session
from ..schemas import ConvoPage, ConvoRead, MessagePage, MessageRead

router = APIRouter(prefix="/api/convos", tags=["convos"])


@router.get("", response_model=ConvoPage)
def list_convos(
    session: Session = Depends(get_session),
    listing_id: int | None = Query(default=None),
    buyer_username: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> ConvoPage:
    rows, total = crud.list_convos(
        session,
        listing_id=listing_id,
        buyer_username=buyer_username,
        limit=limit,
        offset=offset,
    )
    return ConvoPage(
        items=[ConvoRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{convo_id}", response_model=ConvoRead)
def get_convo(convo_id: int, session: Session = Depends(get_session)) -> ConvoRead:
    convo = session.get(crud.Convo, convo_id)
    if convo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Convo not found"
        )
    return convo


@router.get("/{convo_id}/messages", response_model=MessagePage)
def list_convo_messages(
    convo_id: int,
    session: Session = Depends(get_session),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> MessagePage:
    if session.get(crud.Convo, convo_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Convo not found"
        )
    rows, total = crud.list_messages(session, convo_id, limit=limit, offset=offset)
    return MessagePage(
        items=[MessageRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
