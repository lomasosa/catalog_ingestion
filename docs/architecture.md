# Architecture

## Context

The repository demonstrates a backend processing boundary beginning with local capture metadata. External acquisition and source-specific adapters are not part of this edition.

## Components

### Local fixture source

`LocalFixtureCaptureSource` loads a versioned index, confines every relative payload reference to the fixture directory, rejects symbolic links and URL-shaped values, verifies SHA-256 checksums, and yields captures in stable order.

### Synthetic extractor

`SyntheticCatalogExtractor` reads one local JSON capture and enforces exact keys at the capture, source-location, item, and offer levels. The extractor implements an all-or-nothing capture boundary: a capture either produces a complete list of observations or a structured extraction failure.

### Quality gates

Runtime dataclasses enforce types, lengths, reserved domains, enumerations, money precision, specification-key format, and checksum shape. The post-extraction quality gate verifies model-number presence, non-empty specifications, evidence references, and observation-content checksums.

### Resolution

The resolution engine first performs capture-scoped duplicate control. Exact duplicates retain the observation with the lowest stable ID. Conflicting duplicate keys produce quarantine and review records.

The remaining observations are resolved using normalized exact keys. Source locations use external reference plus domain. Brands use normalized labels. Items use brand plus model number, falling back to brand, name, and variant. This intentionally avoids probabilistic scoring and hidden dictionaries.

### Publication

`AtomicDatasetWriter` serializes canonical JSON, writes a temporary file in the destination directory, flushes it, and atomically replaces the target. Existing identical bytes are unchanged. Existing different bytes raise a conflict.

The artifact manifest stores relative paths, byte counts, record counts, and SHA-256 checksums. The data digest covers data-layer artifacts. The release digest covers every non-manifest artifact entry.

### Control state

SQLite stores run identity and status, publication ledger entries, reviews, and quarantines. Writes use explicit transactions and uniqueness constraints. Replay verifies existing values instead of overwriting conflicting state.

### Observability

Events use deterministic sequence numbers rather than wall-clock timestamps. Details are recursively redacted for payload-like keys, credentials, and absolute paths before publication.

## State transitions

```text
registered -> running -> completed
                  |
                  +----> failed -> running (explicit retry)
```

A completed deterministic run can be replayed only when its fixture digest, pipeline contract, summary, artifact ledger, and release digest match existing state.

## Data layers

- **raw:** capture metadata and input checksums; no payload bodies.
- **bronze:** strict item observations with evidence references.
- **silver:** source locations, brands, catalog items, offers, and lineage.
- **quarantine:** structured capture and observation failures.
- **control:** reviews, run summary, artifact manifest, and SQLite lifecycle state.
- **logs:** redacted structured lifecycle events.

## Extension points

The narrow `CaptureSource` and `ObservationExtractor` protocols isolate adapters from downstream behavior. A private deployment may implement other adapters behind these contracts. This public edition intentionally bundles only the local synthetic implementations.
