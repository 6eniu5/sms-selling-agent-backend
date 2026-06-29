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

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel

from .config import get_settings
from .domain import MessageKind, OfferOutcome
from .models import Listing
from .negotiation import evaluate_offer

logger = logging.getLogger(__name__)

_BRIEF_PATH = Path(__file__).parent / "prompts" / "scenario_brief.md"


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


def _load_brief() -> str:
    return _BRIEF_PATH.read_text(encoding="utf-8")


class LlmBrain:
    """OpenAI-backed brain. Builds a grounded prompt (scenario brief + the live
    listing facts + recent convo history), asks the model to classify, extract the
    offer amount, decide, and draft an SMS reply, then validates the JSON against
    ``AgentDecision``.

    Resilient by design: any failure (network, bad JSON, schema mismatch) falls
    back to the deterministic ``RuleBasedBrain`` so the agent always replies. The
    pipeline still re-validates offer money rules deterministically, so the LLM is
    never the sole authority on accept/reject."""

    def __init__(
        self,
        client: Any,
        model: str,
        brief: str | None = None,
        fallback: AgentBrain | None = None,
    ) -> None:
        self._client = client
        self._model = model
        self._brief = brief if brief is not None else _load_brief()
        self._fallback = fallback or RuleBasedBrain()

    def _system_prompt(self, listing: Listing) -> str:
        return (
            f"{self._brief}\n\n"
            "## The item you are selling right now\n"
            f"- Item: {listing.title}\n"
            f"- Description: {listing.description or 'n/a'}\n"
            f"- Minimum acceptable price: ${listing.min_price:,.0f}\n"
            f"- Auction status: {listing.status}\n"
            f"- Auction closes: {_format_close(listing.ends_at)}\n"
            "The auction started yesterday and is currently live.\n\n"
            "## Respond with ONLY a JSON object of this exact shape:\n"
            '{"kind": "inquiry" | "offer" | "other", '
            '"offer_amount": <number or null>, '
            '"offer_outcome": "considered" | "rejected" | null, '
            '"reply_text": "<short SMS reply, 1-2 sentences>"}\n'
            "offer_amount and offer_outcome are null unless kind is \"offer\"."
        )

    def _messages(self, ctx: AgentContext, text: str) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [
            {"role": "system", "content": self._system_prompt(ctx.listing)}
        ]
        for sender, content in ctx.history:
            role = "assistant" if sender == "agent" else "user"
            messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": text})
        return messages

    def evaluate(self, ctx: AgentContext, text: str) -> AgentDecision:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=self._messages(ctx, text),
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            payload = json.loads(response.choices[0].message.content)
            return AgentDecision.model_validate(payload)
        except Exception as exc:  # noqa: BLE001 - never let the agent go silent
            # Concise (not a full traceback): this can fire per-message on a bad
            # key or an outage, and the fallback keeps the agent responsive.
            logger.warning("LLM brain failed (%s); falling back to rules", exc)
            return self._fallback.evaluate(ctx, text)


def get_brain() -> AgentBrain:
    """Return the configured brain: the LLM when an OpenAI key is present,
    otherwise the deterministic rule brain (also used in tests / offline)."""
    settings = get_settings()
    if settings.openai_api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key)
            logger.info("Using LlmBrain (model=%s)", settings.openai_model)
            return LlmBrain(client=client, model=settings.openai_model)
        except Exception:  # noqa: BLE001
            logger.exception("Could not init LlmBrain; using rule-based brain")
    return RuleBasedBrain()
