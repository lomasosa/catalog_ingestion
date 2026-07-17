"""Versioned public data contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from .validation import (
    ContractViolation,
    require_choice,
    require_decimal_amount,
    require_example_domain,
    require_optional_text,
    require_safe_id,
    require_sha256,
    require_specifications,
    require_text,
    require_timestamp,
)

CAPTURE_CONTRACT_VERSION = "capture-envelope.v1"
OBSERVATION_CONTRACT_VERSION = "item-observation.v1"
SOURCE_LOCATION_CONTRACT_VERSION = "source-location.v1"
BRAND_CONTRACT_VERSION = "brand.v1"
ITEM_CONTRACT_VERSION = "catalog-item.v1"
OFFER_CONTRACT_VERSION = "offer.v1"
REVIEW_CONTRACT_VERSION = "review-record.v1"
LINEAGE_CONTRACT_VERSION = "lineage-record.v1"
QUARANTINE_CONTRACT_VERSION = "quarantine-record.v1"

ALLOWED_CATEGORIES = (
    "audio",
    "computer accessories",
    "displays",
    "keyboards",
    "networking",
    "pointing devices",
    "storage",
)
ALLOWED_AVAILABILITY = ("backorder", "in_stock", "out_of_stock")


@dataclass(frozen=True, slots=True)
class CaptureEnvelope:
    capture_id: str
    source_location_ref: str
    source_domain: str
    observed_at: datetime
    payload_ref: str
    payload_checksum: str
    fixture_set_id: str
    fixture_root: Path = field(repr=False, compare=False, metadata={"serialize": False})
    contract_version: str = CAPTURE_CONTRACT_VERSION
    media_type: str = "application/json"
    source_kind: str = "local_fixture"

    def __post_init__(self) -> None:
        object.__setattr__(self, "capture_id", require_safe_id(self.capture_id, "capture_id"))
        object.__setattr__(
            self,
            "source_location_ref",
            require_safe_id(self.source_location_ref, "source_location_ref"),
        )
        object.__setattr__(
            self,
            "source_domain",
            require_example_domain(self.source_domain, "source_domain"),
        )
        object.__setattr__(
            self,
            "observed_at",
            require_timestamp(self.observed_at, "observed_at"),
        )
        object.__setattr__(self, "payload_checksum", require_sha256(self.payload_checksum, "payload_checksum"))
        object.__setattr__(self, "fixture_set_id", require_safe_id(self.fixture_set_id, "fixture_set_id"))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (CAPTURE_CONTRACT_VERSION,)))
        object.__setattr__(self, "media_type", require_choice(self.media_type, "media_type", ("application/json",)))
        object.__setattr__(self, "source_kind", require_choice(self.source_kind, "source_kind", ("local_fixture",)))
        ref = require_text(self.payload_ref, "payload_ref", max_length=240)
        if "://" in ref or ref.startswith(("/", "\\")) or ".." in Path(ref).parts:
            raise ContractViolation("payload_ref", "must be a confined relative reference")
        object.__setattr__(self, "payload_ref", Path(ref).as_posix())
        object.__setattr__(self, "fixture_root", Path(self.fixture_root))

    @property
    def payload_path(self) -> Path:
        root = self.fixture_root.resolve()
        candidate = (root / self.payload_ref).resolve()
        if candidate != root and root not in candidate.parents:
            raise ContractViolation("payload_ref", "resolved outside the fixture directory")
        return candidate


@dataclass(frozen=True, slots=True)
class ItemObservation:
    observation_id: str
    capture_id: str
    source_location_ref: str
    source_location_name: str
    source_domain: str
    source_record_id: str
    observed_at: datetime
    name: str
    brand_name: str
    category: str
    model_number: str | None
    variant: str | None
    specifications: Mapping[str, str]
    price_amount: Decimal
    currency: str
    availability: str
    evidence_ref: str
    input_checksum: str
    content_checksum: str
    contract_version: str = OBSERVATION_CONTRACT_VERSION

    def __post_init__(self) -> None:
        for field_name in ("observation_id", "capture_id", "source_location_ref", "source_record_id"):
            object.__setattr__(self, field_name, require_safe_id(getattr(self, field_name), field_name))
        object.__setattr__(self, "source_location_name", require_text(self.source_location_name, "source_location_name", max_length=160))
        object.__setattr__(self, "source_domain", require_example_domain(self.source_domain, "source_domain"))
        object.__setattr__(self, "observed_at", require_timestamp(self.observed_at, "observed_at"))
        object.__setattr__(self, "name", require_text(self.name, "name", max_length=200))
        object.__setattr__(self, "brand_name", require_text(self.brand_name, "brand_name", max_length=120))
        object.__setattr__(self, "category", require_choice(self.category, "category", ALLOWED_CATEGORIES))
        object.__setattr__(self, "model_number", require_optional_text(self.model_number, "model_number", max_length=80))
        object.__setattr__(self, "variant", require_optional_text(self.variant, "variant", max_length=120))
        object.__setattr__(self, "specifications", MappingProxyType(require_specifications(self.specifications, "specifications")))
        object.__setattr__(self, "price_amount", require_decimal_amount(self.price_amount, "price_amount"))
        object.__setattr__(self, "currency", require_choice(self.currency, "currency", ("USD",)))
        object.__setattr__(self, "availability", require_choice(self.availability, "availability", ALLOWED_AVAILABILITY))
        evidence = require_text(self.evidence_ref, "evidence_ref", max_length=320)
        if "://" in evidence or evidence.startswith(("/", "\\")):
            raise ContractViolation("evidence_ref", "must be a relative evidence reference")
        object.__setattr__(self, "evidence_ref", evidence)
        object.__setattr__(self, "input_checksum", require_sha256(self.input_checksum, "input_checksum"))
        object.__setattr__(self, "content_checksum", require_sha256(self.content_checksum, "content_checksum"))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (OBSERVATION_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class SourceLocation:
    source_location_id: str
    external_ref: str
    name: str
    domain: str
    contract_version: str = SOURCE_LOCATION_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_location_id", require_safe_id(self.source_location_id, "source_location_id"))
        object.__setattr__(self, "external_ref", require_safe_id(self.external_ref, "external_ref"))
        object.__setattr__(self, "name", require_text(self.name, "name", max_length=160))
        object.__setattr__(self, "domain", require_example_domain(self.domain, "domain"))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (SOURCE_LOCATION_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class Brand:
    brand_id: str
    canonical_name: str
    normalized_name: str
    contract_version: str = BRAND_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "brand_id", require_safe_id(self.brand_id, "brand_id"))
        object.__setattr__(self, "canonical_name", require_text(self.canonical_name, "canonical_name", max_length=120))
        object.__setattr__(self, "normalized_name", require_text(self.normalized_name, "normalized_name", max_length=120))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (BRAND_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class CatalogItem:
    item_id: str
    canonical_name: str
    brand_id: str
    category: str
    model_number: str | None
    variant: str | None
    specifications: Mapping[str, str]
    status: str = "active"
    contract_version: str = ITEM_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "item_id", require_safe_id(self.item_id, "item_id"))
        object.__setattr__(self, "canonical_name", require_text(self.canonical_name, "canonical_name", max_length=200))
        object.__setattr__(self, "brand_id", require_safe_id(self.brand_id, "brand_id"))
        object.__setattr__(self, "category", require_choice(self.category, "category", ALLOWED_CATEGORIES))
        object.__setattr__(self, "model_number", require_optional_text(self.model_number, "model_number", max_length=80))
        object.__setattr__(self, "variant", require_optional_text(self.variant, "variant", max_length=120))
        object.__setattr__(self, "specifications", MappingProxyType(require_specifications(self.specifications, "specifications")))
        object.__setattr__(self, "status", require_choice(self.status, "status", ("active", "review")))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (ITEM_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class Offer:
    offer_id: str
    item_id: str
    source_location_id: str
    source_record_id: str
    observed_at: datetime
    price_amount: Decimal
    currency: str
    availability: str
    contract_version: str = OFFER_CONTRACT_VERSION

    def __post_init__(self) -> None:
        for field_name in ("offer_id", "item_id", "source_location_id", "source_record_id"):
            object.__setattr__(self, field_name, require_safe_id(getattr(self, field_name), field_name))
        object.__setattr__(self, "observed_at", require_timestamp(self.observed_at, "observed_at"))
        object.__setattr__(self, "price_amount", require_decimal_amount(self.price_amount, "price_amount"))
        object.__setattr__(self, "currency", require_choice(self.currency, "currency", ("USD",)))
        object.__setattr__(self, "availability", require_choice(self.availability, "availability", ALLOWED_AVAILABILITY))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (OFFER_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    review_id: str
    entity_type: str
    reason_code: str
    candidate_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    status: str = "open"
    contract_version: str = REVIEW_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "review_id", require_safe_id(self.review_id, "review_id"))
        object.__setattr__(self, "entity_type", require_choice(self.entity_type, "entity_type", ("catalog_item", "source_record")))
        object.__setattr__(self, "reason_code", require_safe_id(self.reason_code, "reason_code"))
        object.__setattr__(self, "candidate_refs", tuple(sorted(require_safe_id(item, "candidate_refs") for item in self.candidate_refs)))
        clean_evidence: list[str] = []
        for item in self.evidence_refs:
            value = require_text(item, "evidence_refs", max_length=320)
            if "://" in value or value.startswith(("/", "\\")):
                raise ContractViolation("evidence_refs", "must contain relative references")
            clean_evidence.append(value)
        object.__setattr__(self, "evidence_refs", tuple(sorted(clean_evidence)))
        object.__setattr__(self, "status", require_choice(self.status, "status", ("open", "resolved", "dismissed")))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (REVIEW_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class LineageRecord:
    lineage_id: str
    output_dataset: str
    output_record_id: str
    capture_id: str
    observation_id: str
    evidence_ref: str
    input_checksum: str
    contract_version: str = LINEAGE_CONTRACT_VERSION

    def __post_init__(self) -> None:
        for field_name in ("lineage_id", "output_record_id", "capture_id", "observation_id"):
            object.__setattr__(self, field_name, require_safe_id(getattr(self, field_name), field_name))
        object.__setattr__(self, "output_dataset", require_choice(self.output_dataset, "output_dataset", ("silver_catalog_items", "silver_offers")))
        evidence = require_text(self.evidence_ref, "evidence_ref", max_length=320)
        if "://" in evidence or evidence.startswith(("/", "\\")):
            raise ContractViolation("evidence_ref", "must be a relative reference")
        object.__setattr__(self, "evidence_ref", evidence)
        object.__setattr__(self, "input_checksum", require_sha256(self.input_checksum, "input_checksum"))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (LINEAGE_CONTRACT_VERSION,)))


@dataclass(frozen=True, slots=True)
class QuarantineRecord:
    quarantine_id: str
    capture_id: str
    reason_code: str
    scope: str
    evidence_ref: str
    message: str
    observation_id: str | None = None
    contract_version: str = QUARANTINE_CONTRACT_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "quarantine_id", require_safe_id(self.quarantine_id, "quarantine_id"))
        object.__setattr__(self, "capture_id", require_safe_id(self.capture_id, "capture_id"))
        object.__setattr__(self, "reason_code", require_safe_id(self.reason_code, "reason_code"))
        object.__setattr__(self, "scope", require_choice(self.scope, "scope", ("capture", "observation")))
        evidence = require_text(self.evidence_ref, "evidence_ref", max_length=320)
        if "://" in evidence or evidence.startswith(("/", "\\")):
            raise ContractViolation("evidence_ref", "must be a relative reference")
        object.__setattr__(self, "evidence_ref", evidence)
        object.__setattr__(self, "message", require_text(self.message, "message", max_length=240))
        object.__setattr__(self, "observation_id", require_optional_text(self.observation_id, "observation_id", max_length=128))
        object.__setattr__(self, "contract_version", require_choice(self.contract_version, "contract_version", (QUARANTINE_CONTRACT_VERSION,)))
