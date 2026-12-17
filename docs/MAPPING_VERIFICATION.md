# Review the mappings before coverage

[Discovery run 50036262078](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50036262078) reported all five layers in the open-data-platform namespace. The discovery ZIP had SHA-256 `40bfd0f08ac092a55b09cc360230b951b097f3abcba1d2c86b43655b34591154`. Field names and XML types alone cannot establish key stability, units or join semantics.

| Layer | Proposed sort key | Other fields for review |
|---|---|---|
| plan_overlay | ufi | zone_code, scheme_code |
| bores | siteid | depth, locn_acc for presence checks only |
| boresg | siteid | Geological record indicator only |
| lga_polygon | ufi | lga_name |
| locality_polygon | ufi | locality_name |

Each layer advertises geom and EPSG:7855. Candidate mappings in data/field_mappings.json start unverified. The synthetic schema subsets in tests/fixtures/wfs/verification contain only the fields exercised by these checks.

## Owner action after merge

Under Actions → Run subsurface study → Run workflow select **main** and **verify**. This is a live, read-only WFS acquisition. It requests selected properties across the study extent, so it may take longer than discovery. It requests the entire municipal geometry by case-insensitive exact name. The overlay request combines the bounding box and exact EMO1 through EMO7 codes. No unfiltered planning layer is requested.

Download **mapping-verification** and inspect mapping-verification.json. This is the only uploaded file for verify. It contains aggregate diagnostics. The workflow never commits mappings, publishes results or creates a PR in this mode. On failure inspect the failed acquisition step and resolve the source or filter mismatch before retrying. Never relax the spatial and overlay filter to investigate an error.

## Review the report

- **Extent.** Require bbox_covers_municipality to be true. If false, stop and review a revised study extent. Check municipal and locality counts, geometry repairs and any unexpected overlay codes. Empty or partial results cannot justify approval.
- **Scheme.** Check the reported codes on EMO7 polygons with positive area inside the municipality against the custodian's planning scheme register. Investigate absent or multiple candidates. Polygon counts precede dissolution. Do not infer the correct code solely from the largest count.
- **Keys.** Successful paging requires unchanged hits, unique non-null integer keys and strict ascending order. Layer records count retained rows after filtering. A single municipal row cannot demonstrate order across pages. Confirm identifier definitions and stability independently. An observed unique row key need not identify a unique locality. Check multi-part locality semantics before reporting.
- **Bore join.** Compare matched_site_keys, unmatched_geology_keys and position_disagreements. These use the bounding-box populations before municipal clipping. A disagreement means projected coordinates differ exactly for a shared key. No spatial matching is performed. Resolve discrepancies and verify both siteid fields use one custodian namespace. BORESG can contain assay-only records.
- **Depth and location accuracy.** Presence counts include all non-null values, potentially including sentinel codes. Verify units, missing codes, inclination conventions and depth reference with custodian documentation. Keep depth and accuracy unmapped until verified. These fields do not establish continuous intervals.

## Approval is separate

Even a successful run leaves coverage_authorised false. Record the run, checks, licences and custodian evidence in a separate reviewed PR. Set scheme_value to the verified planning code and identifier_namespace to the same verified namespace on both bore layers. Approve verified and unique_sort_verified separately for every layer only when supported. Repeat offline tests and both demos. After merge the owner may dispatch coverage. Full acquisition remains disabled pending an approved interval source and join.

## GIS follow-up

See [the field review register](GIS_SENSITIVITY.md). In verification only, BORES and BORESG use the WFS feature ID for row uniqueness and allow siteid ties for diagnosis. Distinct keys, extra rows, ambiguous positions and raw indicator comparisons describe the filtered extraction only. A repeated siteid rules it out as a unique sort key. Confirm both siteid definitions and sentinel lists before enabling a join. Raw 100 and 300 values are not assigned metre units without separate review.
