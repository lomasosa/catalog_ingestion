"""Deterministic entity resolution and review routing."""

from .canonicalize import item_resolution_key, normalize_label, stable_id
from .engine import DeterministicResolutionEngine, ResolutionResult

__all__ = [
    "DeterministicResolutionEngine",
    "ResolutionResult",
    "item_resolution_key",
    "normalize_label",
    "stable_id",
]
