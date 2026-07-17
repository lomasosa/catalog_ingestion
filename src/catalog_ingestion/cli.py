"""Command-line interface for the deterministic portfolio demo."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from catalog_ingestion.contracts.serialization import to_primitive
from catalog_ingestion.demo_source import (
    LocalFixtureCaptureSource,
    SyntheticCatalogExtractor,
)
from catalog_ingestion.pipeline import CatalogIngestionPipeline, verify_replay
from catalog_ingestion.publication import verify_artifact_manifest


def bundled_fixture_root() -> Path:
    return (
        Path(__file__).resolve().parent
        / "demo_source"
        / "fixtures"
        / "synthetic_catalog"
    )


def _source() -> LocalFixtureCaptureSource:
    return LocalFixtureCaptureSource(bundled_fixture_root())


def _emit(value: object) -> None:
    print(json.dumps(to_primitive(value), sort_keys=True, indent=2))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="catalog-ingestion",
        description="Run the deterministic local catalog-ingestion portfolio workflow.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "replay", "verify"):
        command = subcommands.add_parser(name)
        command.add_argument(
            "--output",
            default="./build/demo",
            help="local output directory (default: ./build/demo)",
        )
    return parser


def _demo(output: str) -> int:
    result = CatalogIngestionPipeline(
        source=_source(),
        extractor=SyntheticCatalogExtractor(),
        output_root=Path(output),
    ).run()
    _emit(
        {
            "command": "demo",
            "run_id": result.run_id,
            "run_ref": f"runs/{result.run_id}",
            "release_digest": result.release_digest,
            "data_digest": result.data_digest,
            "changed_artifact_count": result.changed_artifact_count,
            "summary": result.summary,
        }
    )
    return 0


def _replay(output: str) -> int:
    result = verify_replay(
        source=_source(),
        extractor=SyntheticCatalogExtractor(),
        output_root=Path(output),
    )
    _emit({"command": "replay", **to_primitive(result)})
    return 0


def _verify(output: str) -> int:
    source = _source()
    result = CatalogIngestionPipeline(
        source=source,
        extractor=SyntheticCatalogExtractor(),
        output_root=Path(output),
    ).run()
    verification = verify_artifact_manifest(result.run_directory)
    _emit(
        {
            "command": "verify",
            "changed_artifact_count": result.changed_artifact_count,
            **verification,
        }
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            return _demo(args.output)
        if args.command == "replay":
            return _replay(args.output)
        if args.command == "verify":
            return _verify(args.output)
    except Exception as exc:
        print(f"catalog-ingestion: {exc}", file=sys.stderr)
        return 1
    parser.error("unsupported command")
    return 2
