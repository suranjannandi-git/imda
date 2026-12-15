"""Adapter base: the only layer allowed to call retained systems (and to import the HTTP client)."""

from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.clock import utcnow
from app.config import Settings, get_settings


@dataclass(frozen=True)
class AdapterEvidence:
    """What every adapter call returns: references and timing, never raw payloads."""

    external_reference: str | None
    outcome_summary: str
    requested_at: dt.datetime
    responded_at: dt.datetime
    failure_class: str | None = None
    payload: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return self.failure_class is None


class BaseAdapter(ABC):
    """Template: `call` times the request and converts any error to dependency-failure evidence."""

    boundary_type: str = ""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def call(self, request: dict[str, Any]) -> AdapterEvidence:
        started = utcnow()
        try:
            return self._execute(request, started)
        except Exception as exc:  # noqa: BLE001 - adapter boundary: classify, never raise internals
            return AdapterEvidence(
                external_reference=None,
                outcome_summary=f"{type(exc).__name__} at {self.boundary_type or 'adapter'}",
                requested_at=started,
                responded_at=utcnow(),
                failure_class="dependency",
            )

    @abstractmethod
    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        """Perform the call and return evidence. Subclasses hold no domain rules."""
