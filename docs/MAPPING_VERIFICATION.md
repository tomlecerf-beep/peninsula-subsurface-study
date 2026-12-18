# Review the mappings before coverage

See the [production mapping decisions](SPATIAL_APPROVAL.md) for the current status and evidence from run 8. They supersede the earlier candidate assessments below.

[Discovery run 50036262078](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50036262078) reported all five layers in the open-data-platform namespace. The discovery ZIP had SHA-256 `40bfd0f08ac092a55b09cc360230b951b097f3abcba1d2c86b43655b34591154`. Field names and XML types alone cannot establish key stability, units or join semantics.

| Layer | Proposed sort key | Other fields for review |
|---|---|---|
| plan_overlay | pfi | zone_code, scheme_code |
| bores | Complete response, then siteid and WFS ID locally | feature and parish fields for diagnostics only |
| boresg | siteid | Geological record indicator only |
| lga_polygon | ufi | lga_name |
| locality_polygon | ufi | locality_name |

Each layer advertises geom and EPSG:7855. Candidate mappings in data/field_mappings.json start unverified. The synthetic schema subsets in tests/fixtures/wfs/verification contain only the fields exercised by these checks.

## Owner action after merge

The [planning-only check](SPATIAL_APPROVAL.md#planning-verification-without-bore-acquisition) is independent of BORESG. Full **verify** requires a documented affirmative supply review before live requests. Once cleared, under Actions → Run subsurface study → Run workflow select **main** and **verify**. This is a live, read-only WFS acquisition. It requests selected properties across the study extent, so it may take longer than discovery. It requests the entire municipal geometry by case-insensitive exact name. The overlay request combines the bounding box and exact EMO1 through EMO7 codes. No unfiltered planning layer is requested.

Download **mapping-verification** and inspect mapping-verification.json. This is the only uploaded file for verify. It contains aggregate diagnostics. The workflow never commits mappings, publishes results or creates a PR in this mode. On failure inspect the failed acquisition step and resolve the source or filter mismatch before retrying. Never relax the spatial and overlay filter to investigate an error.

## Review the report

- **Extent.** Require bbox_covers_municipality to be true. If false, stop and review a revised study extent. Check municipal and locality counts, geometry repairs and any unexpected overlay codes. Empty or partial results cannot justify approval.
- **Scheme.** Check the reported codes on EMO7 polygons with positive area inside the municipality against the custodian's planning scheme register. Investigate absent or multiple candidates. Polygon counts precede dissolution. Do not infer the correct code solely from the largest count.
- **Keys.** Require unchanged hits and strictly increasing integer pfi on Planning and ufi on the two Admin layers. See the bore checks below. Layer records count retained rows after filtering. A single municipal row cannot demonstrate order across pages. Confirm identifier definitions and stability independently. An observed unique row key need not identify a unique locality. Check multi-part locality semantics before reporting.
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
2. During verification, keep the two paged reads of each bore layer ordered by siteid and feature for comparison with earlier reports. Also check a complete BORES response as described below. Preserve both legacy pair diagnostics. They cannot approve a mapping.
3. Require a documented siteid review for each bore layer, including sentinels. Require a shared identifier namespace and an independent BORES row identity review. Never use offsets, response order or locally generated IDs as substitutes.

## Run 7 and the proposed coverage method

[Run 7](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50161130569) on `06be07e` had verification ZIP SHA-256 `d45c80baea576a2ee251d6b9bc55559360395d0ea19457557e8dfb0287ef0d03`. Both layers returned one distinct feature value each. All 124 repeated BORES sites had two records. Adding feature or the two parish fields left 124 collisions in each case. Reject both combinations. The 1,624 distinct WFS IDs repeated across changed page boundaries, including one split site. This evidence applies to the filtered snapshot only.

### Complete response check

The saved schema does not establish a server sort expression for top-level WFS IDs. To avoid relying on tie order across offsets, verification adds one BORES read with the same selected fields and extent, requesting siteid ascending. The additional read costs two hits requests and one data request. Check the following before proposing approval.

- Require positive hits up to 2,000. This is a local safety ceiling chosen above the observed 1,624 rows. It is neither a service guarantee nor a population estimate. Request the exact count at offset zero. Reject incomplete, excessive or contradictory counts. Require unchanged final hits. Never resume a truncated response with offsets.
- Require nondecreasing integer site IDs and distinct, usable top-level IDs. Sort complete rows locally by numeric siteid then the exact string representation of the WFS ID. Compare every ID, selected property and geometry in this order with the paged reference. Only ties within a site may change order. Check `bores_complete_response_matches` in the report. Earlier reports cannot satisfy this check.
- Check `boresg_siteid_unique`. Coverage requires strictly increasing BORESG site IDs across pages. The 1,423 unique sites seen in run 7 provide evidence for that snapshot only.
- If approved, coverage repeats the complete BORES request twice using only mapped production fields. Both sets of canonical rows must agree before reconciliation. A short response, an exceeded ceiling or a mismatch stops the run. Seek a documented alternative if the service imposes a smaller limit.

### Evidence still required

1. For [BORES and BORESG](DATA_SOURCES.md), obtain custodian evidence of site ID scope, persistence, reuse and sentinel values. Confirm the WFS ID identifies a stable row within BORES. Record the definition, unit `identifier`, sentinels, official documentation URL, review date, successful verification_run_id and verification_zip_sha256 in complete_response_review. Reviewers must compare that reference against the actual artefact. Schema validation checks its format only.
2. For Vicmap, confirm ufi ordering and identity, municipal selection and locality semantics. The observed EMO value needs an official definition. Record scheme_review and scheme_value together. Retain the exact EMO7 filter, dissolution and municipal intersection.
3. After review, unique_sort_verified for BORES refers to the complete-response method and unique local ordering. For BORESG it refers to server ordering by siteid. Keep unresolved approvals disabled pending evidence. Leave unreviewed depth, accuracy and lithology unavailable. The full interval workflow remains blocked.

A successful offline test only demonstrates the handling of synthetic data. It cannot establish Victorian field semantics or authorise live acquisition.

## Run 6 and the next identifier review

[Run 6](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50155282917) on `cd6df5f` returned the same aggregate counts as run 5. The verification ZIP had SHA-256 `15009c6eb3073bd9e9afc3687eb9b498ebe3625e11f167bc889977958606e6b2`. Ordered repeat reads matched. The siteid and feature pair passed for BORESG, which had no repeated sites, and failed for BORES. The report cannot distinguish a collision from an unusable value or a descending pair. Do not approve this BORES mapping.

### Reading identifier_diagnostics in a future verification

Both bore layers report counts only. Read the following alongside the existing strict-order flags. Several failures can occur together.

| Diagnostic | Interpretation and action |
|---|---|
| repeated_sites | Number of distinct site IDs with multiple rows. Compare with extra rows to distinguish two-row sites from larger groups. |
| feature_issues | Missing property, explicit null, non-string, blank and reviewed sentinel are mutually exclusive. A zero sentinel count with no review gives no evidence about unknown codes. |
| distinct_feature_values | Number of distinct usable strings across the layer. A single value cannot separate repeated sites. |
| duplicate_pair_excess | Usable rows beyond the first occurrence of each exact siteid and feature pair, including non-adjacent repeats. Any excess rules out that pair. |
| descending_pairs | Decreases between successive usable pairs in response order, comparing integer site IDs then exact strings. Check custodian collation and sort support. A decrease in siteid itself stops acquisition earlier. |
| siteid_parishno_parishhole | BORES only. Discovery identified parishno as a string and parishhole as an integer. Count unusable rows and excess occurrences of each usable triple. Missing, blank or wrongly typed components are unusable. No trimming, case folding or assumed sentinel codes. |
| unique_wfs_ids | Count of distinct top-level IDs in a successful read. Both reads must return the same IDs, sequence and content. |
| first_page_breaks, repeat_page_breaks, page_breaks_changed | Actual internal page boundaries from returned lengths. Equal counts can still describe different boundaries. A false change flag means the test did not exercise a different split. |
| breaks_within_site | Distinct offsets across either read that split a repeated site. Zero means there was no direct evidence about paging through a tie. |

Verification varies the second read's requested count. It prefers the largest smaller size down to half the first returned page that would split a repeated site. Otherwise it requests one fewer row, with a minimum of one. Both passes keep the same filters and server sort. The service can impose its own smaller limit. The production BORESG path keeps the configured page size. BORES requires the complete response described above.

An ID set change stops acquisition with `bore_id_set_changed`. The same IDs in a different sequence produce `bore_id_order_changed`. A content change with unchanged ID sequence produces `bore_snapshot_changed`. Missing or duplicate row IDs fail within a pass. These failures permit no partial publication.

### Decisions for mapping approval

- The discovery schema exposes no documented sortable top-level GeoJSON ID property. The cross-page test checks repeatability under the requested sort. It cannot prove that the server can sort by WFS ID or that IDs persist across releases. Obtain the custodian's supported unique sort and evidence of its scope and stability.
- The parish fields are verification-only candidates. A complete collision-free triple would justify checking definitions, sentinel codes, reassignment and server ordering with the custodian. It would still require a reviewed mapping change. Keep the site join separate. If both candidates collide, seek a documented row identifier or another approved source.
- Keep the namespace, scheme, polygon keys and optional evidence reviews above pending. No raw property values, WFS identifiers or coordinates belong in the uploaded report. No identifier check grants coverage approval.
