# Requirements Traceability

## Project bootstrap

**Project type:** backend data-ingestion service and deterministic ETL reference implementation  
**Status:** portfolio build  
**Purpose:** demonstrate contract design, failure handling, idempotency, lineage, persistence, and verification without exposing external acquisition adapters  
**Workflow mode:** full Requirements-to-Code workflow

## Requirement intake

### Intent

Create a neutral backend-engineering portfolio repository from a private data system while ensuring that sensitive source integrations and domain-specific behavior are absent rather than renamed.

### System boundary

The public system starts at a local `CaptureEnvelope` and ends at versioned raw, bronze, silver, quarantine, review, lineage, event, and control artifacts. External acquisition is outside the boundary.

### Assumptions

- Python 3.11 or newer is available.
- The portfolio demo uses only bundled synthetic JSON fixtures.
- Local files and SQLite are sufficient to demonstrate contracts and state transitions.
- Scale and throughput claims are intentionally out of scope.

## L1 capability requirements

| ID | Capability | Purpose |
|---|---|---|
| REQ-001 | Deterministic local ingestion | Produce repeatable capture iteration from a bundled fixture index. |
| REQ-002 | Contract validation and quarantine | Reject malformed, incomplete, drifting, and unsupported data without partial capture publication. |
| REQ-003 | Idempotent publication and replay | Produce stable IDs, ordering, checksums, and unchanged replay artifacts. |
| REQ-004 | Lineage and evidence | Link published entities and offers back to observations and capture checksums. |
| REQ-005 | Deterministic entity resolution | Resolve exact normalized keys and route ambiguity to review. |
| REQ-006 | Observability and control state | Record structured lifecycle events and transactional run state without payload leakage. |
| REQ-007 | Public/private safety boundary | Exclude network acquisition and source-specific integration mechanics from every public artifact. |

## L2 contract requirements

| ID | Linked L1 | Contract behavior |
|---|---|---|
| CIB-CAP-001 | REQ-001 | `CaptureEnvelope` identifies a local payload by relative reference, checksum, source-location reference, reserved domain, and observation time. |
| CIB-OBS-001 | REQ-002 | `ItemObservation` contains strict neutral catalog fields and a generic `specifications` map. |
| CIB-QA-001 | REQ-002 | A capture with malformed JSON, missing required fields, unknown fields, metadata mismatch, or unsupported version becomes a capture quarantine record. |
| CIB-QA-002 | REQ-002 | A post-extraction quality failure becomes an observation quarantine record and is excluded from resolution. |
| CIB-PUB-001 | REQ-003 | Each artifact is written atomically and is content checked before reuse. |
| CIB-PUB-002 | REQ-003 | Existing identical artifacts are unchanged; conflicting bytes at a deterministic path fail closed. |
| CIB-REP-001 | REQ-003 | Replay must reproduce the run ID, data digest, release digest, and artifact bytes. |
| CIB-LIN-001 | REQ-004 | Every retained observation creates item and offer lineage records with relative evidence references. |
| CIB-RES-001 | REQ-005 | Brand and item resolution use documented normalized exact keys only. |
| CIB-RES-002 | REQ-005 | Exact duplicate source records retain one deterministic observation; conflicting duplicate keys are quarantined and reviewed. |
| CIB-OBSERV-001 | REQ-006 | Events have stable sequence numbers and redacted structured details. |
| CIB-CTRL-001 | REQ-006 | SQLite control state tracks run lifecycle, artifact ledger entries, reviews, and quarantines transactionally. |
| CIB-SAFE-001 | REQ-007 | Runtime fixture paths reject URL-shaped, absolute, traversal, and symbolic-link inputs. |
| CIB-SAFE-002 | REQ-007 | The runnable package contains no network client or browser-automation dependency. |

## L3 implementation-surface requirements

| ID | Linked L2 | Surface |
|---|---|---|
| CIB-SRC-031 | CIB-CAP-001, CIB-SAFE-001 | `demo_source/local_fixture_source.py` |
| CIB-SRC-032 | CIB-OBS-001, CIB-QA-001 | `demo_source/synthetic_catalog_extractor.py` |
| CIB-SRC-033 | CIB-CAP-001, CIB-OBS-001 | `demo_source/interfaces.py` |
| CIB-PIPE-031 | CIB-QA-001, CIB-QA-002, CIB-PUB-001 | `pipeline/orchestrator.py` |
| CIB-PIPE-032 | CIB-REP-001 | `pipeline/replay.py` |
| CIB-PUB-031 | CIB-PUB-001, CIB-PUB-002 | `publication/writer.py` |
| CIB-PUB-032 | CIB-REP-001 | `publication/manifest.py`, `publication/verification.py` |
| CIB-RES-031 | CIB-RES-001, CIB-RES-002, CIB-LIN-001 | `resolution/engine.py` |
| CIB-CTRL-031 | CIB-CTRL-001 | `storage/control_store.py` |
| CIB-SAFE-031 | CIB-SAFE-001 | `storage/paths.py` |
| CIB-OBSERV-031 | CIB-OBSERV-001 | `observability/events.py`, `observability/redaction.py` |
| CIB-CLI-031 | CIB-SAFE-002, CIB-REP-001 | `cli.py`, `__main__.py` |

## Contract artifact mapping

| Artifact ID | Contract | Path |
|---|---|---|
| ART-001 | Capture envelope | `config/contracts/capture_envelope.v1.json` |
| ART-002 | Item observation | `config/contracts/item_observation.v1.json` |
| ART-003 | Source location | `config/contracts/source_location.v1.json` |
| ART-004 | Brand | `config/contracts/brand.v1.json` |
| ART-005 | Catalog item | `config/contracts/catalog_item.v1.json` |
| ART-006 | Offer | `config/contracts/offer.v1.json` |
| ART-007 | Review | `config/contracts/review_record.v1.json` |
| ART-008 | Lineage | `config/contracts/lineage_record.v1.json` |
| ART-009 | Quarantine | `config/contracts/quarantine_record.v1.json` |
| ART-010 | Dataset registry | `config/control_plane/dataset_registry.json` |
| ART-011 | Quality policy | `config/control_plane/quality_policy.json` |
| ART-012 | Verification checkpoints | `config/control_plane/verification_checkpoints.json` |

## QA and evidence matrix

| Verification ID | Requirements | Evidence |
|---|---|---|
| VER-001 | REQ-001, REQ-002, REQ-005 | Unit tests for contracts, fixtures, quality, duplicate control, and resolution. |
| VER-002 | REQ-003, REQ-004, REQ-006 | Integration tests for publication, lineage, SQLite state, manifest checks, and replay. |
| VER-003 | REQ-007 | Contract tests and `scripts/verify_public_release.py`. |
| VER-004 | REQ-003 | Byte comparison against newly generated golden outputs. |
| VER-005 | REQ-007 | Offline wheel build, wheel-content scan, and installed-wheel demo. |

## Change history

| Date | Change | Requirements affected |
|---|---|---|
| 2026-07-17 | Created the clean-room portfolio boundary and neutral contracts. | All |
| 2026-07-17 | Added deterministic fixture ingestion, downstream processing, and synthetic failure cases. | REQ-001 through REQ-006 |
| 2026-07-17 | Added safety, package, replay, and fresh-history gates. | REQ-003, REQ-007 |
