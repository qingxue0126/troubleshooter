"""Structured logging configuration."""

from __future__ import annotations

import logging
from typing import cast

import structlog
from structlog.typing import EventDict, FilteringBoundLogger, WrappedLogger

from app.core.security import redact_mapping, redact_sensitive_text


def _redact_event(
    _logger: WrappedLogger,
    _method: str,
    event_dict: EventDict,
) -> EventDict:
    """Structlog processor that redacts sensitive values before emission."""
    redacted: EventDict = {}
    for key, value in event_dict.items():
        if isinstance(value, str):
            redacted[key] = redact_sensitive_text(value)
        elif isinstance(value, dict):
            redacted[key] = redact_mapping(value)
        elif isinstance(value, list):
            redacted[key] = [
                redact_sensitive_text(item) if isinstance(item, str) else item for item in value
            ]
        else:
            redacted[key] = value
    return redacted


def configure_logging(log_level: str) -> None:
    """Configure JSON structured logging with redaction."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_event,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> FilteringBoundLogger:
    """Return a named structured logger."""
    return cast(FilteringBoundLogger, structlog.get_logger(name))
