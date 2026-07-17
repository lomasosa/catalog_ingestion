"""Small reusable helpers for strict schema-drift checks."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class DriftFinding:
    field_path: str
    unexpected_fields: tuple[str, ...]


def detect_unexpected_fields(
    value: Mapping[str, object],
    allowed_fields: set[str] | frozenset[str],
    field_path: str,
) -> DriftFinding | None:
    unexpected = tuple(sorted(set(value) - set(allowed_fields)))
    if not unexpected:
        return None
    return DriftFinding(field_path=field_path, unexpected_fields=unexpected)
