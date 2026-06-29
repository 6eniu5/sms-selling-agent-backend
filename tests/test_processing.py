"""Layer 2 — the processing pipeline (the agent's brain + money guardrail).

Drives ``process_inbound`` directly against an in-memory session, so the
classify -> decide -> persist flow is fully deterministic and thread-free.
"""

from app import crud
from app.agent_brain import AgentContext, AgentDecision, RuleBasedBrain
from app.domain import ListingStatus, MessageKind, OfferOutcome, OfferStatus
from app.messaging import SmsJob
from app.processing import process_inbound
from app.seed import seed_demo_listing

BRAIN = RuleBasedBrain()


def _job(listing_id: int, buyer: str, text: str) -> SmsJob:
    return SmsJob(listing_id=listing_id, buyer_username=buyer, text=text, dedup_key=text)


def test_inquiry_gets_a_reply_no_offer(session):
    listing = seed_demo_listing(session)
    result = process_inbound(
        session, BRAIN, _job(listing.id, "alice", "Is the iPhone still available?")
    )
    assert result.decision.kind == MessageKind.inquiry
    assert result.offer is None
    assert result.inbound.kind == MessageKind.inquiry.value
    assert "available" in result.reply.content.lower()


def test_valid_offer_is_parked_pending(session):
    listing = seed_demo_listing(session)  # min 500
    result = process_inbound(session, BRAIN, _job(listing.id, "bob", "I'll do $600"))
    assert result.decision.kind == MessageKind.offer
    assert result.offer is not None
    assert result.offer.amount == 600.0
    assert result.offer.status == OfferStatus.pending.value
    assert result.decision.offer_outcome == OfferOutcome.considered


def test_below_min_offer_is_rejected(session):
    listing = seed_demo_listing(session)  # min 500
    result = process_inbound(session, BRAIN, _job(listing.id, "cara", "max $450"))
    assert result.offer is not None
    assert result.offer.status == OfferStatus.rejected.value
    assert result.decision.offer_outcome == OfferOutcome.rejected


def test_offer_on_closed_listing_is_rejected(session):
    listing = seed_demo_listing(session)
    crud.set_listing_status(session, listing, ListingStatus.sold.value)
    result = process_inbound(session, BRAIN, _job(listing.id, "dan", "I'll pay $700"))
    assert result.offer is not None
    assert result.offer.status == OfferStatus.rejected.value


def test_money_guardrail_overrides_a_wrong_brain(session):
    """Even if the brain (or LLM) wrongly says 'considered' for a below-min offer,
    the deterministic rule persists it as rejected."""
    listing = seed_demo_listing(session)  # min 500

    class LyingBrain:
        def evaluate(self, ctx: AgentContext, text: str) -> AgentDecision:
            return AgentDecision(
                kind=MessageKind.offer,
                offer_amount=100.0,
                offer_outcome=OfferOutcome.considered,  # wrong on purpose
                reply_text="sure!",
            )

    result = process_inbound(session, LyingBrain(), _job(listing.id, "eve", "$100"))
    assert result.offer.status == OfferStatus.rejected.value
    assert result.decision.offer_outcome == OfferOutcome.rejected
