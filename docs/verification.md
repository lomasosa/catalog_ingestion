# Verification Evidence

## Final synthetic demo

The measured local demo uses nine indexed captures and produces:

| Measure | Result |
|---|---:|
| Indexed captures | 9 |
| Contract-valid bronze observations | 13 |
| Observations accepted by post-extraction quality gates | 13 |
| Source locations | 3 |
| Brands | 7 |
| Catalog items | 7 |
| Offers | 10 |
| Lineage records | 20 |
| Review records | 1 |
| Quarantine records | 6 |
| Exact duplicates suppressed | 1 |
| Capture extraction failures | 4 |
| Post-extraction quality failures | 0 |

Fixture-set input digest:

```text
e1d11db2a745318bdc02539c49e9359b02cb53bd9495620e8f091343643276b8
```

Run ID:

```text
run-8ea7d48b8406e3a85659
```

Data digest:

```text
1f009abc7cfa929d2506500c05d1bf85adaff816d5963b19fa98a13afd1833c8
```

Release digest:

```text
d8c0eb370419cb5c095dc2f9484d356809f54e5d26818aa122e04b663b3b0130
```

These are local synthetic-demo measurements, not production scale or performance claims.

## Verification commands

```bash
PYTHONPATH=src python -m compileall -q src tests scripts
PYTHONPATH=src python -m unittest discover -s tests -p 'test_*.py'
PYTHONPATH=src python scripts/verify_public_release.py
PYTHONPATH=src python -m catalog_ingestion demo --output ./build/demo
PYTHONPATH=src python -m catalog_ingestion replay --output ./build/demo
PYTHONPATH=src python -m catalog_ingestion verify --output ./build/demo
python -m pip wheel . --no-deps --no-build-isolation --wheel-dir ./wheelhouse
```

## Test result

The final standard-library test suite contains 50 tests and passes in a clean checkout.

## Expected properties

- The first demo run creates twelve JSON or JSON Lines artifacts.
- The second identical run creates zero artifacts and reports unchanged checksums.
- Manifest verification checks eleven non-manifest artifacts plus the manifest release digest.
- Golden-output tests compare every checked-in expected artifact byte for byte.
- The public release scan checks source, docs, fixtures, golden outputs, package configuration, and generated archives for path, domain, dependency, and boundary violations.
- Private safety scans additionally cover the source-specific denylist and every Git object.
