from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from catalog_ingestion.demo_source import (
    FixtureIntegrityError,
    FixtureSourceError,
    LocalFixtureCaptureSource,
)
from catalog_ingestion.pipeline import create_run_context

from tests.support import FIXTURE_ROOT


class FixtureSourceTests(unittest.TestCase):
    def test_indexed_captures_are_stable(self):
        source = LocalFixtureCaptureSource(FIXTURE_ROOT)
        context = create_run_context(
            fixture_set_id=source.fixture_set_id,
            input_digest=source.input_digest,
            output_root=Path("build/test-fixtures"),
        )
        captures = list(source.iter_captures(context))
        self.assertEqual([capture.capture_id for capture in captures], [f"cap-{i:03d}" for i in range(1, 10)])
        self.assertEqual(source.input_digest, "e1d11db2a745318bdc02539c49e9359b02cb53bd9495620e8f091343643276b8")

    def test_url_shaped_root_is_rejected(self):
        with self.assertRaises(FixtureSourceError):
            LocalFixtureCaptureSource("scheme://fixture")

    def test_parent_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "fixtures"
            shutil.copytree(FIXTURE_ROOT, root)
            index_path = root / "capture_index.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["captures"][0]["path"] = "../outside.json"
            index_path.write_text(json.dumps(index), encoding="utf-8")
            with self.assertRaises(FixtureIntegrityError):
                LocalFixtureCaptureSource(root)

    def test_checksum_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "fixtures"
            shutil.copytree(FIXTURE_ROOT, root)
            payload = root / "captures" / "cap-001.json"
            payload.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(FixtureIntegrityError):
                LocalFixtureCaptureSource(root)

    def test_duplicate_capture_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "fixtures"
            shutil.copytree(FIXTURE_ROOT, root)
            index_path = root / "capture_index.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["captures"][1]["capture_id"] = index["captures"][0]["capture_id"]
            index_path.write_text(json.dumps(index), encoding="utf-8")
            with self.assertRaises(FixtureSourceError):
                LocalFixtureCaptureSource(root)


if __name__ == "__main__":
    unittest.main()
