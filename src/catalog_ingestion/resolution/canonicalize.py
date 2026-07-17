"""Deterministic, domain-neutral canonicalization helpers."""

from __future__ import annotations

from hashlib import sha256
import re
import unicodedata


_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_label(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = _NON_ALNUM.sub(" ", normalized)
    return " ".join(normalized.split())


def stable_id(prefix: str, *parts: str, length: int = 20) -> str:
    material = "\x1f".join(parts).encode("utf-8")
    return f"{prefix}-{sha256(material).hexdigest()[:length]}"


def item_resolution_key(
    *,
    brand_name: str,
    name: str,
    model_number: str | None,
    variant: str | None,
) -> str:
    brand_key = normalize_label(brand_name)
    if model_number:
        return f"model:{brand_key}:{normalize_label(model_number)}"
    return (
        f"label:{brand_key}:{normalize_label(name)}:"
        f"{normalize_label(variant or '')}"
    )
