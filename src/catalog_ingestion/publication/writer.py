"""Atomic deterministic publication for JSON and JSON Lines artifacts."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import tempfile
from typing import Iterable

from catalog_ingestion.contracts.serialization import (
    canonical_json_bytes,
    canonical_json_text,
    sha256_bytes,
    to_primitive,
)
from catalog_ingestion.storage.paths import ensure_safe_parent


class PublicationConflict(RuntimeError):
    """Raised when deterministic output content would be overwritten."""


@dataclass(frozen=True, slots=True)
class ArtifactEntry:
    relative_path: str
    sha256: str
    byte_count: int
    record_count: int
    status: str

    def ledger_record(self) -> dict[str, object]:
        return {
            "relative_path": self.relative_path,
            "sha256": self.sha256,
            "byte_count": self.byte_count,
            "record_count": self.record_count,
        }


class AtomicDatasetWriter:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink():
            raise PublicationConflict("output root must not be a symbolic link")

    def write_jsonl(self, relative_path: str, records: Iterable[object]) -> ArtifactEntry:
        primitives = [to_primitive(record) for record in records]
        lines = [canonical_json_bytes(record) for record in primitives]
        data = b"".join(line + b"\n" for line in lines)
        return self._write(relative_path, data, record_count=len(lines))

    def write_json(self, relative_path: str, value: object) -> ArtifactEntry:
        data = canonical_json_text(value, pretty=True).encode("utf-8")
        return self._write(relative_path, data, record_count=1)

    def _write(self, relative_path: str, data: bytes, *, record_count: int) -> ArtifactEntry:
        target = ensure_safe_parent(self.root, relative_path)
        digest = sha256_bytes(data)
        if target.exists():
            if target.is_symlink() or not target.is_file():
                raise PublicationConflict("existing output target is not a regular file")
            existing = target.read_bytes()
            if existing == data:
                return ArtifactEntry(
                    relative_path=Path(relative_path).as_posix(),
                    sha256=digest,
                    byte_count=len(data),
                    record_count=record_count,
                    status="unchanged",
                )
            raise PublicationConflict(
                f"deterministic artifact conflict at {Path(relative_path).as_posix()}"
            )

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()
        return ArtifactEntry(
            relative_path=Path(relative_path).as_posix(),
            sha256=digest,
            byte_count=len(data),
            record_count=record_count,
            status="created",
        )
