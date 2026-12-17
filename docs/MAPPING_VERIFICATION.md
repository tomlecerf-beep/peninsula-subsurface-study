# Review the mappings before coverage

[Discovery run 50036262078](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50036262078) reported all five layers in the open-data-platform namespace. The discovery ZIP had SHA-256 `40bfd0f08ac092a55b09cc360230b951b097f3abcba1d2c86b43655b34591154`. Field names and XML types alone cannot establish key stability, units or join semantics.

| Layer | Proposed sort key | Other fields for review |
|---|---|---|
| plan_overlay | ufi | zone_code, scheme_code |
| bores | siteid, feature | depth, locn_acc for presence checks only |
| boresg | siteid, feature | Geological record indicator only |
| lga_polygon | ufi | lga_name |
| locality_polygon | ufi | locality_name |

Each layer advertises geom and EPSG:7855. Candidate mappings in data/field_mappings.json start unverified. The synthetic schema subsets in tests/fixtures/wfs/verification contain only the fields exercised by these checks.

## Owner action after merge

Under Actions → Run subsurface study → Run workflow select **main** and **verify**. This is a live, read-only WFS acquisition. It requests selected properties across the study extent, so it may take longer than discovery. It requests the entire municipal geometry by case-insensitive exact name. The overlay request combines the bounding box and exact EMO1 through EMO7 codes. No unfiltered planning layer is requested.

Download **mapping-verification** and inspect mapping-verification.json. This is the only uploaded file for verify. It contains aggregate diagnostics. The workflow never commits mappings, publishes results or creates a PR in this mode. On failure inspect the failed acquisition step and resolve the source or filter mismatch before retrying. Never relax the spatial and overlay filter to investigate an error.

## Review the report

- **Extent.** Require bbox_covers_municipality to be true. If false, stop and review a revised study extent. Check municipal and locality counts, geometry repairs and any unexpected overlay codes. Empty or partial results cannot justify approval.
- **Scheme.** Check the reported codes on EMO7 polygons with positive area inside the municipality against the custodian's planning scheme register. Investigate absent or multiple candidates. Polygon counts precede dissolution. Do not infer the correct code solely from the largest count.
- **Keys.** Require unchanged hits and strictly increasing integer ufi values on the three polygon layers. See the bore checks below. Layer records count retained rows after filtering. A single municipal row cannot demonstrate order across pages. Confirm identifier definitions and stability independently. An observed unique row key need not identify a unique locality. Check multi-part locality semantics before reporting.
- **Bore join.** Compare matched_site_keys, unmatched_geology_keys and position_disagreements. These use the bounding-box populations before municipal clipping. A disagreement means projected coordinates differ exactly for a shared key. No spatial matching is performed. Resolve discrepancies and verify both siteid fields use one custodian namespace. BORESG can contain assay-only records.
- **Depth and location accuracy.** Presence counts include all non-null values, potentially including sentinel codes. Verify units, missing codes, inclination conventions and depth reference with custodian documentation. Keep depth and accuracy unmapped until verified. These fields do not establish continuous intervals.

## Approval is separate

Even a successful run leaves coverage_authorised false. Record the run, checks, licences and custodian evidence in a separate reviewed PR. Record scheme_review with the official definition, documentation and review date. Set scheme_value to the verified planning code and identifier_namespace to the same verified namespace on both bore layers. Approve verified and unique_sort_verified separately for every layer only when supported. Repeat offline tests and both demos. After merge the owner may dispatch coverage. Full acquisition remains disabled pending an approved interval source and join.

## Evidence from the merged baseline

[Verification run 5](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50148221471) used siteid alone for bore ordering. The verification ZIP had SHA-256 `ccb8bb6212bff6e583452930b5ed86bf2599d3a80c8e0512feabea95ed3e3a00`. Its report predates the repeat-read checks below.

| Evidence | Decision before coverage |
|---|---|
| BORES returned 1,624 rows for 1,500 sites with no ambiguous positions | Reject siteid alone as a row key. The 124 additional rows do not establish how many sites repeat. |
| All 1,423 BORESG sites matched with no position disagreement | Document both siteid definitions, shared namespace, persistence and missing codes before joining. |
| 2,171 planning rows, 1,062 EMO7 polygons intersecting the Shire by area, scheme_code EMO only | Confirm EMO with the custodian. Keep the exact EMO7 and scheme filters and clip to the municipal boundary before measuring dissolved area. |
| EPSG:7855, complete municipal extent, one LGA row, 42 intersecting localities among 77 returned, no repairs or unexpected codes | Confirm ufi stability, municipal selection and locality identity. One row cannot demonstrate paging order. |
| 1,415 sites with positive raw litho_no and 1,316 with raw locn_acc of 100 or 300 | Keep depth, lithology counts and metre bands unavailable until reviewed. BORESG cannot establish shallow intervals. |

Bore counts describe the bounding box. Municipal and EMO7 collar populations remain unknown. Keep the [independent GIS benchmarks](GIS_SENSITIVITY.md) separate.

## Bore row identity and approval

1. The top-level GeoJSON id identifies a private source row within a layer. Reject absent, blank or repeated IDs across pages. Group by siteid for collar reconciliation. Collapse identical mapped evidence and quarantine conflicting collars. Never join layers by row ID.
2. Discovery exposed a string property called feature on both layers. It is distinct from the top-level id. Request ascending siteid then feature. Each bore layer now incurs two full reads, each with its own before and after hit counts. A change to ordered features, IDs, properties or geometry stops acquisition with bore_snapshot_changed. Matching reads show short-term repeatability only.
3. Check bore_repeat_reads_match and both bores_siteid_feature_strict_order and boresg_siteid_feature_strict_order. The latter two require nonempty rows, usable string values and strictly increasing pairs across page boundaries. A false result rules out approval of this candidate. Investigate an alternative documented sortable key with the custodian. Never use offsets, response order or locally generated IDs as substitutes.
4. Require documented feature and siteid reviews for each bore layer, including sentinels. Record evidence that the pair is stable and supported for server sorting before setting unique_sort_verified. Even with approvals, coverage stops on failed ordering or repeat checks. Keep all five mappings pending until reviewed.

A successful offline test only demonstrates the handling of synthetic data. It cannot establish Victorian field semantics or authorise live acquisition.
