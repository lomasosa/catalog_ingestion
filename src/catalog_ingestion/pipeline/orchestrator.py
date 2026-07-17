"""End-to-end deterministic catalog ingestion orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from catalog_ingestion import PIPELINE_CONTRACT_VERSION
from catalog_ingestion.contracts import QuarantineRecord
from catalog_ingestion.contracts.serialization import record_checksum, to_primitive
from catalog_ingestion.demo_source import (
    CaptureSource,
    ExtractionFailure,
    ObservationExtractor,
)
from catalog_ingestion.observability import EventRecorder
from catalog_ingestion.publication import (
    ArtifactEntry,
    AtomicDatasetWriter,
    build_artifact_manifest,
)
from catalog_ingestion.quality import (
    ObservationQualityGate,
    quarantine_for_quality_issue,
)
from catalog_ingestion.resolution import DeterministicResolutionEngine, stable_id
from catalog_ingestion.storage import ControlStore

from .run_context import RunContext, create_run_context


@dataclass(frozen=True, slots=True)
class PipelineResult:
    run_id: str
    release_digest: str
    data_digest: str
    summary: Mapping[str, object]
    artifacts: tuple[ArtifactEntry, ...]
    run_directory: Path

    @property
    def changed_artifact_count(self) -> int:
        return sum(entry.status == "created" for entry in self.artifacts)


class CatalogIngestionPipeline:
    def __init__(
        self,
        *,
        source: CaptureSource,
        extractor: ObservationExtractor,
        output_root: Path | str,
        quality_gate: ObservationQualityGate | None = None,
        resolution_engine: DeterministicResolutionEngine | None = None,
    ) -> None:
        self._source = source
        self._extractor = extractor
        self._output_root = Path(output_root)
        self._quality_gate = quality_gate or ObservationQualityGate()
        self._resolution_engine = resolution_engine or DeterministicResolutionEngine()

    def run(self) -> PipelineResult:
        context = create_run_context(
            fixture_set_id=self._source.fixture_set_id,
            input_digest=self._source.input_digest,
            output_root=self._output_root,
        )
        control_path = context.output_root / "control" / "control.db"
        with ControlStore(control_path) as control:
            control.begin_run(
                run_id=context.run_id,
                fixture_set_id=context.fixture_set_id,
                input_digest=context.input_digest,
                pipeline_contract_version=context.pipeline_contract_version,
            )
            try:
                result = self._execute(context, control)
            except Exception:
                control.fail_run(run_id=context.run_id)
                raise
            return result

    def _execute(self, context: RunContext, control: ControlStore) -> PipelineResult:
        events = EventRecorder(context.run_id)
        events.emit(
            "run_started",
            fixture_set_id=context.fixture_set_id,
            input_digest=context.input_digest,
            pipeline_contract_version=PIPELINE_CONTRACT_VERSION,
        )

        captures = list(self._source.iter_captures(context))
        raw_records: list[object] = []
        bronze_observations: list[object] = []
        accepted_observations: list[object] = []
        quarantines: list[QuarantineRecord] = []
        extraction_failure_count = 0
        quality_failure_count = 0

        for capture in captures:
            raw_records.append(capture)
            events.emit(
                "capture_received",
                capture_id=capture.capture_id,
                source_location_ref=capture.source_location_ref,
                payload_ref=capture.payload_ref,
                payload_checksum=capture.payload_checksum,
            )
            try:
                observations = self._extractor.extract(capture)
            except ExtractionFailure as failure:
                extraction_failure_count += 1
                quarantines.append(
                    QuarantineRecord(
                        quarantine_id=stable_id(
                            "quarantine",
                            capture.capture_id,
                            failure.reason_code,
                            failure.evidence_ref,
                        ),
                        capture_id=capture.capture_id,
                        reason_code=failure.reason_code,
                        scope="capture",
                        evidence_ref=failure.evidence_ref,
                        message=failure.safe_message,
                    )
                )
                events.emit(
                    "capture_quarantined",
                    capture_id=capture.capture_id,
                    reason_code=failure.reason_code,
                    evidence_ref=failure.evidence_ref,
                )
                continue

            events.emit(
                "capture_extracted",
                capture_id=capture.capture_id,
                observation_count=len(observations),
            )
            bronze_observations.extend(observations)
            for observation in observations:
                issues = self._quality_gate.evaluate(observation)
                if issues:
                    quality_failure_count += 1
                    quarantines.extend(
                        quarantine_for_quality_issue(observation, issue)
                        for issue in issues
                    )
                else:
                    accepted_observations.append(observation)

        events.emit(
            "extraction_completed",
            capture_count=len(captures),
            bronze_observation_count=len(bronze_observations),
            accepted_observation_count=len(accepted_observations),
            extraction_failure_count=extraction_failure_count,
            quality_failure_count=quality_failure_count,
        )

        resolution = self._resolution_engine.resolve(accepted_observations)
        quarantines.extend(resolution.quarantines)
        quarantines = sorted(quarantines, key=lambda item: item.quarantine_id)
        events.emit(
            "resolution_completed",
            source_location_count=len(resolution.source_locations),
            brand_count=len(resolution.brands),
            catalog_item_count=len(resolution.catalog_items),
            offer_count=len(resolution.offers),
            review_count=len(resolution.reviews),
            duplicate_suppressed_count=resolution.duplicate_suppressed_count,
        )

        writer = AtomicDatasetWriter(context.run_directory)
        data_artifacts: list[ArtifactEntry] = []
        data_artifacts.append(writer.write_jsonl("raw/capture_manifest.jsonl", raw_records))
        data_artifacts.append(writer.write_jsonl("bronze/observations.jsonl", bronze_observations))
        data_artifacts.append(writer.write_jsonl("silver/source_locations.jsonl", resolution.source_locations))
        data_artifacts.append(writer.write_jsonl("silver/brands.jsonl", resolution.brands))
        data_artifacts.append(writer.write_jsonl("silver/catalog_items.jsonl", resolution.catalog_items))
        data_artifacts.append(writer.write_jsonl("silver/offers.jsonl", resolution.offers))
        data_artifacts.append(writer.write_jsonl("silver/lineage.jsonl", resolution.lineage))
        data_artifacts.append(writer.write_jsonl("quarantine/records.jsonl", quarantines))
        data_artifacts.append(writer.write_jsonl("control/reviews.jsonl", resolution.reviews))

        data_digest = record_checksum(
            [
                entry.ledger_record()
                for entry in sorted(data_artifacts, key=lambda item: item.relative_path)
            ]
        )
        summary: dict[str, object] = {
            "contract_version": "run-summary.v1",
            "run_id": context.run_id,
            "fixture_set_id": context.fixture_set_id,
            "input_digest": context.input_digest,
            "pipeline_contract_version": context.pipeline_contract_version,
            "data_digest": data_digest,
            "counts": {
                "captures": len(captures),
                "bronze_observations": len(bronze_observations),
                "accepted_observations": len(accepted_observations),
                "source_locations": len(resolution.source_locations),
                "brands": len(resolution.brands),
                "catalog_items": len(resolution.catalog_items),
                "offers": len(resolution.offers),
                "lineage_records": len(resolution.lineage),
                "reviews": len(resolution.reviews),
                "quarantines": len(quarantines),
                "duplicate_suppressed": resolution.duplicate_suppressed_count,
                "extraction_failures": extraction_failure_count,
                "quality_failures": quality_failure_count,
            },
        }
        events.emit(
            "publication_prepared",
            data_digest=data_digest,
            artifact_count=len(data_artifacts),
        )
        events.emit(
            "run_completed",
            counts=summary["counts"],
            data_digest=data_digest,
        )

        artifacts = list(data_artifacts)
        artifacts.append(writer.write_jsonl("logs/events.jsonl", events.records))
        artifacts.append(writer.write_json("control/run_summary.json", summary))
        manifest = build_artifact_manifest(
            run_id=context.run_id,
            fixture_set_id=context.fixture_set_id,
            input_digest=context.input_digest,
            artifacts=artifacts,
        )
        if manifest["data_digest"] != data_digest:
            raise RuntimeError("artifact manifest data digest does not match the run summary")
        manifest_entry = writer.write_json("control/artifact_manifest.json", manifest)
        artifacts.append(manifest_entry)
        release_digest = str(manifest["release_digest"])

        control.record_publications(
            run_id=context.run_id,
            artifacts=(entry.ledger_record() for entry in artifacts),
        )
        control.record_reviews(run_id=context.run_id, reviews=resolution.reviews)
        control.record_quarantines(run_id=context.run_id, quarantines=quarantines)
        control.complete_run(
            run_id=context.run_id,
            release_digest=release_digest,
            summary=summary,
        )

        return PipelineResult(
            run_id=context.run_id,
            release_digest=release_digest,
            data_digest=data_digest,
            summary=summary,
            artifacts=tuple(artifacts),
            run_directory=context.run_directory,
        )
