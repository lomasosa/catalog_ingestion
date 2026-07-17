from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from catalog_ingestion.publication import AtomicDatasetWriter, PublicationConflict
from catalog_ingestion.storage import ControlStore, ControlStoreConflict, PathSafetyError


class PublicationAndStorageTests(unittest.TestCase):
    def test_atomic_writer_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            writer = AtomicDatasetWriter(Path(directory))
            first = writer.write_json("control/example.json", {"value": 1})
            second = writer.write_json("control/example.json", {"value": 1})
            self.assertEqual(first.status, "created")
            self.assertEqual(second.status, "unchanged")
            self.assertEqual(first.sha256, second.sha256)

    def test_atomic_writer_fails_on_conflicting_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            writer = AtomicDatasetWriter(Path(directory))
            writer.write_json("control/example.json", {"value": 1})
            with self.assertRaises(PublicationConflict):
                writer.write_json("control/example.json", {"value": 2})

    def test_atomic_writer_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            writer = AtomicDatasetWriter(Path(directory))
            with self.assertRaises(PathSafetyError):
                writer.write_json("../escape.json", {"value": 1})

    def test_control_store_verifies_completed_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            with ControlStore(Path(directory) / "control.db") as store:
                store.begin_run(
                    run_id="run-example",
                    fixture_set_id="fixture-example",
                    input_digest="a" * 64,
                    pipeline_contract_version="catalog-ingestion.v1",
                )
                store.complete_run(
                    run_id="run-example",
                    release_digest="b" * 64,
                    summary={"count": 1},
                )
                store.complete_run(
                    run_id="run-example",
                    release_digest="b" * 64,
                    summary={"count": 1},
                )
                with self.assertRaises(ControlStoreConflict):
                    store.complete_run(
                        run_id="run-example",
                        release_digest="c" * 64,
                        summary={"count": 2},
                    )


if __name__ == "__main__":
    unittest.main()
