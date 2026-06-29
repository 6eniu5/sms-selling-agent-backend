"""Layer 2 — the in-memory messaging system (queue dedup + worker drain).

The worker test stands up its own StaticPool SQLite engine so it can share data
across the (synchronous) worker call, mirroring how the real worker opens its own
session per job.
"""

from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app import crud
from app.agent_brain import RuleBasedBrain
from app.messaging import SmsJob, SmsQueue, SmsWorker
from app.processing import process_inbound
from app.seed import seed_demo_listing


def test_queue_drops_duplicate_delivery():
    q = SmsQueue()
    job = SmsJob(listing_id=1, buyer_username="alice", text="hi", dedup_key="sid-1")
    dup = SmsJob(listing_id=1, buyer_username="alice", text="hi", dedup_key="sid-1")
    assert q.enqueue(job) is True
    assert q.enqueue(dup) is False  # same provider message id -> dropped
    assert q.depth() == 1


def test_worker_processes_one_job_end_to_end():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        listing = seed_demo_listing(s)
        listing_id = listing.id

    q = SmsQueue()
    brain = RuleBasedBrain()
    worker = SmsWorker(
        q,
        lambda: Session(engine),
        lambda session, job: process_inbound(session, brain, job),
    )
    q.enqueue(
        SmsJob(
            listing_id=listing_id,
            buyer_username="bob",
            text="I'll do $650",
            dedup_key="sid-2",
        )
    )

    assert worker.run_once() is True
    assert worker.run_once() is False  # queue now empty

    with Session(engine) as s:
        convos, _ = crud.list_convos(s, listing_id=listing_id)
        assert len(convos) == 1
        msgs, mtotal = crud.list_messages(s, convos[0].id)
        offers, ototal = crud.list_offers(s, listing_id=listing_id)
        assert mtotal == 2  # inbound buyer msg + agent reply
        assert ototal == 1 and offers[0].amount == 650.0
