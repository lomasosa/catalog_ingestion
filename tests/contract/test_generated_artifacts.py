from __future__ import annotations

import json
from pathlib import Path
import unittest

from catalog_ingestion.publication import verify_artifact_manifest

from tests.support import EXPECTED_ROOT


class GeneratedArtifactContractTests(unittest.TestCase):
    def test_golden_manifest_verifies(self):
        report = verify_artifact_manifest(EXPECTED_ROOT)
        self.assertEqual(report["run_id"], "run-8ea7d48b8406e3a85659")
        self.assertEqual(report["verified_artifact_count"], 11)

    def test_golden_records_have_relative_evidence(self):
        for relative in (
            "bronze/observations.jsonl",
            "silver/lineage.jsonl",
            "quarantine/records.jsonl",
            "control/reviews.jsonl",
        ):
            for line in (EXPECTED_ROOT / relative).read_text(encoding="utf-8").splitlines():
                if not line:
                    continue
                record = json.loads(line)
                values = []
                if "evidence_ref" in record:
                    values.append(record["evidence_ref"])
                values.extend(record.get("evidence_refs", []))
                self.assertTrue(all(not str(value).startswith("/") for value in values))
                self.assertTrue(all("://" not in str(value) for value in values))

    def test_golden_events_do_not_contain_payload_bodies_or_paths(self):
        text = (EXPECTED_ROOT / "logs" / "events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("source_location\": {", text)
        self.assertNotIn("/private/", text)
        self.assertIn("[redacted]", text)


if __name__ == "__main__":
    unittest.main()
