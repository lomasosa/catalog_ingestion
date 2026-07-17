# Security Policy

## Supported scope

The repository contains a deterministic local fixture adapter and downstream data-processing components. It does not contain external acquisition adapters, browser automation, arbitrary network access, or source-specific integration logic.

## Reporting a concern

Report suspected credentials, private paths, unexpected network behavior, unsafe file handling, or sensitive data exposure directly to the repository owner before public disclosure.

## Security invariants

- Runtime inputs are local fixture files only.
- URL-shaped fixture paths are rejected.
- Fixture paths must remain inside the configured fixture directory.
- Publication paths must remain inside the configured output directory.
- Logs contain structured metadata rather than payload bodies.
- Generated artifacts use deterministic checksums and atomic replacement.
- Only reserved `.example` domains are accepted by the synthetic contracts.
