"""Tests for Evidence."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.evidence import EvidenceSource, EvidenceType
from tests.conftest import make_evidence, utc_now


def test_realtime_evidence_requires_observed_at() -> None:
    with pytest.raises(ValidationError):
        make_evidence(observed_at=None)


def test_history_source_requires_historical_type() -> None:
    with pytest.raises(ValidationError):
        make_evidence(
            source=EvidenceSource.HISTORY,
            evidence_type=EvidenceType.REALTIME,
            observed_at=None,
        )


def test_historical_type_requires_history_source() -> None:
    with pytest.raises(ValidationError):
        make_evidence(
            source=EvidenceSource.LOG,
            evidence_type=EvidenceType.HISTORICAL,
            observed_at=utc_now(),
        )


def test_derived_evidence_requires_supporting_ids() -> None:
    with pytest.raises(ValidationError):
        make_evidence(
            source=EvidenceSource.LOG,
            evidence_type=EvidenceType.DERIVED,
            observed_at=utc_now(),
            supporting_evidence_ids=[],
        )


def test_evidence_confidence_range() -> None:
    with pytest.raises(ValidationError):
        make_evidence(confidence=1.5)
