"""Layer 3 — the LLM brain: prompt assembly, JSON parsing, and fallback.

No real network calls. A fake OpenAI-shaped client returns canned content so we
can assert parsing + resilience deterministically.
"""

import json
from types import SimpleNamespace

from app.agent_brain import AgentContext, LlmBrain, RuleBasedBrain, get_brain
from app.domain import MessageKind, OfferOutcome
from app.seed import seed_demo_listing


def _fake_client(content: str):
    """Mimic client.chat.completions.create(...).choices[0].message.content."""

    class _Completions:
        def __init__(self):
            self.last_kwargs = None

        def create(self, **kwargs):
            self.last_kwargs = kwargs
            message = SimpleNamespace(content=content)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    return SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))


def _ctx(session) -> AgentContext:
    listing = seed_demo_listing(session)
    return AgentContext(listing=listing, history=[])


def test_llm_brain_parses_offer_json(session):
    ctx = _ctx(session)
    content = json.dumps(
        {
            "kind": "offer",
            "offer_amount": 600,
            "offer_outcome": "considered",
            "reply_text": "Great — your $600 is in the running until close.",
        }
    )
    brain = LlmBrain(client=_fake_client(content), model="test", brief="BRIEF")
    decision = brain.evaluate(ctx, "I'll pay $600")
    assert decision.kind == MessageKind.offer
    assert decision.offer_amount == 600
    assert decision.offer_outcome == OfferOutcome.considered
    assert "600" in decision.reply_text


def test_llm_brain_builds_grounded_prompt(session):
    ctx = _ctx(session)
    ctx.history.append(("buyer", "hi"))
    ctx.history.append(("agent", "hello!"))
    content = json.dumps({"kind": "inquiry", "reply_text": "Yes, still available!"})
    client = _fake_client(content)
    brain = LlmBrain(client=client, model="test", brief="BRIEF")
    brain.evaluate(ctx, "is it available?")

    kwargs = client.chat.completions.last_kwargs
    msgs = kwargs["messages"]
    assert msgs[0]["role"] == "system"
    assert "iPhone 15 Pro" in msgs[0]["content"]  # listing facts injected
    assert msgs[1] == {"role": "user", "content": "hi"}  # history mapped
    assert msgs[2] == {"role": "assistant", "content": "hello!"}
    assert msgs[-1] == {"role": "user", "content": "is it available?"}
    assert kwargs["response_format"] == {"type": "json_object"}


def test_llm_brain_falls_back_on_bad_json(session):
    ctx = _ctx(session)
    brain = LlmBrain(client=_fake_client("not json at all"), model="test", brief="B")
    decision = brain.evaluate(ctx, "I can do $600")
    # Fallback rule brain still classifies + decides.
    assert decision.kind == MessageKind.offer
    assert decision.offer_outcome == OfferOutcome.considered


def test_get_brain_is_rule_based_without_key(session):
    # conftest clears KEY, so no LLM is constructed and no network is touched.
    assert isinstance(get_brain(), RuleBasedBrain)
