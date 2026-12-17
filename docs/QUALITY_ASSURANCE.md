# Quality assurance

Run make verify after provisioning. Pytest disables sockets and CLI integration installs a subprocess socket guard. Synthetic tests cover the twelve specified logs, ambiguity, spatial boundaries, incomplete pages, rollback and replay. The expected provenance fixture projects only the stable times, source counts and snapshot. Git, native versions and lock hashes vary by build. Expected spatial values were cross-checked with GDAL on synthetic projected polygons.

Require 100% statement and branch coverage. The synthetic suite reached this threshold across all 20 source modules. Coverage includes the four command-line subprocesses. An HTTP mock exercises the manual dispatch path and isolated file promotion in temporary directories. No live compatibility is inferred. Missing lock, failed gates, mapping ambiguity, missing CRS, unknown counts, duplicate page IDs and unverified intervals are release blockers. Review repaired geometries, completeness, original ordering and quarantined records privately.

Configured transport choices are 500 requested features per page, 10,000 pages, four attempts, 15 s connection and 90 s read timeouts and a one-second interval. Compare hits before and after. Stable counts cannot guarantee unchanged content during retrieval.
