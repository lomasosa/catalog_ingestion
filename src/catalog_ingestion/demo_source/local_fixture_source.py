"""Checksum-verified, path-confined local fixture source."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
import json

from catalog_ingestion.contracts import CaptureEnvelope
from catalog_ingestion.contracts.serialization import canonical_json_bytes, sha256_bytes, sha256_file
from catalog_ingestion.contracts.validation import (
    ContractViolation,
    require_example_domain,
    require_safe_id,
    require_sha256,
    require_text,
    require_timestamp,
)


class FixtureSourceError(ValueError):
    """Base class for local fixture source failures."""


class FixtureIntegrityError(FixtureSourceError):
    """Raised when fixture metadata or content fails integrity checks."""


_INDEX_VERSION = "fixture-index.v1"
_INDEX_KEYS = frozenset({"schema_version", "fixture_set_id", "captures"})
_CAPTURE_KEYS = frozenset(
    {
        "capture_id",
        "source_location_ref",
        "source_domain",
        "observed_at",
        "path",
        "sha256",
    }
)


def _strict_keys(value: Mapping[str, object], allowed: frozenset[str], field_path: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise FixtureIntegrityError(f"{field_path}: unsupported fields: {', '.join(unknown)}")
    missing = sorted(allowed - set(value))
    if missing:
        raise FixtureIntegrityError(f"{field_path}: missing fields: {', '.join(missing)}")


def _confined_file(root: Path, relative_ref: object, field_path: str) -> tuple[str, Path]:
    ref = require_text(relative_ref, field_path, max_length=240)
    if "://" in ref or ref.startswith(("/", "\\")):
        raise FixtureIntegrityError(f"{field_path}: URL-shaped or absolute paths are not accepted")
    relative = Path(ref)
    if ".." in relative.parts:
        raise FixtureIntegrityError(f"{field_path}: parent traversal is not accepted")
    normalized = relative.as_posix()
    if not normalized.endswith(".json"):
        raise FixtureIntegrityError(f"{field_path}: fixture payloads must use the .json suffix")
    candidate = (root / relative).resolve()
    if candidate != root and root not in candidate.parents:
        raise FixtureIntegrityError(f"{field_path}: resolved outside the fixture directory")
    if not candidate.is_file() or candidate.is_symlink():
        raise FixtureIntegrityError(f"{field_path}: fixture file is missing or is a symbolic link")
    return normalized, candidate


class LocalFixtureCaptureSource:
    """Read an indexed set of bundled local JSON fixtures in stable order."""

    def __init__(self, fixture_root: Path | str) -> None:
        raw = str(fixture_root)
        if "://" in raw:
            raise FixtureSourceError("fixture roots must be local filesystem paths")
        root = Path(fixture_root)
        if not root.exists() or not root.is_dir() or root.is_symlink():
            raise FixtureSourceError("fixture root must be an existing non-symbolic directory")
        self._root = root.resolve()
        index_path = self._root / "capture_index.json"
        if not index_path.is_file() or index_path.is_symlink():
            raise FixtureSourceError("capture_index.json is required")
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FixtureSourceError("capture_index.json is not valid UTF-8 JSON") from exc
        if not isinstance(index, Mapping):
            raise FixtureSourceError("capture index must be an object")
        _strict_keys(index, _INDEX_KEYS, "capture_index")
        if index["schema_version"] != _INDEX_VERSION:
            raise FixtureSourceError("unsupported fixture index version")
        self._fixture_set_id = require_safe_id(index["fixture_set_id"], "fixture_set_id")
        captures = index["captures"]
        if not isinstance(captures, list) or not captures:
            raise FixtureSourceError("captures must be a non-empty list")

        normalized_entries: list[dict[str, object]] = []
        seen_capture_ids: set[str] = set()
        seen_paths: set[str] = set()
        for position, raw_entry in enumerate(captures):
            field_path = f"captures[{position}]"
            if not isinstance(raw_entry, Mapping):
                raise FixtureSourceError(f"{field_path}: must be an object")
            _strict_keys(raw_entry, _CAPTURE_KEYS, field_path)
            capture_id = require_safe_id(raw_entry["capture_id"], f"{field_path}.capture_id")
            if capture_id in seen_capture_ids:
                raise FixtureSourceError(f"{field_path}.capture_id: duplicate capture ID")
            seen_capture_ids.add(capture_id)
            relative_ref, payload_path = _confined_file(
                self._root,
                raw_entry["path"],
                f"{field_path}.path",
            )
            if relative_ref in seen_paths:
                raise FixtureSourceError(f"{field_path}.path: duplicate fixture path")
            seen_paths.add(relative_ref)
            expected_checksum = require_sha256(raw_entry["sha256"], f"{field_path}.sha256")
            actual_checksum = sha256_file(payload_path)
            if actual_checksum != expected_checksum:
                raise FixtureIntegrityError(f"{field_path}.sha256: fixture checksum mismatch")
            normalized_entries.append(
                {
                    "capture_id": capture_id,
                    "source_location_ref": require_safe_id(
                        raw_entry["source_location_ref"],
                        f"{field_path}.source_location_ref",
                    ),
                    "source_domain": require_example_domain(
                        raw_entry["source_domain"],
                        f"{field_path}.source_domain",
                    ),
                    "observed_at": require_timestamp(
                        raw_entry["observed_at"],
                        f"{field_path}.observed_at",
                    ),
                    "path": relative_ref,
                    "sha256": expected_checksum,
                }
            )

        self._entries = tuple(
            sorted(
                normalized_entries,
                key=lambda item: (str(item["capture_id"]), str(item["path"])),
            )
        )
        digest_material = {
            "schema_version": _INDEX_VERSION,
            "fixture_set_id": self._fixture_set_id,
            "captures": self._entries,
        }
        self._input_digest = sha256_bytes(canonical_json_bytes(digest_material))

    @property
    def fixture_set_id(self) -> str:
        return self._fixture_set_id

    @property
    def input_digest(self) -> str:
        return self._input_digest

    @property
    def fixture_root(self) -> Path:
        return self._root

    def iter_captures(self, run_context: "object") -> Iterable[CaptureEnvelope]:
        context_digest = getattr(run_context, "input_digest", None)
        if context_digest != self._input_digest:
            raise FixtureIntegrityError("run context input digest does not match the fixture set")
        for entry in self._entries:
            yield CaptureEnvelope(
                capture_id=str(entry["capture_id"]),
                source_location_ref=str(entry["source_location_ref"]),
                source_domain=str(entry["source_domain"]),
                observed_at=entry["observed_at"],
                payload_ref=str(entry["path"]),
                payload_checksum=str(entry["sha256"]),
                fixture_set_id=self._fixture_set_id,
                fixture_root=self._root,
            )
