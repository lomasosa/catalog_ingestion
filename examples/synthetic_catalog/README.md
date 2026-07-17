# Synthetic Catalog Fixture Set

This newly authored fixture set uses fictional electronics records and reserved `.example` domains. It includes valid captures plus deterministic malformed, incomplete, schema-drift, exact-duplicate, conflicting-duplicate, and unsupported-version cases.

The package copy under `src/catalog_ingestion/demo_source/fixtures/` is the runtime source of truth. Contract tests require this example copy to remain byte-identical.
