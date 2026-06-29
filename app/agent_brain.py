"""The agent's 'brain' behind a small swappable interface.

``process_inbound`` (in ``app/processing.py``) calls a brain to turn an inbound
SMS into a structured decision: is it an inquiry or an offer, how much, what's the
verdict, and what should we text back. Today the only implementation is
deterministic (``RuleBasedBrain``). In Layer 3 an ``LlmBrain`` will sit alongside
it and ``get_brain()`` will choose based on config — the pipeline never changes.

The decision is returned as a validated Pydantic model so that whatever produces
it (rules or an LLM) is held to the same contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel

from .domain import MessageKind, OfferOutcome
from .models import Listing
from .negotiation import evaluate_offer


@dataclass(frozen=True)
class AgentContext:
    """Everything the brain may look at to decide. Built from the listing (and,
    in Layer 3, the scenario brief + convo history)."""

    listing: Listing
    history: list[tuple[str, str]]  # (sender, content), oldest first


class AgentDecision(BaseModel):
    """The brain's structured verdict on one inbound message. Validated before we
    act on it, regardless of whether rules or an LLM produced it."""

    kind: MessageKind
    offer_amount: float | None = None
    offer_outcome: OfferOutcome | None = None
    reply_text: str


class AgentBrain(Protocol):
    def evaluate(self, ctx: AgentContext, text: str) -> AgentDecision: ...


# Deliberately conservative: the fallback only treats a `$`-prefixed number as an
# offer, so product names like "iPhone 15 Pro" aren't read as a $15 bid. The LLM
# (Layer 3) handles the fuzzy cases ("I'll do 450", "four fifty").
_PRICE_RE = re.compile(r"\$\s*(\d{1,7}(?:\.\d{1,2})?)")


def _format_close(ends_at: datetime) -> str:
    return ends_at.strftime("%b %d %H:%M UTC")


class RuleBasedBrain:
    """Deterministic stand-in for the LLM. Heuristic: a price-looking number means
    an offer, otherwise it's treated as an inquiry. The accept/reject verdict and
    reply come straight from the deterministic rule. Replaced by the LLM in
    Layer 3; kept as a test/offline fallback."""

    def evaluate(self, ctx: AgentContext, text: str) -> AgentDecision:
        listing = ctx.listing
        match = _PRICE_RE.search(text)
        if match is None:
            return AgentDecision(
                kind=MessageKind.inquiry,
                reply_text=(
                    f"Yes, the {listing.title} is still available. It's an auction "
                    f"(min ${listing.min_price:,.0f}) closing {_format_close(listing.ends_at)}. "
                    f"Reply with your offer."
                ),
            )

        amount = float(match.group(1))
        verdict = evaluate_offer(amount, listing)
        if verdict.outcome == OfferOutcome.considered:
            reply = (
                f"Thanks — your offer of ${amount:,.0f} is in the running. The auction "
                f"closes {_format_close(listing.ends_at)} and we'll confirm the winner then."
            )
        else:
            reply = (
                f"Thanks for the offer of ${amount:,.0f}, but {verdict.reason}. "
                f"Feel free to send a higher offer before {_format_close(listing.ends_at)}."
            )
        return AgentDecision(
            kind=MessageKind.offer,
            offer_amount=amount,
            offer_outcome=verdict.outcome,
            reply_text=reply,
        )


def get_brain() -> AgentBrain:
    """Return the configured brain. Layer 3 will switch to the LLM here when a key
    is present; for now it is always the deterministic rule brain."""
    return RuleBasedBrain()
