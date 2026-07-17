"""Narrow adapter interfaces exposed by the portfolio edition."""

from __future__ import annotations

from typing import Iterable, Protocol, TYPE_CHECKING

from catalog_ingestion.contracts import CaptureEnvelope, ItemObservation

if TYPE_CHECKING:
    from catalog_ingestion.pipeline.run_context import RunContext


class CaptureSource(Protocol):
    @property
    def fixture_set_id(self) -> str:
        ...

    @property
    def input_digest(self) -> str:
        ...

    def iter_captures(self, run_context: "RunContext") -> Iterable[CaptureEnvelope]:
        ...


class ObservationExtractor(Protocol):
    def extract(self, capture: CaptureEnvelope) -> list[ItemObservation]:
        ...
