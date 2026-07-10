"""Tests for strategy and plan models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.strategy import InvestigationStrategy, ToolCall, ToolRound, TracePolicy
from tests.conftest import make_plan


def test_strategy_allowed_tools_not_empty() -> None:
    with pytest.raises(ValidationError):
        InvestigationStrategy(
            strategy_id="empty_tools",
            alert_types=["unknown"],
            allowed_tools=[],
        )


def test_plan_rejects_supplementary_in_round_one() -> None:
    with pytest.raises(ValidationError):
        make_plan(
            round_one_tools=[
                ToolCall(
                    tool_name="query_trace",
                    parameters={"trace_id": "abc"},
                    round=ToolRound.SUPPLEMENTARY,
                )
            ]
        )


def test_strategy_deduplicates_allowed_tools() -> None:
    strategy = InvestigationStrategy(
        strategy_id="dedup",
        alert_types=["test"],
        allowed_tools=["query_logs", "query_logs", "query_metrics"],
    )
    assert strategy.allowed_tools == ["query_logs", "query_metrics"]


def test_strategy_confidence_penalty_range() -> None:
    with pytest.raises(ValidationError):
        InvestigationStrategy(
            strategy_id="bad_penalty",
            alert_types=["test"],
            allowed_tools=["query_logs"],
            confidence_penalty=1.5,
        )


def test_generic_fallback_trace_policy() -> None:
    strategy = InvestigationStrategy(
        strategy_id="generic_fallback",
        allowed_tools=["query_logs"],
        trace_policy=TracePolicy.CONDITIONAL,
    )
    assert strategy.trace_policy == TracePolicy.CONDITIONAL
