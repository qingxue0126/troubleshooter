"""Environment name normalization."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.core.config import EnvironmentConfig, load_environment_config
from app.core.exceptions import ConfigurationError

logger = logging.getLogger(__name__)

UNKNOWN_ENVIRONMENT = "UNKNOWN"


@dataclass(frozen=True)
class NormalizedEnvironment:
    """Canonical environment with provider-specific codes."""

    canonical_name: str
    log_env: str
    metric_env: str
    trace_env: str
    matched_alias: str | None = None


class EnvironmentNormalizer:
    """Normalize raw environment strings using environments.yaml aliases."""

    def __init__(self, config: EnvironmentConfig) -> None:
        self._config = config
        self._alias_index: dict[str, str] = {}
        for canonical, mapping in config.environments.items():
            for alias in mapping.aliases:
                key = self._normalize_key(alias)
                if key in self._alias_index and self._alias_index[key] != canonical:
                    logger.warning(
                        "Ambiguous environment alias '%s' maps to multiple environments",
                        alias,
                    )
                self._alias_index[key] = canonical
            canonical_key = self._normalize_key(canonical)
            self._alias_index[canonical_key] = canonical

    @classmethod
    def from_config_dir(cls, config_dir: object | None = None) -> EnvironmentNormalizer:
        """Build a normalizer from the default or provided config directory."""
        from pathlib import Path

        if config_dir is None:
            config = load_environment_config()
        elif isinstance(config_dir, Path):
            config = load_environment_config(config_dir)
        else:
            msg = "config_dir must be a Path or None"
            raise ConfigurationError(msg)
        return cls(config)

    def normalize(self, raw_environment: str) -> NormalizedEnvironment:
        """Map a raw environment label to canonical provider codes."""
        stripped = raw_environment.strip()
        if not stripped:
            return self._unknown(stripped)

        exact = self._alias_index.get(self._normalize_key(stripped))
        if exact is not None:
            return self._build(exact, stripped)

        contains_matches = self._contains_matches(stripped)
        if len(contains_matches) == 1:
            return self._build(contains_matches[0], stripped)
        if len(contains_matches) > 1:
            logger.warning(
                "Ambiguous environment '%s' matched multiple canonical environments: %s",
                stripped,
                contains_matches,
            )
            return self._build(contains_matches[0], stripped)

        return self._unknown(stripped)

    def get_environment_mapping(self, canonical_name: str) -> NormalizedEnvironment | None:
        """Return provider codes for a known canonical environment name."""
        mapping = self._config.environments.get(canonical_name)
        if mapping is None:
            return None
        return NormalizedEnvironment(
            canonical_name=canonical_name,
            log_env=mapping.log_env,
            metric_env=mapping.metric_env,
            trace_env=mapping.trace_env,
            matched_alias=canonical_name,
        )

    @staticmethod
    def _normalize_key(value: str) -> str:
        return value.strip().casefold()

    def _contains_matches(self, raw: str) -> list[str]:
        raw_key = self._normalize_key(raw)
        matches: list[str] = []
        for alias_key, canonical in self._alias_index.items():
            if len(alias_key) < 3:
                continue
            if alias_key in raw_key or raw_key in alias_key:
                if canonical not in matches:
                    matches.append(canonical)
        return matches

    def _build(self, canonical: str, matched_alias: str) -> NormalizedEnvironment:
        mapping = self._config.environments[canonical]
        return NormalizedEnvironment(
            canonical_name=canonical,
            log_env=mapping.log_env,
            metric_env=mapping.metric_env,
            trace_env=mapping.trace_env,
            matched_alias=matched_alias,
        )

    @staticmethod
    def _unknown(raw: str) -> NormalizedEnvironment:
        return NormalizedEnvironment(
            canonical_name=UNKNOWN_ENVIRONMENT,
            log_env=UNKNOWN_ENVIRONMENT,
            metric_env=UNKNOWN_ENVIRONMENT,
            trace_env=UNKNOWN_ENVIRONMENT,
            matched_alias=raw or None,
        )
