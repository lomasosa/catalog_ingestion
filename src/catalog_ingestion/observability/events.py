"""Deterministic structured lifecycle events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Any

from catalog_ingestion.contracts.validation import require_safe_id

from .redaction import redact_mapping


@dataclass(frozen=True, slots=True)
class EventRecord:
    sequence: int
    event_type: str
    run_id: str
    details: Mapping[str, Any]
    contract_version: str = "structured-event.v1"


class EventRecorder:
    def __init__(self, run_id: str) -> None:
        self._run_id = require_safe_id(run_id, "run_id")
        self._events: list[EventRecord] = []

    def emit(self, event_type: str, **details: Any) -> None:
        event_name = require_safe_id(event_type, "event_type")
        self._events.append(
            EventRecord(
                sequence=len(self._events) + 1,
                event_type=event_name,
                run_id=self._run_id,
                details=redact_mapping(details),
            )
        )

    @property
    def records(self) -> tuple[EventRecord, ...]:
        return tuple(self._events)
