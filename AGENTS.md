# Contributor and Agent Instructions

## Purpose

Maintain a portfolio-safe, contract-driven backend that demonstrates deterministic local ingestion and downstream data engineering behavior.

## Non-negotiable boundaries

- Do not add external acquisition adapters, network clients, browser automation, or arbitrary URL inputs.
- Do not add source-specific selectors, fingerprints, endpoint maps, or integration branches.
- Use only newly authored synthetic fixtures and reserved `.example` domains.
- Keep payload bodies out of logs and control-plane records.
- Keep file references relative and prevent path traversal.
- Preserve deterministic ordering, stable identifiers, atomic writes, and idempotent replay.
- Do not add a license without an explicit owner decision.

## Required workflow

1. Link changes to the requirement IDs in `docs/requirements_traceability.md`.
2. Update contracts before changing runtime behavior.
3. Add unit, integration, contract, and failure-path tests.
4. Run `python -m unittest discover -s tests -p 'test_*.py'`.
5. Run `python scripts/verify_public_release.py`.
6. Run the demo twice and confirm that the second run performs no content changes.

## Architectural boundaries

The two adapter interfaces are:

```text
CaptureSource.iter_captures(run_context) -> Iterable[CaptureEnvelope]
ObservationExtractor.extract(capture) -> list[ItemObservation]
```

The only bundled implementations are `LocalFixtureCaptureSource` and `SyntheticCatalogExtractor`.
