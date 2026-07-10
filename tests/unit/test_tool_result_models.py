"""Tests for ToolResult."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.domain.tool_result import ToolStatus
from tests.conftest import make_tool_result, utc_now


def test_tool_result_valid() -> None:
    result = make_tool_result()
    assert result.status == ToolStatus.SUCCESS
    assert result.duration_ms == 2000


def test_tool_result_rejects_negative_duration() -> None:
    with pytest.raises(ValidationError):
        make_tool_result(duration_ms=-1)


def test_tool_result_rejects_finished_before_started() -> None:
    started = utc_now()
    finished = datetime(2026, 7, 10, 11, 59, 0, tzinfo=UTC)
    with pytest.raises(ValidationError):
        make_tool_result(started_at=started, finished_at=finished)


def test_tool_result_deduplicates_evidence_ids() -> None:
    result = make_tool_result(evidence_ids=["ev-1", "ev-2", "ev-1"])
    assert result.evidence_ids == ["ev-1", "ev-2"]
