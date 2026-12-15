from __future__ import annotations

import sys
import types
from typing import Any

import pytest
from writai.fixtures import load_decision_v18
from writai.llm import DecisionExtractionCandidate, EvidenceSpan
from writai.llm.anthropic_adapter import AnthropicDecisionExtractor


class _FakeMessages:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    # Mirrors the keyword-only signature of anthropic 2's Messages.create, which no
    # longer accepts sampling parameters such as `temperature`.
    def create(
        self,
        *,
        max_tokens: int,
        messages: list[dict[str, Any]],
        model: str,
    ) -> Any:
        self.calls.append({"max_tokens": max_tokens, "messages": messages, "model": model})
        return types.SimpleNamespace(content=[types.SimpleNamespace(text=self.reply)])


def test_extract_sends_only_arguments_the_sdk_accepts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = DecisionExtractionCandidate(
        mutation=load_decision_v18(),
        evidence_spans=[EvidenceSpan(start=0, end=7, text="exports")],
    )
    messages = _FakeMessages(candidate.model_dump_json())

    class _FakeAnthropic:
        def __init__(self, *, api_key: str) -> None:
            assert api_key == "test-key"
            self.messages = messages

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=_FakeAnthropic))

    extractor = AnthropicDecisionExtractor(api_key="test-key", model="test-model")
    result = extractor.extract("exports must be admin-only")

    assert result == candidate
    assert len(messages.calls) == 1
    assert messages.calls[0]["model"] == "test-model"
    assert "exports must be admin-only" in messages.calls[0]["messages"][0]["content"]
