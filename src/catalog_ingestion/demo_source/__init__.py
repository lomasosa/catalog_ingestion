"""Bundled deterministic source adapter and synthetic extractor."""

from .interfaces import CaptureSource, ObservationExtractor
from .local_fixture_source import (
    FixtureIntegrityError,
    FixtureSourceError,
    LocalFixtureCaptureSource,
)
from .synthetic_catalog_extractor import ExtractionFailure, SyntheticCatalogExtractor

__all__ = [
    "CaptureSource",
    "ExtractionFailure",
    "FixtureIntegrityError",
    "FixtureSourceError",
    "LocalFixtureCaptureSource",
    "ObservationExtractor",
    "SyntheticCatalogExtractor",
]
