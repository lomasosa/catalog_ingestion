"""Public contracts for the catalog ingestion backend."""

from .models import (
    ALLOWED_AVAILABILITY,
    ALLOWED_CATEGORIES,
    Brand,
    CaptureEnvelope,
    CatalogItem,
    ItemObservation,
    LineageRecord,
    Offer,
    QuarantineRecord,
    ReviewRecord,
    SourceLocation,
)
from .serialization import canonical_json_bytes, canonical_json_text, record_checksum
from .validation import ContractViolation

__all__ = [
    "ALLOWED_AVAILABILITY",
    "ALLOWED_CATEGORIES",
    "Brand",
    "CaptureEnvelope",
    "CatalogItem",
    "ContractViolation",
    "ItemObservation",
    "LineageRecord",
    "Offer",
    "QuarantineRecord",
    "ReviewRecord",
    "SourceLocation",
    "canonical_json_bytes",
    "canonical_json_text",
    "record_checksum",
]
