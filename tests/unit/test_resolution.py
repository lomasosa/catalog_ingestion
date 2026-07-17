from __future__ import annotations

import unittest

from catalog_ingestion.demo_source import SyntheticCatalogExtractor
from catalog_ingestion.resolution import DeterministicResolutionEngine

from tests.support import captures


class ResolutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        extractor = SyntheticCatalogExtractor()
        cls.by_id = {}
        for capture in captures():
            try:
                cls.by_id[capture.capture_id] = extractor.extract(capture)
            except Exception:
                cls.by_id[capture.capture_id] = []

    def test_exact_duplicate_is_suppressed(self):
        result = DeterministicResolutionEngine().resolve(self.by_id["cap-004"])
        self.assertEqual(result.duplicate_suppressed_count, 1)
        self.assertEqual(len(result.offers), 1)
        self.assertEqual(len(result.quarantines), 0)

    def test_conflicting_duplicate_is_quarantined_and_reviewed(self):
        result = DeterministicResolutionEngine().resolve(self.by_id["cap-007"])
        self.assertEqual(len(result.offers), 0)
        self.assertEqual(len(result.quarantines), 2)
        self.assertEqual(len(result.reviews), 1)
        self.assertEqual(result.reviews[0].reason_code, "DUPLICATE_KEY_CONFLICT")

    def test_same_model_across_locations_resolves_to_one_item(self):
        observations = self.by_id["cap-001"] + self.by_id["cap-002"]
        result = DeterministicResolutionEngine().resolve(observations)
        mouse_items = [item for item in result.catalog_items if item.canonical_name == "Northstar Wireless Mouse"]
        mouse_offers = [offer for offer in result.offers if offer.item_id == mouse_items[0].item_id]
        self.assertEqual(len(mouse_items), 1)
        self.assertEqual(len(mouse_offers), 2)

    def test_resolution_is_order_independent(self):
        observations = self.by_id["cap-001"] + self.by_id["cap-002"] + self.by_id["cap-003"]
        engine = DeterministicResolutionEngine()
        first = engine.resolve(observations)
        second = engine.resolve(reversed(observations))
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
