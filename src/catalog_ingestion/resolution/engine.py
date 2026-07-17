"""Simple deterministic entity resolution and duplicate control."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import timezone
from hashlib import sha256
from typing import Iterable

from catalog_ingestion.contracts import (
    Brand,
    CatalogItem,
    ItemObservation,
    LineageRecord,
    Offer,
    QuarantineRecord,
    ReviewRecord,
    SourceLocation,
)
from catalog_ingestion.contracts.serialization import canonical_json_bytes
from catalog_ingestion.quality.gates import observation_content

from .canonicalize import item_resolution_key, normalize_label, stable_id


@dataclass(frozen=True, slots=True)
class ResolutionResult:
    source_locations: tuple[SourceLocation, ...]
    brands: tuple[Brand, ...]
    catalog_items: tuple[CatalogItem, ...]
    offers: tuple[Offer, ...]
    reviews: tuple[ReviewRecord, ...]
    quarantines: tuple[QuarantineRecord, ...]
    lineage: tuple[LineageRecord, ...]
    duplicate_suppressed_count: int


def _duplicate_group_key(observation: ItemObservation) -> tuple[str, str, str]:
    return (
        observation.capture_id,
        observation.source_location_ref,
        observation.source_record_id,
    )


def _item_attributes(observation: ItemObservation) -> bytes:
    return canonical_json_bytes(
        {
            "name": normalize_label(observation.name),
            "brand": normalize_label(observation.brand_name),
            "category": observation.category,
            "model_number": normalize_label(observation.model_number or ""),
            "variant": normalize_label(observation.variant or ""),
            "specifications": observation.specifications,
        }
    )


class DeterministicResolutionEngine:
    """Resolve exact normalized keys and route ambiguity to review."""

    def resolve(self, observations: Iterable[ItemObservation]) -> ResolutionResult:
        ordered = sorted(
            observations,
            key=lambda item: (
                item.capture_id,
                item.source_location_ref,
                item.source_record_id,
                item.observation_id,
            ),
        )
        duplicate_groups: dict[tuple[str, str, str], list[ItemObservation]] = defaultdict(list)
        for observation in ordered:
            duplicate_groups[_duplicate_group_key(observation)].append(observation)

        retained: list[ItemObservation] = []
        reviews: list[ReviewRecord] = []
        quarantines: list[QuarantineRecord] = []
        duplicate_suppressed = 0

        for group_key in sorted(duplicate_groups):
            group = sorted(duplicate_groups[group_key], key=lambda item: item.observation_id)
            checksums = {item.content_checksum for item in group}
            if len(checksums) == 1:
                retained.append(group[0])
                duplicate_suppressed += len(group) - 1
                continue

            review_id = stable_id("review", *group_key, *sorted(checksums))
            reviews.append(
                ReviewRecord(
                    review_id=review_id,
                    entity_type="source_record",
                    reason_code="DUPLICATE_KEY_CONFLICT",
                    candidate_refs=tuple(item.observation_id for item in group),
                    evidence_refs=tuple(item.evidence_ref for item in group),
                )
            )
            for item in group:
                quarantine_id = stable_id(
                    "quarantine",
                    item.observation_id,
                    "DUPLICATE_KEY_CONFLICT",
                )
                quarantines.append(
                    QuarantineRecord(
                        quarantine_id=quarantine_id,
                        capture_id=item.capture_id,
                        observation_id=item.observation_id,
                        reason_code="DUPLICATE_KEY_CONFLICT",
                        scope="observation",
                        evidence_ref=item.evidence_ref,
                        message="conflicting records share the same capture-scoped source key",
                    )
                )

        retained.sort(key=lambda item: item.observation_id)

        source_locations: dict[str, SourceLocation] = {}
        brands: dict[str, Brand] = {}
        item_groups: dict[str, list[ItemObservation]] = defaultdict(list)

        for observation in retained:
            location_id = stable_id(
                "location",
                observation.source_location_ref,
                observation.source_domain,
            )
            source_locations.setdefault(
                location_id,
                SourceLocation(
                    source_location_id=location_id,
                    external_ref=observation.source_location_ref,
                    name=observation.source_location_name,
                    domain=observation.source_domain,
                ),
            )
            normalized_brand = normalize_label(observation.brand_name)
            brand_id = stable_id("brand", normalized_brand)
            current_brand = brands.get(brand_id)
            candidate_name = observation.brand_name
            if current_brand is None or (candidate_name.casefold(), candidate_name) < (
                current_brand.canonical_name.casefold(),
                current_brand.canonical_name,
            ):
                brands[brand_id] = Brand(
                    brand_id=brand_id,
                    canonical_name=candidate_name,
                    normalized_name=normalized_brand,
                )
            key = item_resolution_key(
                brand_name=observation.brand_name,
                name=observation.name,
                model_number=observation.model_number,
                variant=observation.variant,
            )
            item_groups[key].append(observation)

        catalog_items: dict[str, CatalogItem] = {}
        observation_to_item: dict[str, str] = {}
        for key in sorted(item_groups):
            group = sorted(item_groups[key], key=lambda item: item.observation_id)
            primary = group[0]
            item_id = stable_id("item", key)
            normalized_brand = normalize_label(primary.brand_name)
            brand_id = stable_id("brand", normalized_brand)
            attribute_fingerprints = {_item_attributes(item) for item in group}
            status = "active"
            if len(attribute_fingerprints) > 1:
                status = "review"
                reviews.append(
                    ReviewRecord(
                        review_id=stable_id(
                            "review",
                            item_id,
                            "ATTRIBUTE_CONFLICT",
                            *sorted(item.observation_id for item in group),
                        ),
                        entity_type="catalog_item",
                        reason_code="ATTRIBUTE_CONFLICT",
                        candidate_refs=tuple(item.observation_id for item in group),
                        evidence_refs=tuple(item.evidence_ref for item in group),
                    )
                )
            canonical_name = min(
                (item.name for item in group),
                key=lambda value: (value.casefold(), value),
            )
            catalog_items[item_id] = CatalogItem(
                item_id=item_id,
                canonical_name=canonical_name,
                brand_id=brand_id,
                category=primary.category,
                model_number=primary.model_number,
                variant=primary.variant,
                specifications=primary.specifications,
                status=status,
            )
            for item in group:
                observation_to_item[item.observation_id] = item_id

        offers: dict[str, Offer] = {}
        lineage: list[LineageRecord] = []
        for observation in retained:
            item_id = observation_to_item[observation.observation_id]
            location_id = stable_id(
                "location",
                observation.source_location_ref,
                observation.source_domain,
            )
            timestamp = observation.observed_at.astimezone(timezone.utc).isoformat()
            offer_id = stable_id(
                "offer",
                location_id,
                observation.source_record_id,
                timestamp,
            )
            offer = Offer(
                offer_id=offer_id,
                item_id=item_id,
                source_location_id=location_id,
                source_record_id=observation.source_record_id,
                observed_at=observation.observed_at,
                price_amount=observation.price_amount,
                currency=observation.currency,
                availability=observation.availability,
            )
            existing = offers.get(offer_id)
            if existing is not None and existing != offer:
                raise RuntimeError("deterministic offer identity collision")
            offers[offer_id] = offer

            lineage.append(
                LineageRecord(
                    lineage_id=stable_id(
                        "lineage",
                        "silver_catalog_items",
                        item_id,
                        observation.observation_id,
                    ),
                    output_dataset="silver_catalog_items",
                    output_record_id=item_id,
                    capture_id=observation.capture_id,
                    observation_id=observation.observation_id,
                    evidence_ref=observation.evidence_ref,
                    input_checksum=observation.input_checksum,
                )
            )
            lineage.append(
                LineageRecord(
                    lineage_id=stable_id(
                        "lineage",
                        "silver_offers",
                        offer_id,
                        observation.observation_id,
                    ),
                    output_dataset="silver_offers",
                    output_record_id=offer_id,
                    capture_id=observation.capture_id,
                    observation_id=observation.observation_id,
                    evidence_ref=observation.evidence_ref,
                    input_checksum=observation.input_checksum,
                )
            )

        return ResolutionResult(
            source_locations=tuple(sorted(source_locations.values(), key=lambda item: item.source_location_id)),
            brands=tuple(sorted(brands.values(), key=lambda item: item.brand_id)),
            catalog_items=tuple(sorted(catalog_items.values(), key=lambda item: item.item_id)),
            offers=tuple(sorted(offers.values(), key=lambda item: item.offer_id)),
            reviews=tuple(sorted(reviews, key=lambda item: item.review_id)),
            quarantines=tuple(sorted(quarantines, key=lambda item: item.quarantine_id)),
            lineage=tuple(sorted(lineage, key=lambda item: item.lineage_id)),
            duplicate_suppressed_count=duplicate_suppressed,
        )
