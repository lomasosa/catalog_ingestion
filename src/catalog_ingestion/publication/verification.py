"""Verification of published artifact manifests and checksums."""

from __future__ import annotations

import json
from pathlib import Path

from catalog_ingestion.contracts.serialization import record_checksum, sha256_file
from catalog_ingestion.storage.paths import confined_path


class ArtifactVerificationError(RuntimeError):
    """Raised when a generated artifact fails manifest verification."""


def verify_artifact_manifest(run_directory: Path) -> dict[str, object]:
    run_directory = Path(run_directory).resolve()
    manifest_path = confined_path(run_directory, "control/artifact_manifest.json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ArtifactVerificationError("artifact manifest is unreadable") from exc
    required = {
        "contract_version",
        "run_id",
        "fixture_set_id",
        "input_digest",
        "data_digest",
        "artifacts",
        "release_digest",
    }
    if not isinstance(manifest, dict) or set(manifest) != required:
        raise ArtifactVerificationError("artifact manifest fields do not match the contract")
    if manifest["contract_version"] != "artifact-manifest.v1":
        raise ArtifactVerificationError("artifact manifest version is unsupported")
    artifacts = manifest["artifacts"]
    if not isinstance(artifacts, list):
        raise ArtifactVerificationError("artifact manifest entries must be a list")

    seen: set[str] = set()
    for entry in artifacts:
        if not isinstance(entry, dict) or set(entry) != {
            "relative_path",
            "sha256",
            "byte_count",
            "record_count",
        }:
            raise ArtifactVerificationError("artifact entry fields do not match the contract")
        relative_path = str(entry["relative_path"])
        if relative_path in seen:
            raise ArtifactVerificationError("artifact manifest contains a duplicate path")
        seen.add(relative_path)
        target = confined_path(run_directory, relative_path)
        if not target.is_file() or target.is_symlink():
            raise ArtifactVerificationError("artifact is missing or is not a regular file")
        if sha256_file(target) != entry["sha256"]:
            raise ArtifactVerificationError("artifact checksum mismatch")
        if target.stat().st_size != entry["byte_count"]:
            raise ArtifactVerificationError("artifact byte count mismatch")
        if relative_path.endswith(".jsonl"):
            record_count = sum(1 for line in target.read_bytes().splitlines() if line)
        else:
            record_count = 1
        if record_count != entry["record_count"]:
            raise ArtifactVerificationError("artifact record count mismatch")

    base = {key: value for key, value in manifest.items() if key != "release_digest"}
    if record_checksum(base) != manifest["release_digest"]:
        raise ArtifactVerificationError("release digest mismatch")

    data_entries = [
        entry
        for entry in artifacts
        if str(entry["relative_path"]).startswith(
            ("raw/", "bronze/", "silver/", "quarantine/", "control/reviews")
        )
    ]
    if record_checksum(data_entries) != manifest["data_digest"]:
        raise ArtifactVerificationError("data digest mismatch")

    return {
        "run_id": manifest["run_id"],
        "release_digest": manifest["release_digest"],
        "data_digest": manifest["data_digest"],
        "verified_artifact_count": len(artifacts),
    }
