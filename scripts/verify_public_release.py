#!/usr/bin/env python3
"""Run generic public-boundary checks without embedding any private denylist."""

from __future__ import annotations

import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "wheelhouse",
}
TEXT_SUFFIXES = {".py", ".md", ".json", ".toml", ".txt", ".example"}
NETWORK_IMPORTS = {
    "aiohttp",
    "httpx",
    "playwright",
    "requests",
    "selenium",
    "urllib.request",
}


def candidates() -> list[Path]:
    try:
        completed = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return sorted(
            path
            for path in ROOT.rglob("*")
            if path.is_file() and not any(part in EXCLUDED_PARTS for part in path.parts)
        )
    return sorted(
        ROOT / raw.decode("utf-8")
        for raw in completed.stdout.split(b"\0")
        if raw
    )


def scan_text_files(paths: list[Path]) -> int:
    first_scheme = "http" + "://"
    second_scheme = "https" + "://"
    private_markers = tuple("/" + part + "/" for part in ("home", "Users", "mnt"))
    drive_pattern = re.compile(r"[A-Za-z]:[\\/](?:Users|Documents|Desktop)[\\/]")
    live_domain_pattern = re.compile(
        r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:"
        + "|".join(("com", "net", "org", "io", "co", "ai", "app", "nyc"))
        + r")\b",
        re.IGNORECASE,
    )
    scanned = 0
    for path in paths:
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != ".gitignore":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        scanned += 1
        relative = path.relative_to(ROOT).as_posix()
        if first_scheme in text or second_scheme in text:
            raise SystemExit(f"URL scheme literal found in {relative}")
        if any(marker in text for marker in private_markers) or drive_pattern.search(text):
            raise SystemExit(f"private absolute path pattern found in {relative}")
        if live_domain_pattern.search(text):
            raise SystemExit(f"live-domain suffix found in {relative}")
    return scanned


def scan_python_imports(paths: list[Path]) -> int:
    scanned = 0
    source_root = ROOT / "src" / "catalog_ingestion"
    for path in paths:
        if path.suffix != ".py" or source_root not in path.parents:
            continue
        scanned += 1
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imports: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
        violations = sorted(
            name
            for name in imports
            if name in NETWORK_IMPORTS
            or any(name.startswith(prefix + ".") for prefix in NETWORK_IMPORTS)
        )
        if violations:
            raise SystemExit(
                f"network or browser import found in {path.relative_to(ROOT).as_posix()}: {violations}"
            )
    return scanned


def verify_fixture_copy() -> int:
    runtime = ROOT / "src" / "catalog_ingestion" / "demo_source" / "fixtures" / "synthetic_catalog"
    example = ROOT / "examples" / "synthetic_catalog"
    runtime_files = sorted(path.relative_to(runtime) for path in runtime.rglob("*") if path.is_file())
    example_files = sorted(
        path.relative_to(example)
        for path in example.rglob("*")
        if path.is_file() and "expected" not in path.parts and path.name != "README.md"
    )
    if runtime_files != example_files:
        raise SystemExit("runtime and example fixture file sets differ")
    for relative in runtime_files:
        if hashlib.sha256((runtime / relative).read_bytes()).digest() != hashlib.sha256((example / relative).read_bytes()).digest():
            raise SystemExit(f"fixture copy differs: {relative.as_posix()}")
    index = json.loads((runtime / "capture_index.json").read_text(encoding="utf-8"))
    for entry in index["captures"]:
        domain = str(entry["source_domain"])
        if not domain.endswith(".example") or "://" in domain:
            raise SystemExit("fixture index contains a non-reserved domain")
    return len(runtime_files)


def verify_no_symlinks(paths: list[Path]) -> None:
    links = [path for path in ROOT.rglob("*") if path.is_symlink() and not any(part in EXCLUDED_PARTS for part in path.parts)]
    if links:
        raise SystemExit("symbolic links are not allowed in the public tree")


def run_smoke_test() -> dict[str, object]:
    from catalog_ingestion.demo_source import LocalFixtureCaptureSource, SyntheticCatalogExtractor
    from catalog_ingestion.pipeline import verify_replay
    from catalog_ingestion.publication import verify_artifact_manifest

    fixture_root = ROOT / "src" / "catalog_ingestion" / "demo_source" / "fixtures" / "synthetic_catalog"
    with tempfile.TemporaryDirectory() as directory:
        result = verify_replay(
            source=LocalFixtureCaptureSource(fixture_root),
            extractor=SyntheticCatalogExtractor(),
            output_root=Path(directory),
        )
        run_directory = Path(directory) / "runs" / result.run_id
        verification = verify_artifact_manifest(run_directory)
    return {
        "run_id": result.run_id,
        "release_digest": result.release_digest,
        "replay_changed_artifacts": result.replay_changed_artifacts,
        "verified_artifact_count": verification["verified_artifact_count"],
    }


def main() -> int:
    paths = candidates()
    verify_no_symlinks(paths)
    text_count = scan_text_files(paths)
    python_count = scan_python_imports(paths)
    fixture_count = verify_fixture_copy()
    smoke = run_smoke_test()
    report = {
        "passed": True,
        "tracked_or_candidate_files": len(paths),
        "text_files_scanned": text_count,
        "runtime_python_files_scanned": python_count,
        "fixture_files_verified": fixture_count,
        "smoke_test": smoke,
    }
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
