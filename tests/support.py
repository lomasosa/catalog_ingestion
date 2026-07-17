"""Shared test helpers."""

from __future__ import annotations

import json
from pathlib import Path

from catalog_ingestion.demo_source import LocalFixtureCaptureSource, SyntheticCatalogExtractor
from catalog_ingestion.pipeline import CatalogIngestionPipeline, create_run_context

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = (
    PROJECT_ROOT
    / "src"
    / "catalog_ingestion"
    / "demo_source"
    / "fixtures"
    / "synthetic_catalog"
)
EXAMPLE_ROOT = PROJECT_ROOT / "examples" / "synthetic_catalog"
EXPECTED_ROOT = EXAMPLE_ROOT / "expected"


def source() -> LocalFixtureCaptureSource:
    return LocalFixtureCaptureSource(FIXTURE_ROOT)


def captures():
    fixture_source = source()
    context = create_run_context(
        fixture_set_id=fixture_source.fixture_set_id,
        input_digest=fixture_source.input_digest,
        output_root=PROJECT_ROOT / "build" / "test-support",
    )
    return list(fixture_source.iter_captures(context))


def extracted_by_id() -> dict[str, list[object]]:
    extractor = SyntheticCatalogExtractor()
    result: dict[str, list[object]] = {}
    for capture in captures():
        try:
            result[capture.capture_id] = extractor.extract(capture)
        except Exception:
            result[capture.capture_id] = []
    return result


def run_pipeline(output_root: Path):
    return CatalogIngestionPipeline(
        source=source(),
        extractor=SyntheticCatalogExtractor(),
        output_root=output_root,
    ).run()


def load_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
