"""Thin data-access layer. Routers stay HTTP-only; persistence logic lives here
so it is easy to test and reuse.

Covers the four domain entities. Status transitions are validated against the
maps in ``app/domain.py`` so we never persist an illegal lifecycle move.
"""

from sqlalchemy import func
from sqlmodel import Session, select

from .domain import (
    DeliveryStatus,
    ListingStatus,
    MessageKind,
    can_transition_listing,
    can_transition_offer,
)
from .models import Convo, Listing, Message, Offer

# --- Listing -------------------------------------------------------------------


def get_listing(session: Session, listing_id: int) -> Listing | None:
    return session.get(Listing, listing_id)


def get_default_listing(session: Session) -> Listing | None:
    """The single 'receiver' for the POC: the most recent active listing. Lets an
    inbound SMS omit listing_id when there's just one live auction."""
    return session.exec(
        select(Listing)
        .where(Listing.status == ListingStatus.active.value)
        .order_by(Listing.created_at.desc())
    ).first()


def list_listings(
    session: Session, limit: int = 50, offset: int = 0
) -> tuple[list[Listing], int]:
    total = session.scalar(select(func.count()).select_from(Listing)) or 0
    rows = session.exec(
        select(Listing).order_by(Listing.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return list(rows), int(total)


def set_listing_status(session: Session, listing: Listing, target: str) -> Listing:
    if not can_transition_listing(listing.status, target):
        raise ValueError(f"Illegal listing transition {listing.status} -> {target}")
    listing.status = target
    session.add(listing)
    session.commit()
    session.refresh(listing)
    return listing


# --- Convo ---------------------------------------------------------------------


def get_or_create_convo(
    session: Session, listing_id: int, buyer_username: str
) -> Convo:
    """At most one convo per (listing, buyer). Returns the existing thread if the
    buyer has texted about this listing before, otherwise opens a new one."""
    convo = session.exec(
        select(Convo).where(
            Convo.listing_id == listing_id,
            Convo.buyer_username == buyer_username,
        )
    ).first()
    if convo is not None:
        return convo
    convo = Convo(listing_id=listing_id, buyer_username=buyer_username)
    session.add(convo)
    session.commit()
    session.refresh(convo)
    return convo


def list_convos(
    session: Session,
    listing_id: int | None = None,
    buyer_username: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Convo], int]:
    base = select(Convo)
    count = select(func.count()).select_from(Convo)
    if listing_id is not None:
        base = base.where(Convo.listing_id == listing_id)
        count = count.where(Convo.listing_id == listing_id)
    if buyer_username is not None:
        base = base.where(Convo.buyer_username == buyer_username)
        count = count.where(Convo.buyer_username == buyer_username)
    total = session.scalar(count) or 0
    rows = session.exec(
        base.order_by(Convo.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return list(rows), int(total)


# --- Message -------------------------------------------------------------------


def create_message(
    session: Session,
    convo_id: int,
    sender: str,
    content: str,
    kind: str | None = None,
    delivery_status: str = DeliveryStatus.queued.value,
) -> Message:
    message = Message(
        convo_id=convo_id,
        sender=sender,
        content=content,
        kind=kind,
        delivery_status=delivery_status,
    )
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def set_message_kind(session: Session, message: Message, kind: MessageKind) -> Message:
    message.kind = kind.value
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def set_message_delivery(
    session: Session, message: Message, delivery_status: DeliveryStatus
) -> Message:
    message.delivery_status = delivery_status.value
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def list_messages(
    session: Session, convo_id: int, limit: int = 100, offset: int = 0
) -> tuple[list[Message], int]:
    count = select(func.count()).select_from(Message).where(Message.convo_id == convo_id)
    total = session.scalar(count) or 0
    rows = session.exec(
        select(Message)
        .where(Message.convo_id == convo_id)
        .order_by(Message.created_at.asc())
        .offset(offset)
        .limit(limit)
    ).all()
    return list(rows), int(total)


# --- Offer ---------------------------------------------------------------------


def create_offer(
    session: Session,
    convo_id: int,
    listing_id: int,
    buyer_username: str,
    amount: float,
    status: str,
) -> Offer:
    offer = Offer(
        convo_id=convo_id,
        listing_id=listing_id,
        buyer_username=buyer_username,
        amount=amount,
        status=status,
    )
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return offer


def set_offer_status(session: Session, offer: Offer, target: str) -> Offer:
    if not can_transition_offer(offer.status, target):
        raise ValueError(f"Illegal offer transition {offer.status} -> {target}")
    offer.status = target
    session.add(offer)
    session.commit()
    session.refresh(offer)
    return offer


def list_offers(
    session: Session, listing_id: int | None = None, limit: int = 50, offset: int = 0
) -> tuple[list[Offer], int]:
    base = select(Offer)
    count = select(func.count()).select_from(Offer)
    if listing_id is not None:
        base = base.where(Offer.listing_id == listing_id)
        count = count.where(Offer.listing_id == listing_id)
    total = session.scalar(count) or 0
    rows = session.exec(
        base.order_by(Offer.amount.desc(), Offer.created_at.asc())
        .offset(offset)
        .limit(limit)
    ).all()
    return list(rows), int(total)
