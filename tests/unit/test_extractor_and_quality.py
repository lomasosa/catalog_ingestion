from __future__ import annotations

from dataclasses import replace
import unittest

from catalog_ingestion.demo_source import ExtractionFailure, SyntheticCatalogExtractor
from catalog_ingestion.quality import ObservationQualityGate

from tests.support import captures


class ExtractorAndQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture_map = {capture.capture_id: capture for capture in captures()}
        cls.extractor = SyntheticCatalogExtractor()

    def test_valid_capture_extracts_three_observations(self):
        observations = self.extractor.extract(self.capture_map["cap-001"])
        self.assertEqual(len(observations), 3)
        self.assertEqual(observations[0].capture_id, "cap-001")

    def test_missing_field_is_quarantinable(self):
        with self.assertRaises(ExtractionFailure) as raised:
            self.extractor.extract(self.capture_map["cap-005"])
        self.assertEqual(raised.exception.reason_code, "CONTRACT_MISSING_FIELD")

    def test_schema_drift_is_quarantinable(self):
        with self.assertRaises(ExtractionFailure) as raised:
            self.extractor.extract(self.capture_map["cap-006"])
        self.assertEqual(raised.exception.reason_code, "SCHEMA_DRIFT")

    def test_malformed_json_is_quarantinable(self):
        with self.assertRaises(ExtractionFailure) as raised:
            self.extractor.extract(self.capture_map["cap-008"])
        self.assertEqual(raised.exception.reason_code, "MALFORMED_JSON")

    def test_unsupported_version_is_quarantinable(self):
        with self.assertRaises(ExtractionFailure) as raised:
            self.extractor.extract(self.capture_map["cap-009"])
        self.assertEqual(raised.exception.reason_code, "UNSUPPORTED_SCHEMA_VERSION")

    def test_quality_gate_detects_checksum_tampering(self):
        observation = self.extractor.extract(self.capture_map["cap-001"])[0]
        tampered = replace(observation, content_checksum="0" * 64)
        issues = ObservationQualityGate().evaluate(tampered)
        self.assertIn("OBSERVATION_CHECKSUM_MISMATCH", {issue.reason_code for issue in issues})


if __name__ == "__main__":
    unittest.main()
