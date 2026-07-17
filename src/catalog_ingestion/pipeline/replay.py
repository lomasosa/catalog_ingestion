"""Deterministic replay verification."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from catalog_ingestion.demo_source import CaptureSource, ObservationExtractor

from .orchestrator import CatalogIngestionPipeline, PipelineResult


class ReplayMismatch(RuntimeError):
    """Raised when an identical replay changes deterministic output."""


@dataclass(frozen=True, slots=True)
class ReplayResult:
    run_id: str
    release_digest: str
    data_digest: str
    first_pass_changed_artifacts: int
    replay_changed_artifacts: int


def verify_replay(
    *,
    source: CaptureSource,
    extractor: ObservationExtractor,
    output_root: Path | str,
) -> ReplayResult:
    first = CatalogIngestionPipeline(
        source=source,
        extractor=extractor,
        output_root=output_root,
    ).run()
    second = CatalogIngestionPipeline(
        source=source,
        extractor=extractor,
        output_root=output_root,
    ).run()
    if first.run_id != second.run_id:
        raise ReplayMismatch("replay produced a different run ID")
    if first.data_digest != second.data_digest or first.release_digest != second.release_digest:
        raise ReplayMismatch("replay produced different checksums")
    if second.changed_artifact_count != 0:
        raise ReplayMismatch("replay changed one or more deterministic artifacts")
    return ReplayResult(
        run_id=second.run_id,
        release_digest=second.release_digest,
        data_digest=second.data_digest,
        first_pass_changed_artifacts=first.changed_artifact_count,
        replay_changed_artifacts=second.changed_artifact_count,
    )
