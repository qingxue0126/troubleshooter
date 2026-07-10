"""Base exceptions for Troubleshooter."""

from __future__ import annotations


class TroubleshooterError(Exception):
    """Base exception for all application errors."""


class ConfigurationError(TroubleshooterError):
    """Raised when configuration files or settings are invalid or missing."""


class DomainValidationError(TroubleshooterError):
    """Raised when domain invariants are violated outside Pydantic validation."""


class SecurityViolationError(TroubleshooterError):
    """Raised when a security policy is violated."""


class ToolExecutionError(TroubleshooterError):
    """Raised when a tool execution fails in an unexpected way."""


class ProviderError(TroubleshooterError):
    """Raised when an external data provider fails."""
