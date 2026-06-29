"""Layer 2 — the HTTP surface: inbound SMS producer + read endpoints.

The worker thread does not run under the test client (it's gated on
AUTO_CREATE_TABLES), so these assert the *producer/transport* contract: the SMS is
accepted onto the queue, duplicates are recognized, and the read endpoints work.
The processing brain is covered separately in test_processing.py.
"""

import pytest

from app.messaging import sms_queue
from app.seed import seed_demo_listing


@pytest.fixture(autouse=True)
def _reset_queue():
    """The queue is a process singleton; reset its dedup memory between tests."""
    sms_queue._seen.clear()
    while not sms_queue._q.empty():
        sms_queue._q.get_nowait()
    yield


def test_inbound_sms_is_accepted_onto_queue(client, session):
    listing = seed_demo_listing(session)
    res = client.post(
        "/api/sms/inbound",
        json={"buyer_username": "alice", "text": "Is it available?"},
    )
    assert res.status_code == 202
    body = res.json()
    assert body["accepted"] is True
    assert body["deduplicated"] is False
    assert body["listing_id"] == listing.id
    assert body["queue_depth"] == 1


def test_duplicate_sms_is_deduplicated(client, session):
    seed_demo_listing(session)
    payload = {
        "buyer_username": "bob",
        "text": "I'll do $600",
        "client_message_id": "sid-42",
    }
    first = client.post("/api/sms/inbound", json=payload)
    second = client.post("/api/sms/inbound", json=payload)
    assert first.json()["accepted"] is True
    assert second.json()["accepted"] is False
    assert second.json()["deduplicated"] is True


def test_inbound_rejects_blank_text(client, session):
    seed_demo_listing(session)
    res = client.post("/api/sms/inbound", json={"buyer_username": "a", "text": ""})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_inbound_404_when_no_listing(client):
    res = client.post(
        "/api/sms/inbound", json={"buyer_username": "a", "text": "hello"}
    )
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "http_error"


def test_read_endpoints(client, session):
    listing = seed_demo_listing(session)
    listings = client.get("/api/listings")
    assert listings.status_code == 200
    assert listings.json()["total"] == 1

    got = client.get(f"/api/listings/{listing.id}")
    assert got.status_code == 200
    assert got.json()["title"] == "iPhone 15 Pro"

    missing = client.get("/api/listings/999999")
    assert missing.status_code == 404

    convos = client.get("/api/convos")
    assert convos.status_code == 200
    assert convos.json()["total"] == 0
