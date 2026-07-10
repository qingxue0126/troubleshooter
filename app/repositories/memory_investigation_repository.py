"""In-memory investigation persistence for demo API."""

from __future__ import annotations

from threading import Lock

from app.domain.investigation import InvestigationSnapshot


class MemoryInvestigationRepository:
    """Thread-safe in-memory store for investigation snapshots."""

    def __init__(self) -> None:
        self._items: dict[str, InvestigationSnapshot] = {}
        self._lock = Lock()

    def save(self, snapshot: InvestigationSnapshot) -> None:
        with self._lock:
            self._items[snapshot.investigation_id] = snapshot

    def get(self, investigation_id: str) -> InvestigationSnapshot | None:
        with self._lock:
            return self._items.get(investigation_id)

    def list_all(self) -> list[InvestigationSnapshot]:
        with self._lock:
            return sorted(
                self._items.values(),
                key=lambda item: item.started_at,
                reverse=True,
            )
