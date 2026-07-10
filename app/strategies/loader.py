"""Investigation strategy loading."""

from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings, load_strategy_file, load_yaml_file
from app.core.exceptions import ConfigurationError
from app.domain.strategy import InvestigationStrategy


def load_all_strategies(config_dir: Path | None = None) -> dict[str, InvestigationStrategy]:
    """Load and validate all strategy YAML files under configs/strategies."""
    base = config_dir or get_settings().config_dir
    strategies_dir = base / "strategies"
    if not strategies_dir.exists():
        msg = f"Strategies directory not found: {strategies_dir}"
        raise ConfigurationError(msg)

    by_id: dict[str, InvestigationStrategy] = {}
    alert_type_index: dict[str, str] = {}

    for path in sorted(strategies_dir.glob("*.yaml")):
        strategy = load_strategy_file(path)
        if strategy.strategy_id in by_id:
            msg = f"Duplicate strategy_id '{strategy.strategy_id}' in {path.name}"
            raise ConfigurationError(msg)
        by_id[strategy.strategy_id] = strategy

        for alert_type in strategy.alert_types:
            if alert_type in alert_type_index:
                previous = alert_type_index[alert_type]
                msg = (
                    f"Duplicate alert_type '{alert_type}' mapped by "
                    f"'{previous}' and '{strategy.strategy_id}'"
                )
                raise ConfigurationError(msg)
            alert_type_index[alert_type] = strategy.strategy_id

    if "generic_fallback" not in by_id:
        msg = "Required strategy 'generic_fallback' is missing"
        raise ConfigurationError(msg)

    return by_id


def load_services_config(config_dir: Path | None = None) -> dict[str, object]:
    """Load raw services.yaml for tests or tooling."""
    base = config_dir or get_settings().config_dir
    return load_yaml_file(base / "services.yaml")
