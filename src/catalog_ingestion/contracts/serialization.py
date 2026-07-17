"""Deterministic serialization and hashing helpers."""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping


def _isoformat_utc(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("datetime values must be timezone-aware")
    normalized = value.astimezone(timezone.utc).replace(microsecond=0)
    return normalized.isoformat().replace("+00:00", "Z")


def to_primitive(value: Any) -> Any:
    """Convert supported values to a stable JSON-compatible representation."""

    if is_dataclass(value):
        result: dict[str, Any] = {}
        for item in fields(value):
            if item.metadata.get("serialize", True) is False:
                continue
            result[item.name] = to_primitive(getattr(value, item.name))
        return result
    if isinstance(value, datetime):
        return _isoformat_utc(value)
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, Mapping):
        return {
            str(key): to_primitive(value[key])
            for key in sorted(value, key=lambda entry: str(entry))
        }
    if isinstance(value, (tuple, list)):
        return [to_primitive(item) for item in value]
    if isinstance(value, set):
        return [to_primitive(item) for item in sorted(value, key=str)]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"unsupported serialization type: {type(value).__name__}")


def canonical_json_bytes(value: Any) -> bytes:
    """Return canonical UTF-8 JSON bytes with stable key ordering."""

    return json.dumps(
        to_primitive(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def canonical_json_text(value: Any, *, pretty: bool = False) -> str:
    primitive = to_primitive(value)
    if pretty:
        return json.dumps(
            primitive,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        ) + "\n"
    return canonical_json_bytes(primitive).decode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def record_checksum(value: Any) -> str:
    return sha256_bytes(canonical_json_bytes(value))
