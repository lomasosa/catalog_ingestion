from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from catalog_ingestion.publication import verify_artifact_manifest

from tests.support import load_jsonl, run_pipeline


class PipelineIntegrationTests(unittest.TestCase):
    def test_pipeline_publishes_expected_counts_and_lineage(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_pipeline(Path(directory))
            counts = result.summary["counts"]
            self.assertEqual(counts["captures"], 9)
            self.assertEqual(counts["bronze_observations"], 13)
            self.assertEqual(counts["catalog_items"], 7)
            self.assertEqual(counts["offers"], 10)
            self.assertEqual(counts["lineage_records"], 20)
            self.assertEqual(counts["quarantines"], 6)
            self.assertEqual(counts["reviews"], 1)
            lineage = load_jsonl(result.run_directory / "silver" / "lineage.jsonl")
            self.assertEqual(len(lineage), 20)
            self.assertTrue(all(not str(row["evidence_ref"]).startswith("/") for row in lineage))

    def test_artifact_manifest_verifies(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_pipeline(Path(directory))
            report = verify_artifact_manifest(result.run_directory)
            self.assertEqual(report["run_id"], result.run_id)
            self.assertEqual(report["release_digest"], result.release_digest)
            self.assertEqual(report["verified_artifact_count"], 11)

    def test_quarantine_reason_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_pipeline(Path(directory))
            quarantines = load_jsonl(result.run_directory / "quarantine" / "records.jsonl")
            reasons = {row["reason_code"] for row in quarantines}
            self.assertEqual(
                reasons,
                {
                    "CONTRACT_MISSING_FIELD",
                    "DUPLICATE_KEY_CONFLICT",
                    "MALFORMED_JSON",
                    "SCHEMA_DRIFT",
                    "UNSUPPORTED_SCHEMA_VERSION",
                },
            )

    def test_control_database_contains_transactional_state(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            result = run_pipeline(output)
            database = output / "control" / "control.db"
            with sqlite3.connect(database) as connection:
                run_row = connection.execute(
                    "SELECT status, release_digest FROM runs WHERE run_id = ?",
                    (result.run_id,),
                ).fetchone()
                publication_count = connection.execute("SELECT COUNT(*) FROM publications").fetchone()[0]
                review_count = connection.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
                quarantine_count = connection.execute("SELECT COUNT(*) FROM quarantines").fetchone()[0]
            self.assertEqual(run_row, ("completed", result.release_digest))
            self.assertEqual(publication_count, 12)
            self.assertEqual(review_count, 1)
            self.assertEqual(quarantine_count, 6)

    def test_raw_layer_contains_metadata_not_payload_bodies(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_pipeline(Path(directory))
            raw = load_jsonl(result.run_directory / "raw" / "capture_manifest.jsonl")
            self.assertEqual(len(raw), 9)
            self.assertTrue(all("fixture_root" not in row for row in raw))
            self.assertTrue(all("items" not in row for row in raw))


if __name__ == "__main__":
    unittest.main()
