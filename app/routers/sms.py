"""Inbound SMS endpoint — the producer side of the messaging system.

Receives a (simulated) incoming SMS, resolves which listing it's about, and
enqueues it for asynchronous processing. Returns 202 immediately so the buyer
experience stays responsive; the agent's reply is produced by the worker and
shows up when the client polls the convo thread.
"""

import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from .. import crud
from ..db import get_session
from ..messaging import SmsJob, sms_queue
from ..schemas import InboundSmsAccepted, InboundSmsRequest

router = APIRouter(prefix="/api/sms", tags=["sms"])


def _dedup_key(listing_id: int, payload: InboundSmsRequest) -> str:
    """Use the SMS provider's message id when present (the natural idempotency
    key); otherwise derive a stable key from sender + listing + content."""
    if payload.client_message_id:
        return f"msg:{payload.client_message_id}"
    digest = hashlib.sha1(payload.text.encode("utf-8")).hexdigest()[:16]
    return f"derived:{listing_id}:{payload.buyer_username}:{digest}"


@router.post(
    "/inbound",
    response_model=InboundSmsAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def receive_sms(
    payload: InboundSmsRequest, session: Session = Depends(get_session)
) -> InboundSmsAccepted:
    if payload.listing_id is not None:
        listing = crud.get_listing(session, payload.listing_id)
    else:
        listing = crud.get_default_listing(session)
    if listing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No listing to receive this SMS",
        )

    job = SmsJob(
        listing_id=listing.id,
        buyer_username=payload.buyer_username,
        text=payload.text,
        dedup_key=_dedup_key(listing.id, payload),
    )
    accepted = sms_queue.enqueue(job)

    return InboundSmsAccepted(
        accepted=accepted,
        deduplicated=not accepted,
        listing_id=listing.id,
        queue_depth=sms_queue.depth(),
    )
