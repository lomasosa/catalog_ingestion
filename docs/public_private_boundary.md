# Public/Private Boundary

> This repository is a portfolio edition. It includes deterministic local source adapters and the downstream processing contracts. External acquisition and source-specific adapters are intentionally not included.

## Included

- local deterministic fixture ingestion;
- capture and observation interfaces;
- versioned contracts;
- raw, bronze, silver, quarantine, review, lineage, event, and control boundaries;
- strict validation and schema-drift handling;
- atomic and idempotent publication;
- deterministic replay;
- exact-key entity resolution and review routing;
- SQLite run and ledger state;
- synthetic fixtures, golden outputs, tests, and verification documentation.

## Intentionally absent

- arbitrary URL inputs or network clients;
- browser automation or request interception;
- external discovery and scheduling behavior;
- source-specific endpoints, selectors, fingerprints, field maps, or integration branches;
- live captures, screenshots, request logs, or real source records;
- private operational configuration, credentials, hostnames, storage names, or machine paths;
- private history and implementation worklogs;
- calibrated scoring policies, hidden dictionaries, or proprietary extraction precedence.

## Why absence is the control

Public code is inherently reproducible. Renaming private mechanics would not protect them. The safety boundary therefore omits those mechanics and exposes only two narrow interfaces plus deterministic local implementations.

## Publication rule

A release is acceptable only after source, fixtures, generated outputs, archives, packages, commit messages, refs, and Git objects pass the private safety gates. The explicit private vocabulary and source mapping are never committed to this repository.
