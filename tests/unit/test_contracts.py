from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
import unittest

from catalog_ingestion.contracts import (
    ContractViolation,
    ItemObservation,
    canonical_json_bytes,
    record_checksum,
)


class ContractTests(unittest.TestCase):
    def _observation(self, **overrides):
        values = {
            "observation_id": "obs-example-001",
            "capture_id": "cap-example-001",
            "source_location_ref": "location-example",
            "source_location_name": "Example Location",
            "source_domain": "contract-tests.example",
            "source_record_id": "record-example-001",
            "observed_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "name": "Example Device",
            "brand_name": "Example Labs",
            "category": "computer accessories",
            "model_number": "EX-1",
            "variant": "test",
            "specifications": {"ports": "four"},
            "price_amount": Decimal("19.99"),
            "currency": "USD",
            "availability": "in_stock",
            "evidence_ref": "captures/example.json#items/0",
            "input_checksum": "a" * 64,
            "content_checksum": "b" * 64,
        }
        values.update(overrides)
        return ItemObservation(**values)

    def test_reserved_domain_is_required(self):
        with self.assertRaises(ContractViolation):
            self._observation(source_domain="not-reserved.invalid")

    def test_money_precision_is_rejected(self):
        with self.assertRaises(ContractViolation):
            self._observation(price_amount=Decimal("19.999"))

    def test_specification_keys_are_strict(self):
        with self.assertRaises(ContractViolation):
            self._observation(specifications={"Port Count": "four"})

    def test_serialization_is_stable(self):
        first = self._observation(specifications={"zeta": "2", "alpha": "1"})
        second = self._observation(specifications={"alpha": "1", "zeta": "2"})
        self.assertEqual(canonical_json_bytes(first), canonical_json_bytes(second))
        self.assertEqual(record_checksum(first), record_checksum(second))

    def test_timezone_is_normalized(self):
        observation = self._observation(
            observed_at=datetime.fromisoformat("2026-01-01T05:00:00+05:00")
        )
        self.assertEqual(observation.observed_at, datetime(2026, 1, 1, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
