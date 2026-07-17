# Reliability and Failure Handling

## Failure boundaries

The portfolio edition uses capture-level atomic extraction. A capture with malformed text, malformed JSON, unsupported version, missing field, unknown field, invalid type, metadata mismatch, or invalid value is quarantined as one unit. No partial observations from that capture are published.

Post-extraction quality checks operate per observation. A failed observation is quarantined and excluded from resolution.

## Duplicate behavior

Duplicate keys are scoped to capture ID, source-location reference, and source record ID.

- When all records in a group have the same content checksum, the lowest observation ID is retained and the remainder are counted as suppressed duplicates.
- When content checksums differ, every candidate is quarantined and one review record is created.

## Idempotency

Run IDs are content-addressed from the fixture digest and pipeline contract version. Record IDs are content-addressed from stable normalized keys. Records are sorted before publication. JSON serialization uses sorted keys and fixed separators.

The publication writer never overwrites different bytes at a deterministic path. This prevents a changed implementation from silently reusing a prior run identity.

## Atomicity

Each JSON or JSON Lines artifact is written to a temporary file in the destination directory, flushed, and atomically moved into place. SQLite control operations use explicit transactions.

## Replay

Replay runs the full workflow twice against the same fixture set. It fails when the run ID, data digest, release digest, or any artifact bytes differ, or when the second pass creates content.

## Evidence and auditability

Every capture has an indexed checksum. Every observation has relative evidence and content checksums. Every retained observation links to resolved item and offer records through lineage. Every artifact has size, record count, and checksum entries in the manifest.

## Redaction

Logs are structured metadata only. Keys associated with payloads, credentials, and secrets are redacted. Absolute path values are replaced before events are serialized.

## Recovery

A failed run may be retried with the same deterministic identity. A completed run is immutable: replay must match existing summary and ledger values. Conflicts fail closed and require an explicit contract-version change or removal of the local output directory.
