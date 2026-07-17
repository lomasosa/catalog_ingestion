"""Structured-event redaction that avoids payload and private-path leakage."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import re
from typing import Any


_REDACTED_KEYS = (
    "body",
    "credential",
    "dsn",
    "password",
    "payload",
    "secret",
    "token",
)
_WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")


def _sensitive_key(key: str) -> bool:
    lowered = key.casefold()
    return any(marker in lowered for marker in _REDACTED_KEYS) or lowered.endswith("_path")


def _redact_value(value: Any) -> Any:
    if isinstance(value, Path):
        return "[redacted-path]"
    if isinstance(value, str):
        if value.startswith("/") or _WINDOWS_ABSOLUTE.match(value):
            return "[redacted-path]"
        return value
    if isinstance(value, Mapping):
        return redact_mapping(value)
    if isinstance(value, (list, tuple)):
        return [_redact_value(item) for item in value]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return str(value)


def redact_mapping(value: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for raw_key in sorted(value, key=str):
        key = str(raw_key)
        if _sensitive_key(key):
            result[key] = "[redacted]"
        else:
            result[key] = _redact_value(value[raw_key])
    return result
