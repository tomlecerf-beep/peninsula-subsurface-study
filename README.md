# Mornington Peninsula subsurface evidence study

Property Explained · standalone research scaffold · Australian English

The study asks where public logs record granular material over clay, which EMO7 localities have usable evidence and how often records are shallow, missing, ambiguous or spatially clustered. No live results are included. No website integration is provided.

**Offline verification.** Both synthetic modes pass with the frozen dependencies. Run `make readiness` to see [outstanding approvals](docs/SPATIAL_APPROVAL.md). The manual verify-planning check is isolated from bore acquisition. Full verification and coverage are blocked pending the BORESG supply review.

## Local development

Use a Git checkout, Python 3.12 and uv. The provenance step records the current Git commit. If using the supplied bundle, run `git clone -b research/scaffold peninsula-subsurface-study.bundle peninsula-subsurface-study` and enter the checkout. Run `make install` to install the versions in uv.lock, then `UV_OFFLINE=1 PROJ_NETWORK=OFF make verify`. Individual targets include lint, typecheck, schemas, test, test-offline, demo-coverage and demo-full. Clean removes test caches only. Each demo uses a fresh work directory. Never commit work directories.

See [reproduction](docs/REPRODUCIBILITY.md) for offline commands and [first live run](docs/FIRST_LIVE_RUN.md) for owner-only discovery. The owner can then run [mapping verification](docs/MAPPING_VERIFICATION.md) on the default branch. A separate review is required before coverage. Read [methods](docs/METHODOLOGY.md), [data dictionary](docs/DATA_DICTIONARY.md), [classification](docs/CLASSIFICATION_RULES.md), [sources](docs/DATA_SOURCES.md), [rights](docs/LICENSING.md), [limitations](docs/LIMITATIONS.md), [checks](docs/QUALITY_ASSURANCE.md) and [release review](docs/RELEASE_CHECKLIST.md).

All fixtures and expected files under tests are synthetic. Never interpret them as evidence about a place. MIT covers original code only.

See [GIS evidence and positional sensitivity](docs/GIS_SENSITIVITY.md) for the independent benchmark caveats, accuracy review gates, boundary assumptions and disabled terrain adapter. The [interval source review](docs/INTERVAL_SOURCE_REVIEW.md) documents the next data dependency. Live discovery and verification remain owner-only.
