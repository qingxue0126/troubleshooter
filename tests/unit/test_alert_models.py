"""Tests for AlertEvent."""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from app.domain.alert import AlertSeverity
from tests.conftest import make_alert


def test_alert_event_valid() -> None:
    alert = make_alert()
    assert alert.service_name == "gateway-service"
    assert alert.severity == AlertSeverity.WARNING


def test_alert_event_rejects_blank_service() -> None:
    with pytest.raises(ValidationError):
        make_alert(service_name="   ")


def test_alert_event_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        make_alert(occurred_at=datetime(2026, 7, 10, 12, 0, 0))


def test_alert_endpoint_must_start_with_slash() -> None:
    with pytest.raises(ValidationError):
        make_alert(endpoint="api/list")


def test_alert_labels_are_not_shared() -> None:
    first = make_alert()
    second = make_alert()
    first.labels["env"] = "prod"
    assert "env" not in second.labels
