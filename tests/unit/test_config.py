"""Tests for configuration loading."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.core.config import (
    load_environment_config,
    load_generic_fallback_strategy,
    load_yaml_file,
)
from app.core.exceptions import ConfigurationError


def test_load_valid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "valid.yaml"
    path.write_text("key: value\n", encoding="utf-8")
    data = load_yaml_file(path)
    assert data == {"key": "value"}


def test_missing_yaml_raises_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        load_yaml_file(tmp_path / "missing.yaml")


def test_non_mapping_yaml_raises_configuration_error(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- item\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="mapping"):
        load_yaml_file(path)


def test_invalid_yaml_preserves_cause(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("key: [unclosed\n", encoding="utf-8")
    with pytest.raises(ConfigurationError) as exc_info:
        load_yaml_file(path)
    assert exc_info.value.__cause__ is not None


def test_environment_config_loads() -> None:
    config = load_environment_config(Path("configs"))
    assert "production" in config.environments
    assert "prod" in config.environments["production"].aliases


def test_generic_fallback_strategy_loads() -> None:
    strategy = load_generic_fallback_strategy(Path("configs"))
    assert strategy.strategy_id == "generic_fallback"
    assert "query_logs" in strategy.allowed_tools
    assert strategy.confidence_penalty == 0.2


def test_write_roundtrip_yaml(tmp_path: Path) -> None:
    path = tmp_path / "sample.yaml"
    payload = {"nested": {"value": 1}}
    path.write_text(yaml.dump(payload), encoding="utf-8")
    assert load_yaml_file(path)["nested"]["value"] == 1
