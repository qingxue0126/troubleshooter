"""Tests for InvestigationSnapshot."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.domain.investigation import InvestigationStatus, TimelineEvent, TimelineEventType
from tests.conftest import make_snapshot, utc_now


def test_terminal_status_requires_finished_at() -> None:
    with pytest.raises(ValidationError):
        make_snapshot(status=InvestigationStatus.COMPLETED, finished_at=None)


def test_non_terminal_allows_no_finished_at() -> None:
    snapshot = make_snapshot(status=InvestigationStatus.PLANNING, finished_at=None)
    assert snapshot.finished_at is None


def test_exhausted_requires_human_review() -> None:
    finished = datetime(2026, 7, 10, 12, 5, 0, tzinfo=UTC)
    with pytest.raises(ValidationError):
        make_snapshot(
            status=InvestigationStatus.EXHAUSTED,
            finished_at=finished,
            requires_human_review=False,
        )


def test_retry_counts_cannot_be_negative() -> None:
    with pytest.raises(ValidationError):
        make_snapshot(format_retry_count=-1)


def test_mutable_fields_are_not_shared() -> None:
    event = TimelineEvent(
        event_type=TimelineEventType.ALERT_RECEIVED,
        timestamp=utc_now(),
        summary="received",
    )
    first = make_snapshot()
    second = make_snapshot()
    first.timeline.append(event)
    assert second.timeline == []
