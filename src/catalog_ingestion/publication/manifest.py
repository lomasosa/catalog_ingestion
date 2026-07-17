"""Artifact manifest and release-digest construction."""

from __future__ import annotations

from catalog_ingestion.contracts.serialization import record_checksum

from .writer import ArtifactEntry

_MANIFEST_VERSION = "artifact-manifest.v1"
_DATA_PREFIXES = ("raw/", "bronze/", "silver/", "quarantine/", "control/reviews")


def _stable_entries(entries: list[ArtifactEntry]) -> list[dict[str, object]]:
    return [
        entry.ledger_record()
        for entry in sorted(entries, key=lambda item: item.relative_path)
    ]


def build_artifact_manifest(
    *,
    run_id: str,
    fixture_set_id: str,
    input_digest: str,
    artifacts: list[ArtifactEntry],
) -> dict[str, object]:
    stable = _stable_entries(artifacts)
    data_artifacts = [
        entry
        for entry in stable
        if str(entry["relative_path"]).startswith(_DATA_PREFIXES)
    ]
    data_digest = record_checksum(data_artifacts)
    base: dict[str, object] = {
        "contract_version": _MANIFEST_VERSION,
        "run_id": run_id,
        "fixture_set_id": fixture_set_id,
        "input_digest": input_digest,
        "data_digest": data_digest,
        "artifacts": stable,
    }
    release_digest = record_checksum(base)
    return {**base, "release_digest": release_digest}
