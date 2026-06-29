"""The inbound-SMS processing pipeline — what the worker runs per message.

One pure-ish function, ``process_inbound``, that takes a session + brain + job and:
  1. resolves the listing and gets-or-creates the buyer's convo thread,
  2. persists the inbound buyer message (marked delivered),
  3. asks the brain to classify + decide + draft a reply,
  4. if it's an offer, **re-validates the verdict deterministically** (never trust
     the brain on money) and persists an Offer with the right lifecycle status,
  5. persists the agent's outbound reply (marked delivered).

Keeping all persistence here (not in the HTTP layer) means the same logic runs
whether triggered by the queue worker or called directly in a test.
"""

from dataclasses import dataclass

from sqlmodel import Session

from . import crud
from .agent_brain import AgentBrain, AgentContext, AgentDecision
from .domain import DeliveryStatus, MessageKind, MessageSender
from .messaging import SmsJob
from .models import Convo, Message, Offer
from .negotiation import evaluate_offer, outcome_to_status


@dataclass
class ProcessResult:
    convo: Convo
    inbound: Message
    reply: Message
    decision: AgentDecision
    offer: Offer | None


def _build_context(session: Session, listing, convo_id: int) -> AgentContext:
    history_rows, _ = crud.list_messages(session, convo_id, limit=20)
    history = [(m.sender, m.content) for m in history_rows]
    return AgentContext(listing=listing, history=history)


def process_inbound(session: Session, brain: AgentBrain, job: SmsJob) -> ProcessResult:
    listing = crud.get_listing(session, job.listing_id)
    if listing is None:
        raise ValueError(f"listing {job.listing_id} not found")

    convo = crud.get_or_create_convo(session, listing.id, job.buyer_username)

    # Build context from PRIOR turns, then persist the current inbound message.
    ctx = _build_context(session, listing, convo.id)
    inbound = crud.create_message(
        session,
        convo_id=convo.id,
        sender=MessageSender.buyer.value,
        content=job.text,
        delivery_status=DeliveryStatus.delivered.value,
    )

    decision = brain.evaluate(ctx, job.text)
    crud.set_message_kind(session, inbound, MessageKind(decision.kind))

    offer: Offer | None = None
    if decision.kind == MessageKind.offer and decision.offer_amount is not None:
        # Guardrail: the brain proposes, the deterministic rule disposes. Even if
        # the brain said "considered", an amount below min or a closed listing is
        # rejected here.
        verdict = evaluate_offer(decision.offer_amount, listing)
        offer = crud.create_offer(
            session,
            convo_id=convo.id,
            listing_id=listing.id,
            buyer_username=job.buyer_username,
            amount=decision.offer_amount,
            status=outcome_to_status(verdict.outcome),
        )
        # Keep the decision record honest if the brain disagreed with the rule.
        if decision.offer_outcome != verdict.outcome:
            decision = decision.model_copy(update={"offer_outcome": verdict.outcome})

    reply = crud.create_message(
        session,
        convo_id=convo.id,
        sender=MessageSender.agent.value,
        content=decision.reply_text,
        kind=None,
        delivery_status=DeliveryStatus.delivered.value,
    )

    return ProcessResult(
        convo=convo,
        inbound=inbound,
        reply=reply,
        decision=decision,
        offer=offer,
    )


__all__ = ["ProcessResult", "process_inbound"]
