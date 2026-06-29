"""Deterministic offer decisioning — the money-safety core.

The agent's *brain* (rule-based now, LLM in Layer 3) proposes an outcome, but
whether an offer is valid is decided here, deterministically, against the listing.
This is the guardrail the working agreement asks for: keep money/state decisions
deterministic, never solely trust the model.

Rule (from the design doc's state-flow notes):
    offer >= min price AND auction live -> considered (parked as pending)
    offer <  min price OR listing closed -> rejected (with a reason)

No negotiation/counter-offers in this scope; a valid offer is simply held as
pending until the auction closes (close/winner-selection is a later slice).
"""

from dataclasses import dataclass

from .domain import ListingStatus, OfferOutcome, OfferStatus
from .models import Listing


@dataclass(frozen=True)
class OfferEvaluation:
    outcome: OfferOutcome
    reason: str


def evaluate_offer(amount: float, listing: Listing) -> OfferEvaluation:
    """Pure function: is this offer valid for this listing right now?"""
    if listing.status != ListingStatus.active.value:
        return OfferEvaluation(
            OfferOutcome.rejected,
            "the item is no longer available",
        )
    if amount < listing.min_price:
        return OfferEvaluation(
            OfferOutcome.rejected,
            f"it is below the minimum the seller will accept (${listing.min_price:,.0f})",
        )
    return OfferEvaluation(
        OfferOutcome.considered,
        "it meets the minimum and is in the running until the auction closes",
    )


def outcome_to_status(outcome: OfferOutcome) -> str:
    """Map an agent verdict onto the persisted Offer lifecycle status."""
    return (
        OfferStatus.pending.value
        if outcome == OfferOutcome.considered
        else OfferStatus.rejected.value
    )
