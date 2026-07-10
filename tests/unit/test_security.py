"""Tests for security redaction utilities."""

from __future__ import annotations

from app.core.security import REDACTED_PLACEHOLDER, redact_mapping, redact_sensitive_text


def test_redacts_phone() -> None:
    text = "contact 13812345678 for details"
    assert REDACTED_PLACEHOLDER in redact_sensitive_text(text)
    assert "13812345678" not in redact_sensitive_text(text)


def test_redacts_email() -> None:
    text = "notify user@example.com please"
    result = redact_sensitive_text(text)
    assert "user@example.com" not in result
    assert REDACTED_PLACEHOLDER in result


def test_redacts_bearer_token() -> None:
    text = "Authorization: Bearer abc.def.ghi"
    result = redact_sensitive_text(text)
    assert "abc.def.ghi" not in result
    assert f"Bearer {REDACTED_PLACEHOLDER}" in result


def test_redacts_sensitive_mapping_keys() -> None:
    data = {"api_key": "secret-value", "service": "gateway"}
    result = redact_mapping(data)
    assert result["api_key"] == REDACTED_PLACEHOLDER
    assert result["service"] == "gateway"


def test_redacts_nested_values() -> None:
    data = {
        "user": {
            "email": "ops@example.com",
            "password": "plain-text",
        }
    }
    result = redact_mapping(data)
    assert result["user"]["password"] == REDACTED_PLACEHOLDER
    assert REDACTED_PLACEHOLDER in result["user"]["email"]


def test_redaction_does_not_mutate_input() -> None:
    original = {"token": "abc123", "nested": {"secret": "value"}}
    snapshot = {"token": "abc123", "nested": {"secret": "value"}}
    redact_mapping(original)
    assert original == snapshot


def test_normal_fields_remain_unchanged() -> None:
    data = {"service_name": "gateway-service", "alert_type": "interface_timeout"}
    result = redact_mapping(data)
    assert result == data
