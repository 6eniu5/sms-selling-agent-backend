"""Layer 1 — entities, persistence, and lifecycle rules.

These exercise crud + the state-transition maps directly against an in-memory
SQLite session (no HTTP yet). Endpoints arrive in Layer 2.
"""

import pytest

from app import crud
from app.domain import (
    ListingStatus,
    MessageKind,
    MessageSender,
    OfferStatus,
    can_transition_listing,
    can_transition_offer,
)
from app.seed import seed_demo_listing


def test_seed_creates_one_live_listing(session):
    listing = seed_demo_listing(session)
    assert listing is not None
    assert listing.id > 0
    assert listing.title == "iPhone 15 Pro"
    assert listing.min_price == 500.0
    assert listing.status == ListingStatus.active.value
    # Started yesterday, 7-day auction -> still live.
    assert listing.starts_at < listing.ends_at


def test_seed_is_idempotent(session):
    first = seed_demo_listing(session)
    assert first is not None
    again = seed_demo_listing(session)
    assert again is None
    rows, total = crud.list_listings(session)
    assert total == 1


def test_get_or_create_convo_is_unique_per_buyer(session):
    listing = seed_demo_listing(session)
    a1 = crud.get_or_create_convo(session, listing.id, "alice")
    a2 = crud.get_or_create_convo(session, listing.id, "alice")
    bob = crud.get_or_create_convo(session, listing.id, "bob")
    assert a1.id == a2.id  # same buyer -> same thread
    assert bob.id != a1.id  # different buyer -> different thread


def test_message_and_offer_round_trip(session):
    listing = seed_demo_listing(session)
    convo = crud.get_or_create_convo(session, listing.id, "alice")

    msg = crud.create_message(
        session,
        convo_id=convo.id,
        sender=MessageSender.buyer.value,
        content="I can do $550",
    )
    crud.set_message_kind(session, msg, MessageKind.offer)

    crud.create_offer(
        session,
        convo_id=convo.id,
        listing_id=listing.id,
        buyer_username="alice",
        amount=550.0,
        status=OfferStatus.pending.value,
    )

    msgs, mtotal = crud.list_messages(session, convo.id)
    offers, ototal = crud.list_offers(session, listing.id)
    assert mtotal == 1 and msgs[0].kind == MessageKind.offer.value
    assert ototal == 1 and offers[0].amount == 550.0
    assert offers[0].status == OfferStatus.pending.value


def test_offer_transitions_are_enforced(session):
    listing = seed_demo_listing(session)
    convo = crud.get_or_create_convo(session, listing.id, "alice")
    offer = crud.create_offer(
        session,
        convo_id=convo.id,
        listing_id=listing.id,
        buyer_username="alice",
        amount=550.0,
        status=OfferStatus.pending.value,
    )
    # Legal: pending -> accepted.
    crud.set_offer_status(session, offer, OfferStatus.accepted.value)
    assert offer.status == OfferStatus.accepted.value
    # Illegal: accepted is terminal.
    with pytest.raises(ValueError):
        crud.set_offer_status(session, offer, OfferStatus.rejected.value)


def test_transition_helpers():
    assert can_transition_listing("active", "sold")
    assert not can_transition_listing("sold", "active")
    assert can_transition_offer("pending", "rejected")
    assert not can_transition_offer("rejected", "accepted")
