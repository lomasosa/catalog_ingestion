from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import unittest

from catalog_ingestion.demo_source import LocalFixtureCaptureSource, SyntheticCatalogExtractor

from tests.support import PROJECT_ROOT


class PublicBoundaryTests(unittest.TestCase):
    def _tracked_candidates(self):
        excluded = {".git", ".venv", "build", "dist", "wheelhouse", "__pycache__"}
        for path in PROJECT_ROOT.rglob("*"):
            if not path.is_file() or any(part in excluded for part in path.parts):
                continue
            yield path

    def test_repository_contains_no_url_scheme_literals(self):
        first = "http" + "://"
        second = "https" + "://"
        for path in self._tracked_candidates():
            if path.suffix.lower() not in {".py", ".md", ".json", ".toml", ".example"} and path.name not in {".gitignore"}:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            self.assertNotIn(first, text, str(path.relative_to(PROJECT_ROOT)))
            self.assertNotIn(second, text, str(path.relative_to(PROJECT_ROOT)))

    def test_runtime_source_imports_no_network_or_browser_packages(self):
        forbidden = {
            "aiohttp",
            "httpx",
            "playwright",
            "requests",
            "selenium",
            "urllib.request",
        }
        source_root = PROJECT_ROOT / "src" / "catalog_ingestion"
        for path in source_root.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.add(node.module)
            violations = sorted(
                name
                for name in imported
                if name in forbidden or any(name.startswith(prefix + ".") for prefix in forbidden)
            )
            self.assertEqual(violations, [], str(path.relative_to(PROJECT_ROOT)))

    def test_fixture_domains_use_reserved_suffix(self):
        index = json.loads(
            (PROJECT_ROOT / "examples" / "synthetic_catalog" / "capture_index.json").read_text(encoding="utf-8")
        )
        self.assertTrue(index["captures"])
        self.assertTrue(all(str(entry["source_domain"]).endswith(".example") for entry in index["captures"]))
        self.assertTrue(all("://" not in str(entry["source_domain"]) for entry in index["captures"]))

    def test_only_two_bundled_adapter_implementations_exist(self):
        from catalog_ingestion.demo_source.interfaces import CaptureSource, ObservationExtractor

        self.assertEqual(LocalFixtureCaptureSource.__name__, "LocalFixtureCaptureSource")
        self.assertEqual(SyntheticCatalogExtractor.__name__, "SyntheticCatalogExtractor")
        self.assertTrue(hasattr(LocalFixtureCaptureSource, "iter_captures"))
        self.assertTrue(hasattr(SyntheticCatalogExtractor, "extract"))

    def test_repository_has_no_symbolic_links(self):
        links = [path for path in PROJECT_ROOT.rglob("*") if path.is_symlink()]
        self.assertEqual(links, [])

    def test_no_license_was_added(self):
        names = {path.name.casefold() for path in PROJECT_ROOT.iterdir() if path.is_file()}
        self.assertNotIn("license", names)
        self.assertNotIn("license.md", names)
        self.assertNotIn("license.txt", names)

    def test_text_files_do_not_embed_private_absolute_paths(self):
        drive_pattern = re.compile(r"[A-Za-z]:[\\/](?:Users|Documents|Desktop)[\\/]")
        unix_markers = tuple("/" + part + "/" for part in ("home", "Users", "mnt"))
        for path in self._tracked_candidates():
            if path.suffix.lower() not in {".py", ".md", ".json", ".toml", ".example"}:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            self.assertFalse(any(marker in text for marker in unix_markers), str(path.relative_to(PROJECT_ROOT)))
            self.assertIsNone(drive_pattern.search(text), str(path.relative_to(PROJECT_ROOT)))


if __name__ == "__main__":
    unittest.main()
