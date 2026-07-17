from __future__ import annotations

from pathlib import Path
import unittest

from tests.support import EXAMPLE_ROOT, FIXTURE_ROOT


class PackageFixtureCopyTests(unittest.TestCase):
    def test_example_fixture_copy_matches_runtime_fixture_bytes(self):
        runtime_files = sorted(
            path.relative_to(FIXTURE_ROOT)
            for path in FIXTURE_ROOT.rglob("*")
            if path.is_file()
        )
        example_files = sorted(
            path.relative_to(EXAMPLE_ROOT)
            for path in EXAMPLE_ROOT.rglob("*")
            if path.is_file() and "expected" not in path.parts and path.name != "README.md"
        )
        self.assertEqual(runtime_files, example_files)
        for relative in runtime_files:
            self.assertEqual(
                (FIXTURE_ROOT / relative).read_bytes(),
                (EXAMPLE_ROOT / relative).read_bytes(),
                str(relative),
            )


if __name__ == "__main__":
    unittest.main()
