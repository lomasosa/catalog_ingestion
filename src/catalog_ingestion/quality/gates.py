"""Post-extraction data-quality gates."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from catalog_ingestion.contracts import ItemObservation, QuarantineRecord
from catalog_ingestion.contracts.serialization import canonical_json_bytes, sha256_bytes


@dataclass(frozen=True, slots=True)
class QualityIssue:
    reason_code: str
    message: str


def observation_content(observation: ItemObservation) -> dict[str, object]:
    """Return the content fields covered by the observation checksum."""

    return {
        "source_location_ref": observation.source_location_ref,
        "source_record_id": observation.source_record_id,
        "name": observation.name,
        "brand_name": observation.brand_name,
        "category": observation.category,
        "model_number": observation.model_number,
        "variant": observation.variant,
        "specifications": observation.specifications,
        "price_amount": observation.price_amount,
        "currency": observation.currency,
        "availability": observation.availability,
    }


class ObservationQualityGate:
    """Apply deterministic, documented demo quality rules."""

    def evaluate(self, observation: ItemObservation) -> tuple[QualityIssue, ...]:
        issues: list[QualityIssue] = []
        if observation.model_number is None:
            issues.append(
                QualityIssue(
                    reason_code="MODEL_NUMBER_REQUIRED",
                    message="the synthetic demo requires a model number",
                )
            )
        if not observation.specifications:
            issues.append(
                QualityIssue(
                    reason_code="SPECIFICATIONS_REQUIRED",
                    message="at least one specification is required",
                )
            )
        expected_checksum = sha256_bytes(canonical_json_bytes(observation_content(observation)))
        if expected_checksum != observation.content_checksum:
            issues.append(
                QualityIssue(
                    reason_code="OBSERVATION_CHECKSUM_MISMATCH",
                    message="observation content does not match its checksum",
                )
            )
        if "#items/" not in observation.evidence_ref:
            issues.append(
                QualityIssue(
                    reason_code="EVIDENCE_REFERENCE_INVALID",
                    message="observation evidence must identify its item position",
                )
            )
        return tuple(sorted(issues, key=lambda issue: issue.reason_code))


def quarantine_for_quality_issue(
    observation: ItemObservation,
    issue: QualityIssue,
) -> QuarantineRecord:
    material = f"{observation.observation_id}:{issue.reason_code}".encode("utf-8")
    return QuarantineRecord(
        quarantine_id=f"quarantine-{sha256(material).hexdigest()[:20]}",
        capture_id=observation.capture_id,
        observation_id=observation.observation_id,
        reason_code=issue.reason_code,
        scope="observation",
        evidence_ref=observation.evidence_ref,
        message=issue.message,
    )
