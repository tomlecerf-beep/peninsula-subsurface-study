# Quality assurance

Run make verify after provisioning. Pytest disables sockets and CLI integration installs a subprocess socket guard. Synthetic tests cover the twelve specified logs, ambiguity, spatial boundaries, incomplete pages, rollback and replay. The expected provenance fixture projects only the stable times, source counts and snapshot. Git, native versions and lock hashes vary by build. Expected spatial values were cross-checked with GDAL on synthetic projected polygons.

Require 100% statement and branch coverage. The synthetic suite reached this threshold across all source modules. Coverage includes the four command-line subprocesses. An HTTP mock exercises the manual dispatch path and isolated file promotion in temporary directories. No live compatibility is inferred. Missing lock, failed gates, mapping ambiguity, missing CRS, unknown counts, duplicate page IDs and unverified intervals are release blockers. Review repaired geometries, completeness, original ordering and quarantined records privately.

The [complete BORES check](MAPPING_VERIFICATION.md#complete-response-check) requests up to 2,000 rows in a single response. Ordinary paged transport uses 500 requested features per page, 10,000 pages, up to four attempts and a one-second initial interval. Compare hits before and after. Stable counts cannot guarantee unchanged content during retrieval.

## WFS reliability and failure reports

Each acquisition reads one successful GetCapabilities response per endpoint and reuses its bytes within the run. The first layer records the shared request in provenance. Each layer still requires a unique exact name and its own DescribeFeatureType response. The snapshot now contains fewer requests. Replay with the same code revision that produced the snapshot.

Connection timeouts rise from 15 to 30 seconds in five-second increments. Read inactivity timeouts rise from 90 to 180 seconds in 30-second increments. Retry waits are 2, 4 and 8 seconds for timeouts, network errors, remote protocol failures and HTTP 408, 429, 500, 502, 503 and 504. A valid Retry-After in seconds or HTTP date form can extend the wait. Delays over five minutes stop acquisition rather than retrying early. Malformed hints fall back to the scheduled wait. Permanent HTTP errors and redirects stop immediately.

When the manual fetch step fails, open the failed run and download **acquisition-failure** within seven days. The file acquisition-failure.json records the operation, source and up to four attempts for the last request. It excludes response bodies, request parameters, exception text, credentials and row identifiers. The workflow uploads only this allowlisted diagnostic on fetch failure. Raw snapshots and private attempt logs stay on the runner. Cancellation or runner termination can prevent upload.

- A null status with connect_timeout or read_timeout identifies the transport phase. A timeout alone cannot establish the cause.
- HTTP 429 indicates rate limiting. For persistent 5xx responses, wait for service recovery before another owner dispatch.
- A received response with HTTP 200 can still fail XML, schema or completeness checks. Review the operation and schema before changing any mapping.
- An empty attempts list denotes a check outside the HTTP exchange, such as a preflight gate or cached layer resolution.

A failed acquisition still blocks publication. Never infer coverage or an absence of records from a failed request.
