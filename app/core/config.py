"""Application configuration loading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.exceptions import ConfigurationError
from app.core.execution_policy import ExecutionPolicy, load_execution_policy
from app.domain.strategy import InvestigationStrategy


class EnvironmentMapping(BaseModel):
    """Maps environment aliases to provider-specific environment codes."""

    aliases: list[str]
    log_env: str
    metric_env: str
    trace_env: str


class EnvironmentConfig(BaseModel):
    """Root schema for environments.yaml."""

    environments: dict[str, EnvironmentMapping]


class AppSettings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_prefix="TROUBLESHOOTER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Troubleshooter"
    app_env: Literal["local", "test", "production"] = "local"
    log_level: str = "INFO"
    config_dir: Path = Path("configs")

    @property
    def execution_policy(self) -> ExecutionPolicy:
        """Execution policy loaded from TROUBLESHOOTER_* env vars."""
        return load_execution_policy()


def load_yaml_file(path: Path) -> dict[str, Any]:
    """Load a YAML file and return its root mapping."""
    if not path.exists():
        msg = f"Configuration file not found: {path}"
        raise ConfigurationError(msg)

    try:
        raw = path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        msg = f"Failed to parse YAML configuration: {path}"
        raise ConfigurationError(msg) from exc
    except OSError as exc:
        msg = f"Failed to read configuration file: {path}"
        raise ConfigurationError(msg) from exc

    if not isinstance(data, dict):
        msg = f"YAML root must be a mapping: {path}"
        raise ConfigurationError(msg)

    return data


def load_environment_config(config_dir: Path | None = None) -> EnvironmentConfig:
    """Load and validate environments.yaml."""
    base = config_dir or get_settings().config_dir
    data = load_yaml_file(base / "environments.yaml")
    return EnvironmentConfig.model_validate(data)


def load_strategy_file(path: Path) -> InvestigationStrategy:
    """Load and validate a single strategy YAML file."""
    data = load_yaml_file(path)
    return InvestigationStrategy.model_validate(data)


def load_generic_fallback_strategy(config_dir: Path | None = None) -> InvestigationStrategy:
    """Load the generic fallback investigation strategy."""
    base = config_dir or get_settings().config_dir
    return load_strategy_file(base / "strategies" / "generic_fallback.yaml")


@lru_cache
def get_settings() -> AppSettings:
    """Return cached application settings."""
    return AppSettings()
