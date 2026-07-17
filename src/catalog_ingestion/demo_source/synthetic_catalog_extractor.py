"""Strict extractor for the newly authored synthetic catalog schema."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from hashlib import sha256
import json

from catalog_ingestion.contracts import CaptureEnvelope, ItemObservation
from catalog_ingestion.contracts.serialization import canonical_json_bytes, sha256_bytes, sha256_file
from catalog_ingestion.contracts.validation import ContractViolation


class ExtractionFailure(ValueError):
    """Structured, payload-safe extraction failure."""

    def __init__(self, reason_code: str, evidence_ref: str, message: str) -> None:
        self.reason_code = reason_code
        self.evidence_ref = evidence_ref
        self.safe_message = message
        super().__init__(f"{reason_code}: {message}")


_SCHEMA_VERSION = "synthetic-catalog.v1"
_CAPTURE_KEYS = frozenset({"schema_version", "source_location", "items"})
_LOCATION_KEYS = frozenset({"external_ref", "name", "domain"})
_ITEM_KEYS = frozenset(
    {
        "source_record_id",
        "name",
        "brand",
        "category",
        "model_number",
        "variant",
        "specifications",
        "offer",
    }
)
_OFFER_KEYS = frozenset({"amount", "currency", "availability"})


def _check_object_keys(
    value: object,
    *,
    allowed: frozenset[str],
    required: frozenset[str],
    evidence_ref: str,
    field_path: str,
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ExtractionFailure(
            "CONTRACT_INVALID_TYPE",
            evidence_ref,
            f"{field_path} must be an object",
        )
    keys = set(value)
    unknown = sorted(keys - allowed)
    if unknown:
        raise ExtractionFailure(
            "SCHEMA_DRIFT",
            evidence_ref,
            f"{field_path} contains unsupported fields: {', '.join(unknown)}",
        )
    missing = sorted(required - keys)
    if missing:
        raise ExtractionFailure(
            "CONTRACT_MISSING_FIELD",
            evidence_ref,
            f"{field_path} is missing required fields: {', '.join(missing)}",
        )
    return value


def _observation_id(capture_id: str, index: int, content_checksum: str) -> str:
    material = f"{capture_id}:{index}:{content_checksum}".encode("utf-8")
    return f"obs-{sha256(material).hexdigest()[:20]}"


class SyntheticCatalogExtractor:
    """Convert a local synthetic capture into strict item observations."""

    def extract(self, capture: CaptureEnvelope) -> list[ItemObservation]:
        payload_path = capture.payload_path
        if sha256_file(payload_path) != capture.payload_checksum:
            raise ExtractionFailure(
                "CAPTURE_CHECKSUM_MISMATCH",
                capture.payload_ref,
                "capture bytes no longer match the indexed checksum",
            )
        try:
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
        except UnicodeDecodeError as exc:
            raise ExtractionFailure(
                "MALFORMED_TEXT",
                capture.payload_ref,
                "capture is not valid UTF-8 text",
            ) from exc
        except json.JSONDecodeError as exc:
            raise ExtractionFailure(
                "MALFORMED_JSON",
                capture.payload_ref,
                "capture is not valid JSON",
            ) from exc
        except OSError as exc:
            raise ExtractionFailure(
                "CAPTURE_READ_ERROR",
                capture.payload_ref,
                "capture could not be read",
            ) from exc

        root = _check_object_keys(
            payload,
            allowed=_CAPTURE_KEYS,
            required=_CAPTURE_KEYS,
            evidence_ref=capture.payload_ref,
            field_path="capture",
        )
        if root["schema_version"] != _SCHEMA_VERSION:
            raise ExtractionFailure(
                "UNSUPPORTED_SCHEMA_VERSION",
                capture.payload_ref,
                "capture schema version is not supported",
            )
        location = _check_object_keys(
            root["source_location"],
            allowed=_LOCATION_KEYS,
            required=_LOCATION_KEYS,
            evidence_ref=f"{capture.payload_ref}#source_location",
            field_path="source_location",
        )
        if location["external_ref"] != capture.source_location_ref or location["domain"] != capture.source_domain:
            raise ExtractionFailure(
                "CAPTURE_METADATA_MISMATCH",
                f"{capture.payload_ref}#source_location",
                "source-location metadata does not match the fixture index",
            )
        raw_items = root["items"]
        if not isinstance(raw_items, list) or not raw_items:
            raise ExtractionFailure(
                "CONTRACT_INVALID_TYPE",
                f"{capture.payload_ref}#items",
                "items must be a non-empty list",
            )

        observations: list[ItemObservation] = []
        for index, raw_item in enumerate(raw_items):
            evidence_ref = f"{capture.payload_ref}#items/{index}"
            item = _check_object_keys(
                raw_item,
                allowed=_ITEM_KEYS,
                required=_ITEM_KEYS,
                evidence_ref=evidence_ref,
                field_path=f"items[{index}]",
            )
            offer = _check_object_keys(
                item["offer"],
                allowed=_OFFER_KEYS,
                required=_OFFER_KEYS,
                evidence_ref=f"{evidence_ref}/offer",
                field_path=f"items[{index}].offer",
            )
            normalized_content = {
                "source_location_ref": location["external_ref"],
                "source_record_id": item["source_record_id"],
                "name": item["name"],
                "brand_name": item["brand"],
                "category": item["category"],
                "model_number": item["model_number"],
                "variant": item["variant"],
                "specifications": item["specifications"],
                "price_amount": offer["amount"],
                "currency": offer["currency"],
                "availability": offer["availability"],
            }
            content_checksum = sha256_bytes(canonical_json_bytes(normalized_content))
            try:
                observation = ItemObservation(
                    observation_id=_observation_id(capture.capture_id, index, content_checksum),
                    capture_id=capture.capture_id,
                    source_location_ref=str(location["external_ref"]),
                    source_location_name=str(location["name"]),
                    source_domain=str(location["domain"]),
                    source_record_id=str(item["source_record_id"]),
                    observed_at=capture.observed_at,
                    name=str(item["name"]),
                    brand_name=str(item["brand"]),
                    category=str(item["category"]),
                    model_number=item["model_number"] if item["model_number"] is None else str(item["model_number"]),
                    variant=item["variant"] if item["variant"] is None else str(item["variant"]),
                    specifications=item["specifications"],
                    price_amount=Decimal(str(offer["amount"])),
                    currency=str(offer["currency"]),
                    availability=str(offer["availability"]),
                    evidence_ref=evidence_ref,
                    input_checksum=capture.payload_checksum,
                    content_checksum=content_checksum,
                )
            except (ContractViolation, ArithmeticError, ValueError) as exc:
                field_path = getattr(exc, "field_path", "item")
                raise ExtractionFailure(
                    "CONTRACT_INVALID_VALUE",
                    evidence_ref,
                    f"{field_path} failed contract validation",
                ) from exc
            observations.append(observation)
        return observations
