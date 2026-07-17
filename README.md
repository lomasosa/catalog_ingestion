# Contract-Driven Catalog Ingestion Backend

A portfolio-oriented Python backend for deterministic catalog ingestion, contract validation, quarantine, lineage tracking, idempotent publication, replay, and entity resolution.

> This repository is a portfolio edition. It includes deterministic local source adapters and the downstream processing contracts. External acquisition and source-specific adapters are intentionally not included.

## Backend engineering highlights

- Typed, versioned contracts for captures, observations, catalog entities, offers, reviews, lineage, and quarantine records.
- A deterministic local fixture source with checksum verification, strict path confinement, and stable ordering.
- Strict schema validation with explicit malformed-input, missing-field, drift, and duplicate-conflict handling.
- Atomic JSON and JSON Lines publication across raw, bronze, silver, quarantine, control, and observability boundaries.
- Content-addressed run identity, stable record identifiers, artifact checksums, and idempotent re-execution.
- Deterministic entity resolution with a deliberately simple, documented policy and a review queue for conflicts.
- Transactional SQLite control state for run lifecycle, publication ledger entries, reviews, and quarantine records.
- Structured events with payload and path redaction.
- Zero runtime dependencies outside the Python standard library.

## Architecture and data flow

```text
Bundled fixture index
        |
        v
LocalFixtureCaptureSource
        |
        v
CaptureEnvelope --> SyntheticCatalogExtractor --> ItemObservation
        |                                           |
        |                                           v
        |                                validation and quality gates
        |                                           |
        v                                           v
raw capture metadata                       quarantine on failure
                                                    |
                                                    v
                                     deterministic entity resolution
                                                    |
                      +-----------------------------+-----------------------------+
                      |                             |                             |
                      v                             v                             v
               silver entities                 offers                      review queue
                      |                             |                             |
                      +-----------------------------+-----------------------------+
                                                    |
                                                    v
                                   atomic publication + lineage + manifest
                                                    |
                                                    v
                                      replay and checksum verification
```

See `docs/architecture.md` for component boundaries and state transitions.

## Reliability and failure handling

The pipeline uses capture-level atomic extraction: a malformed or drifting capture is quarantined without publishing partial observations from that capture. Exact duplicate source records are suppressed deterministically. Conflicting duplicate keys are quarantined and routed to review rather than silently choosing a winner.

Publication is atomic per artifact. Re-running an identical fixture set produces the same run ID, record IDs, ordering, and checksums. Existing identical artifacts are left unchanged; a different payload attempting to reuse the same deterministic path raises a publication conflict.

## Contracts and schema evolution

Machine-readable contract documents live in `config/contracts/`. Runtime dataclasses enforce the same required fields and value constraints. Contract versions are explicit, unknown fields are rejected, and unsupported versions are quarantined.

## Idempotency and replay

The run ID is derived from the fixture-set digest and the public pipeline contract version. Replay verifies fixture integrity, repeats the full downstream pipeline, and confirms that the release digest matches the prior run while making no content changes.

## Entity resolution and review flow

The demo policy uses normalized exact keys only:

- source locations: external reference plus reserved domain;
- brands: normalized brand label;
- items: brand plus model number when available, otherwise brand plus normalized name and variant;
- offers: source location, source record, and observation time.

No probabilistic score, learned model, hidden dictionary, or production-calibrated threshold is included. Attribute or duplicate-key conflicts become review records with linked evidence references.

## Observability

The run emits deterministic structured events for lifecycle transitions, accepted captures, quarantines, resolution, publication, and completion. Event details pass through redaction rules that remove payload-like keys, credentials, and absolute paths.

## Clean-checkout quickstart

Python 3.11 or newer is required. The demo can run without installing dependencies:

```bash
PYTHONPATH=src python -m catalog_ingestion demo --output ./build/demo
PYTHONPATH=src python -m catalog_ingestion replay --output ./build/demo
```

Inspect the generated run under `build/demo/runs/`.

Run the complete test suite and release checks:

```bash
PYTHONPATH=src python -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python scripts/verify_public_release.py
```

Build an offline wheel using the already installed build backend:

```bash
python -m pip wheel . --no-deps --no-build-isolation --wheel-dir ./wheelhouse
```

## Synthetic demo result

The checked-in fixture set intentionally combines valid records with malformed, incomplete, drifting, exact-duplicate, and conflicting-duplicate cases. Measured counts and golden checksums from the final local demo are recorded in `docs/verification.md`.

## Tests and verification

The test suite covers:

- contract validation and version rejection;
- fixture checksum and path safety;
- deterministic ordering and stable identifiers;
- malformed and drifting capture quarantine;
- exact duplicate suppression and conflicting duplicate review;
- entity-resolution determinism;
- atomic publication and idempotent replay;
- lineage completeness;
- structured-log redaction;
- no-network behavior and package-boundary checks;
- golden-output byte comparison.

## Design trade-offs

This edition favors inspectability and deterministic behavior over integration breadth. It uses local files and SQLite so reviewers can run the complete workflow in a clean checkout. Storage interfaces and contracts are isolated so a production implementation could substitute managed object storage, a relational database, or a queue without changing the public domain model.

Capture-level atomic extraction is intentionally conservative: one invalid record quarantines its capture. That policy produces a simple, auditable failure boundary for the portfolio edition. A larger system might add record-level salvage with additional lineage and partial-success states.

## Public/private boundary

The repository demonstrates downstream backend engineering without exposing external acquisition mechanics. It contains no arbitrary network input, browser automation, live captures, real source data, source-specific adapters, endpoint signatures, or private operational history. The boundary is documented in `docs/public_private_boundary.md` and enforced by tests plus release scans.
