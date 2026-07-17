# Data Contracts

## Contract strategy

Contracts are represented twice:

1. frozen Python dataclasses enforce runtime invariants;
2. JSON contract documents in `config/contracts/` provide machine-readable field definitions.

Both forms use explicit versions and reject unknown fields at the synthetic source boundary.

## Capture envelope

A capture envelope contains a stable capture ID, source-location reference, reserved source domain, observation time, relative payload reference, payload checksum, and fixture-set ID. The fixture directory is runtime-only state and is excluded from serialization.

## Item observation

An observation records a neutral catalog item at a source location and time. It contains identity fields, category, optional model and variant labels, a generic string-to-string `specifications` map, offer state, relative evidence, and two checksums:

- `input_checksum` identifies the capture bytes;
- `content_checksum` identifies the normalized observation fields.

## Silver entities

- `SourceLocation`: deterministic location identity, external reference, name, and reserved domain.
- `Brand`: deterministic identity, canonical display name, and normalized key.
- `CatalogItem`: resolved item identity, brand reference, category, model, variant, specifications, and review status.
- `Offer`: item and source-location references, source record, observation time, price, currency, and availability.

## Review and quarantine

Review records represent ambiguity that needs an explicit decision. They contain candidate observation references and relative evidence references, not payload bodies.

Quarantine records represent failed contracts or unsafe ambiguity. Capture-level failures identify the capture. Observation-level failures also identify the observation.

## Lineage

Each retained observation emits two lineage records: one linking to its resolved item and one linking to its offer. Lineage carries the capture ID, observation ID, relative evidence reference, and capture checksum.

## Schema evolution

A version change requires:

1. a new contract document rather than an in-place semantic rewrite;
2. runtime model changes;
3. extractor behavior for the new version;
4. migration or compatibility documentation;
5. contract, replay, and golden-output tests;
6. a pipeline contract version bump when deterministic output changes.
