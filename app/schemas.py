"""Request/response shapes (the API contract), decoupled from the tables.

Layer 1 ships the read + page envelopes for every entity. The inbound-SMS
request shape and any seller-facing create shapes are added in later layers as
the endpoints that need them appear.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# --- Inbound SMS (the producer side of the queue) ------------------------------


class InboundSmsRequest(BaseModel):
    """An incoming SMS as the frontend simulator posts it. ``listing_id`` is
    optional — with a single live auction it defaults to that listing.
    ``client_message_id`` is the SMS provider's message id, used as the
    idempotency key to drop duplicate deliveries."""

    buyer_username: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=4000)
    listing_id: int | None = None
    client_message_id: str | None = Field(default=None, max_length=200)


class InboundSmsAccepted(BaseModel):
    """202 response: the SMS was accepted onto the queue (or recognized as a
    duplicate). The agent's reply lands asynchronously — poll the convo thread."""

    accepted: bool
    deduplicated: bool
    listing_id: int
    queue_depth: int


# --- Listing -------------------------------------------------------------------


class ListingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    min_price: float
    seller_info: str
    status: str
    starts_at: datetime
    ends_at: datetime
    created_at: datetime


class ListingPage(BaseModel):
    items: list[ListingRead]
    total: int
    limit: int
    offset: int


# --- Convo ---------------------------------------------------------------------


class ConvoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    listing_id: int
    buyer_username: str
    created_at: datetime


class ConvoPage(BaseModel):
    items: list[ConvoRead]
    total: int
    limit: int
    offset: int


# --- Offer ---------------------------------------------------------------------


class OfferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    convo_id: int
    listing_id: int
    buyer_username: str
    amount: float
    status: str
    created_at: datetime


class OfferPage(BaseModel):
    items: list[OfferRead]
    total: int
    limit: int
    offset: int


# --- Message -------------------------------------------------------------------


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    convo_id: int
    sender: str
    content: str
    kind: str | None
    delivery_status: str
    created_at: datetime


class MessagePage(BaseModel):
    items: list[MessageRead]
    total: int
    limit: int
    offset: int
