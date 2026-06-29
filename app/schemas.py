"""Request/response shapes (the API contract), decoupled from the tables.

Layer 1 ships the read + page envelopes for every entity. The inbound-SMS
request shape and any seller-facing create shapes are added in later layers as
the endpoints that need them appear.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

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
