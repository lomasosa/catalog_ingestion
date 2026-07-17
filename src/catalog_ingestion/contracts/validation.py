"""Shared contract validation helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re
from typing import Iterable, Mapping, TypeVar


class ContractViolation(ValueError):
    """Raised when a public contract invariant is violated."""

    def __init__(self, field_path: str, message: str) -> None:
        self.field_path = field_path
        self.message = message
        super().__init__(f"{field_path}: {message}")


_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$")
_DOMAIN_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.example$")
_SPEC_KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


def require_text(value: object, field_path: str, *, max_length: int = 256) -> str:
    if not isinstance(value, str):
        raise ContractViolation(field_path, "must be a string")
    normalized = value.strip()
    if not normalized:
        raise ContractViolation(field_path, "must not be empty")
    if len(normalized) > max_length:
        raise ContractViolation(field_path, f"must be at most {max_length} characters")
    return normalized


def require_optional_text(
    value: object,
    field_path: str,
    *,
    max_length: int = 256,
) -> str | None:
    if value is None:
        return None
    return require_text(value, field_path, max_length=max_length)


def require_safe_id(value: object, field_path: str) -> str:
    text = require_text(value, field_path, max_length=128)
    if not _SAFE_ID_PATTERN.fullmatch(text):
        raise ContractViolation(field_path, "contains unsupported characters")
    return text


def require_sha256(value: object, field_path: str) -> str:
    text = require_text(value, field_path, max_length=64).lower()
    if not _SHA256_PATTERN.fullmatch(text):
        raise ContractViolation(field_path, "must be a lowercase SHA-256 digest")
    return text


def require_example_domain(value: object, field_path: str) -> str:
    text = require_text(value, field_path, max_length=253).lower()
    if "://" in text or "/" in text or "\\" in text:
        raise ContractViolation(field_path, "must be a bare reserved domain")
    if not _DOMAIN_PATTERN.fullmatch(text):
        raise ContractViolation(field_path, "must use the reserved .example domain")
    return text


def require_timestamp(value: object, field_path: str) -> datetime:
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            result = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ContractViolation(field_path, "must be an ISO-8601 timestamp") from exc
    else:
        raise ContractViolation(field_path, "must be an ISO-8601 timestamp")
    if result.tzinfo is None:
        raise ContractViolation(field_path, "must include a timezone")
    return result.astimezone(timezone.utc).replace(microsecond=0)


def require_decimal_amount(value: object, field_path: str) -> Decimal:
    if isinstance(value, bool):
        raise ContractViolation(field_path, "must be a decimal string or number")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ContractViolation(field_path, "must be a decimal string or number") from exc
    if not amount.is_finite():
        raise ContractViolation(field_path, "must be finite")
    if amount <= 0:
        raise ContractViolation(field_path, "must be greater than zero")
    if amount > Decimal("100000"):
        raise ContractViolation(field_path, "exceeds the synthetic demo limit")
    quantized = amount.quantize(Decimal("0.01"))
    if quantized != amount:
        raise ContractViolation(field_path, "must use at most two decimal places")
    return quantized


T = TypeVar("T")


def require_choice(value: object, field_path: str, choices: Iterable[T]) -> T:
    allowed = tuple(choices)
    if value not in allowed:
        raise ContractViolation(field_path, f"must be one of: {', '.join(map(str, allowed))}")
    return value  # type: ignore[return-value]


def require_specifications(value: object, field_path: str) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise ContractViolation(field_path, "must be an object")
    if len(value) > 32:
        raise ContractViolation(field_path, "must contain at most 32 entries")
    result: dict[str, str] = {}
    for raw_key in sorted(value, key=str):
        key = require_text(raw_key, f"{field_path}.key", max_length=64)
        if not _SPEC_KEY_PATTERN.fullmatch(key):
            raise ContractViolation(
                f"{field_path}.{key}",
                "keys must be lowercase snake_case",
            )
        result[key] = require_text(
            value[raw_key],
            f"{field_path}.{key}",
            max_length=160,
        )
    return result
