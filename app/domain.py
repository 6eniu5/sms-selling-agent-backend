"""Domain state as data.

Per our working agreement: statuses are stored as plain strings on the tables,
with the set of valid values *and* the legal transitions kept here in code. This
keeps the lifecycle of a Listing and an Offer explicit and testable, and gives us
one place to reason about "what can happen next" without scattering string
literals across the codebase.

Lifecycles (from the design docs):
    Listing:  active -> {sold, expired}
    Offer:    pending -> {accepted, rejected, expired}
"""

from enum import Enum


class ListingStatus(str, Enum):
    active = "active"
    expired = "expired"
    sold = "sold"


class OfferStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    rejected = "rejected"
    expired = "expired"


class MessageSender(str, Enum):
    """Who authored a message in a convo thread."""

    buyer = "buyer"
    agent = "agent"


class DeliveryStatus(str, Enum):
    """Simulated SMS delivery state for a message."""

    queued = "queued"
    delivered = "delivered"
    failed = "failed"


class MessageKind(str, Enum):
    """Classification of an inbound buyer message. Set after the agent reads it
    (deterministically or via the LLM in a later layer)."""

    inquiry = "inquiry"
    offer = "offer"
    other = "other"


class OfferOutcome(str, Enum):
    """The agent's verdict on an offer. ``considered`` means valid (>= min price,
    auction live) and parked as a pending bid until the auction closes;
    ``rejected`` means invalid (below min, or the listing is no longer active)."""

    considered = "considered"
    rejected = "rejected"


# --- Transition maps: status -> set of statuses it may move to -----------------

LISTING_TRANSITIONS: dict[ListingStatus, set[ListingStatus]] = {
    ListingStatus.active: {ListingStatus.sold, ListingStatus.expired},
    ListingStatus.sold: set(),
    ListingStatus.expired: set(),
}

OFFER_TRANSITIONS: dict[OfferStatus, set[OfferStatus]] = {
    OfferStatus.pending: {
        OfferStatus.accepted,
        OfferStatus.rejected,
        OfferStatus.expired,
    },
    OfferStatus.accepted: set(),
    OfferStatus.rejected: set(),
    OfferStatus.expired: set(),
}


def can_transition_listing(current: str, target: str) -> bool:
    return ListingStatus(target) in LISTING_TRANSITIONS[ListingStatus(current)]


def can_transition_offer(current: str, target: str) -> bool:
    return OfferStatus(target) in OFFER_TRANSITIONS[OfferStatus(current)]
