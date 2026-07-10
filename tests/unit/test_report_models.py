"""Tests for InvestigationReport."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.domain.report import MetricRow
from tests.conftest import make_report


def test_report_requires_human_confirmation() -> None:
    report = make_report()
    assert report.requires_human_confirmation is True


def test_report_rejects_false_human_confirmation() -> None:
    with pytest.raises(ValidationError):
        make_report(requires_human_confirmation=False)


def test_report_requires_key_evidence() -> None:
    with pytest.raises(ValidationError):
        make_report(key_evidence=[])


def test_metric_row_requires_evidence_id() -> None:
    with pytest.raises(ValidationError):
        MetricRow(
            metric_name="service_qps",
            value=100,
            unit="req/s",
            time_range="last 30m",
            evidence_id="   ",
        )
