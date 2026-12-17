# Mornington Peninsula subsurface evidence study

Property Explained · standalone research scaffold · Australian English

The study asks where public logs record granular material over clay, which EMO7 localities have usable evidence and how often records are shallow, missing, ambiguous or spatially clustered. No live results are included. No website integration is provided.

**Pre-release.** The offline build environment lacked dependencies to generate uv.lock. The frozen checks and dispatch remain blocked until a reviewed lock is generated and all gates pass. Production field mappings are deliberately unverified.

## Local development

Use Python 3.12 and uv. For initial provisioning in a populated offline cache, run `uv lock --offline`, inspect the resolution and commit the generated lock. Then use `make install` and `UV_OFFLINE=1 make verify`. Individual targets include lint, typecheck, schemas, test, test-offline, demo-coverage and demo-full. Clean removes test caches only. Each demo uses a fresh work directory. Never commit work directories.

See [reproduction](docs/REPRODUCIBILITY.md) for offline commands and [first live run](docs/FIRST_LIVE_RUN.md) for owner-only discovery. Read [methods](docs/METHODOLOGY.md), [data dictionary](docs/DATA_DICTIONARY.md), [classification](docs/CLASSIFICATION_RULES.md), [sources](docs/DATA_SOURCES.md), [rights](docs/LICENSING.md), [limitations](docs/LIMITATIONS.md), [checks](docs/QUALITY_ASSURANCE.md) and [release review](docs/RELEASE_CHECKLIST.md).

All fixtures and expected files under tests are synthetic. Never interpret them as evidence about a place. MIT covers original code only.
