from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from catalog_ingestion.demo_source import LocalFixtureCaptureSource, SyntheticCatalogExtractor
from catalog_ingestion.pipeline import verify_replay

from tests.support import EXPECTED_ROOT, FIXTURE_ROOT, run_pipeline


class ReplayAndGoldenTests(unittest.TestCase):
    def test_replay_changes_no_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            result = verify_replay(
                source=LocalFixtureCaptureSource(FIXTURE_ROOT),
                extractor=SyntheticCatalogExtractor(),
                output_root=Path(directory),
            )
            self.assertEqual(result.replay_changed_artifacts, 0)
            self.assertEqual(result.release_digest, "d8c0eb370419cb5c095dc2f9484d356809f54e5d26818aa122e04b663b3b0130")

    def test_generated_outputs_match_golden_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_pipeline(Path(directory))
            expected_files = sorted(
                path.relative_to(EXPECTED_ROOT)
                for path in EXPECTED_ROOT.rglob("*")
                if path.is_file()
            )
            actual_files = sorted(
                path.relative_to(result.run_directory)
                for path in result.run_directory.rglob("*")
                if path.is_file()
            )
            self.assertEqual(actual_files, expected_files)
            for relative in expected_files:
                self.assertEqual(
                    (result.run_directory / relative).read_bytes(),
                    (EXPECTED_ROOT / relative).read_bytes(),
                    str(relative),
                )


if __name__ == "__main__":
    unittest.main()
