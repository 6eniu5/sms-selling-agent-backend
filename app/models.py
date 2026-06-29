"""SQLModel tables for the SMS selling-agent domain.

Four entities, mirroring the design doc:

    Listing  — an item for sale (auction only). Has a min acceptable price and an
               auction window (starts_at .. ends_at) and a lifecycle status.
    Convo    — a thread between the agent and one buyer about one listing.
    Offer    — a buyer's bid on a listing, with an amount and a lifecycle status.
    Message  — a single SMS in a convo (inbound from buyer or outbound from agent),
               with a delivery status and an optional classification.

Statuses are stored as plain strings; their valid values + transitions live in
``app/domain.py``. With AUTO_CREATE_TABLES=true these tables are created on
startup.
"""

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel

from .domain import DeliveryStatus, ListingStatus, OfferStatus


def utcnow() -> datetime:
    return datetime.now(UTC)


class Listing(SQLModel, table=True):
    """An item up for auction. ``min_price`` is the lowest amount the seller will
    accept; offers at or above it are valid, anything below is rejected."""

    __tablename__ = "listings"

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    min_price: float = Field(gt=0)
    seller_info: str = Field(default="", max_length=500)
    status: str = Field(default=ListingStatus.active.value, index=True)
    starts_at: datetime = Field(default_factory=utcnow, nullable=False)
    ends_at: datetime = Field(nullable=False)
    created_at: datetime = Field(default_factory=utcnow, nullable=False)


class Convo(SQLModel, table=True):
    """A thread between the agent and one buyer about one listing. There is at
    most one convo per (listing, buyer) — enforced in crud via get-or-create."""

    __tablename__ = "convos"

    id: int | None = Field(default=None, primary_key=True)
    listing_id: int = Field(foreign_key="listings.id", index=True)
    buyer_username: str = Field(index=True, min_length=1, max_length=100)
    created_at: datetime = Field(default_factory=utcnow, nullable=False)


class Offer(SQLModel, table=True):
    """A buyer's bid on a listing. Denormalizes listing_id and buyer_username off
    the convo so we can query "all offers on this listing" cheaply."""

    __tablename__ = "offers"

    id: int | None = Field(default=None, primary_key=True)
    convo_id: int = Field(foreign_key="convos.id", index=True)
    listing_id: int = Field(foreign_key="listings.id", index=True)
    buyer_username: str = Field(index=True, max_length=100)
    amount: float = Field(gt=0)
    status: str = Field(default=OfferStatus.pending.value, index=True)
    created_at: datetime = Field(default_factory=utcnow, nullable=False)


class Message(SQLModel, table=True):
    """A single SMS in a convo. ``sender`` is "buyer" or "agent"; ``kind`` is the
    classification of an inbound buyer message (set once the agent reads it)."""

    __tablename__ = "messages"

    id: int | None = Field(default=None, primary_key=True)
    convo_id: int = Field(foreign_key="convos.id", index=True)
    sender: str = Field(max_length=20)
    content: str = Field(min_length=1, max_length=4000)
    kind: str | None = Field(default=None)
    delivery_status: str = Field(default=DeliveryStatus.queued.value)
    created_at: datetime = Field(default_factory=utcnow, nullable=False)
