"""Deterministic strategy selection without LLM involvement."""

from __future__ import annotations

from pathlib import Path

from app.domain.alert import AlertEvent
from app.domain.strategy import InvestigationStrategy
from app.strategies.loader import load_all_strategies


class StrategySelector:
    """Select the most appropriate investigation strategy for an alert."""

    def __init__(self, strategies: dict[str, InvestigationStrategy]) -> None:
        self._strategies = strategies
        self._fallback = strategies["generic_fallback"]
        self._by_alert_type: dict[str, InvestigationStrategy] = {}
        for strategy in strategies.values():
            if strategy.strategy_id == "generic_fallback":
                continue
            for alert_type in strategy.alert_types:
                self._by_alert_type[alert_type] = strategy

    @classmethod
    def from_config_dir(cls, config_dir: Path | None = None) -> StrategySelector:
        """Build a selector from YAML strategy files."""
        return cls(load_all_strategies(config_dir))

    def select(self, alert: AlertEvent) -> InvestigationStrategy:
        """Choose a strategy based on alert fields; fallback when unmatched."""
        direct = self._by_alert_type.get(alert.alert_type)
        if direct is not None:
            return direct

        label_hint = alert.labels.get("strategy_hint") or alert.labels.get("alert_type")
        if label_hint and label_hint in self._by_alert_type:
            return self._by_alert_type[label_hint]

        severity_hint = alert.labels.get("severity_strategy")
        if severity_hint and severity_hint in self._by_alert_type:
            return self._by_alert_type[severity_hint]

        return self._fallback

    def get_by_id(self, strategy_id: str) -> InvestigationStrategy | None:
        """Return a strategy by id."""
        return self._strategies.get(strategy_id)

    @property
    def fallback(self) -> InvestigationStrategy:
        return self._fallback
