"""Service access configuration and endpoint/tool whitelists."""

from __future__ import annotations

from fnmatch import fnmatch

from pydantic import BaseModel, Field, field_validator

from app.core.config import load_yaml_file
from app.core.exceptions import ConfigurationError, SecurityViolationError
from app.core.security import SecurityPolicy
from app.domain.strategy import InvestigationStrategy


class ServiceConfig(BaseModel):
    """Per-service allowed tools and endpoint patterns."""

    allowed_tools: list[str]
    allowed_endpoints: list[str] = Field(default_factory=list)

    @field_validator("allowed_tools")
    @classmethod
    def tools_not_empty(cls, value: list[str]) -> list[str]:
        if not value:
            msg = "allowed_tools must not be empty"
            raise ValueError(msg)
        return value


class ServiceAccessConfig(BaseModel):
    """Root schema for services.yaml."""

    services: dict[str, ServiceConfig]


class ServiceAccessRegistry:
    """Resolve service, endpoint, and tool access rules."""

    def __init__(self, config: ServiceAccessConfig) -> None:
        self._config = config
        self._security = SecurityPolicy()

    @classmethod
    def from_config_dir(cls, config_dir: object | None = None) -> ServiceAccessRegistry:
        from pathlib import Path

        from app.core.config import get_settings

        base = config_dir if isinstance(config_dir, Path) else get_settings().config_dir
        data = load_yaml_file(base / "services.yaml")
        return cls(ServiceAccessConfig.model_validate(data))

    def get_service_config(self, service_name: str) -> ServiceConfig | None:
        """Return service configuration when the service is registered."""
        return self._config.services.get(service_name)

    def is_service_allowed(self, service_name: str) -> bool:
        """Return whether the service exists in the registry."""
        return service_name in self._config.services

    def get_allowed_tools(self, service_name: str) -> list[str]:
        """Return allowed tools for a service."""
        config = self.get_service_config(service_name)
        if config is None:
            return []
        return list(config.allowed_tools)

    def is_endpoint_allowed(self, service_name: str, endpoint: str | None) -> bool:
        """Validate endpoint against service whitelist and security policy."""
        self._security.validate_endpoint_for_errors_query(endpoint)
        if endpoint is None:
            return False
        config = self.get_service_config(service_name)
        if config is None:
            return False
        if not config.allowed_endpoints:
            return True
        return any(self._endpoint_matches(endpoint, pattern) for pattern in config.allowed_endpoints)

    def resolve_allowed_tools(
        self,
        service_name: str,
        strategy: InvestigationStrategy,
    ) -> list[str]:
        """Return intersection of service and strategy tool whitelists."""
        service_tools = set(self.get_allowed_tools(service_name))
        strategy_tools = set(strategy.allowed_tools)
        if not service_tools:
            return sorted(strategy_tools)
        return sorted(service_tools & strategy_tools)

    @staticmethod
    def _endpoint_matches(endpoint: str, pattern: str) -> bool:
        normalized = endpoint.strip()
        if pattern.endswith("*"):
            prefix = pattern[:-1]
            return normalized.startswith(prefix)
        return fnmatch(normalized, pattern)

    def assert_endpoint_allowed(self, service_name: str, endpoint: str | None) -> None:
        """Raise SecurityViolationError when endpoint is not allowed."""
        try:
            self._security.validate_endpoint_for_errors_query(endpoint)
        except SecurityViolationError:
            raise
        if endpoint is not None and not self.is_endpoint_allowed(service_name, endpoint):
            msg = f"Endpoint '{endpoint}' is not allowed for service '{service_name}'"
            raise SecurityViolationError(msg)
