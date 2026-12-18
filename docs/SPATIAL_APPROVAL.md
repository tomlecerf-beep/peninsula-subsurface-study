# Spatial coverage mapping review

Reviewed 18 December 2026 against [verification run 8](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50194408610) at `4a53887098d28135224d9b4150d20b7702d7109b`. **Coverage is blocked.** Run `make readiness` offline to list outstanding mapping checks. The command prints a status and does not dispatch a workflow. Coverage preflight enforces the same checks before network access. All existing source, licence, privacy and owner controls still apply.

## Decisions

| Layer | Decision | Evidence and limits |
|---|---|---|
| LGA_POLYGON | Approve within a snapshot | Use LGA_NAME for the exact case-insensitive municipal selection. Require a nonempty municipal geometry and full extent. The single returned row cannot demonstrate multi-page sorting. |
| LOCALITY_POLYGON | Approve within a snapshot | Use LOCALITY_NAME, the disambiguated locality label. Order by UFI and intersect the locality geometry with the clipped EMO7 area. |
| PLAN_OVERLAY | Accept EMO interpretation and PFI definition | SCHEME_CODE EMO means Erosion Management. Require exact ZONE_CODE EMO7 for schedule 7. The municipal boundary determines geographic scope. PFI ordering remains unverified on the delivered WFS. |
| BORES | Accept the complete-response test only | Run 8 established agreement with paged reads for one extraction. Custodian documentation for row identity, site IDs and missing values remains outstanding. |
| BORESG | Hold | The public description identifies a subset of BORES. Confirm site key scope, missing codes and the supply condition below. A matching row may reflect assay data alone. |

### Vicmap evidence

[Admin product specification v3.6](https://www.land.vic.gov.au/__data/assets/word_doc/0029/538184/vicmap-admin-product-data-specification-v3.6.docx), sections “Unique Feature identifier (UFI)”, “LGA_POLYGON” and “LOCALITY_POLYGON”, documents UFI assignment at creation and edit, uniqueness validation, the gazetted boundaries and name fields. Use UFI within a single extraction only. Never join releases on it. The generic metadata uniqueness flags differ from the product specification. Require a strictly increasing, non-null integer UFI and matching counts at acquisition. Revisit these approvals if the delivered schema or versioning changes.

[Planning product description v1.5](https://www.land.vic.gov.au/__data/assets/pdf_file/0028/494560/Vicmap-Planning-Product-Description-1.5.pdf), “Scheme codes” and the Scheme_Code and Zone_Code attribute entries, establishes the EMO interpretation. The [Planning data model v3.1](https://www.land.vic.gov.au/__data/assets/pdf_file/0036/494559/Vicmap-Planning-Data-Model-3.1.pdf) includes UFI. The [PLAN_OVERLAY attribute register](https://metashare.maps.vic.gov.au/geonetwork/srv/api/records/47847f20-b7ab-5cb9-8baf-c88ed6500988/formatters/sdm-html?root=div-sdm) lists UFI as optional with Unique N and PFI as mandatory with Unique Y. Run 8 observed strict UFI order only for the filtered sample. The saved [discovery schema](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50036262078) lists pfi as an integer. Use it as the candidate overlay key and require separate evidence of strict ordering before production. The Admin specification alone cannot settle this Planning question.

### BORES and BORESG evidence

The SHA-256 of the validated run 8 verification ZIP is `250bb3e068de65418b2227179cc0491ac67a34c8fc05d3a477922318c80481db`. The recorded run and digest are distinct from a custodian review. Preflight checks both against the BORES review. Reviewers must inspect the original artefact independently. The report confirmed complete-response agreement and unique BORESG site IDs. Neither finding establishes persistence or the meaning of undocumented sentinel codes.

[Resources Victoria](https://resources.vic.gov.au/geology-and-data/maps-reports-data/drillhole-database) describes the database. The [BORES catalogue](https://discover.data.vic.gov.au/dataset/boreholes-from-earth-resources-database) describes multiple bore categories. Its linked full metadata returned HTTP 403 during review. The [BORESG catalogue](https://discover.data.vic.gov.au/dataset/borehole-geology-from-earth-resources-database) and [BORESG metadata](https://metashare.maps.vic.gov.au/geonetwork/srv/api/records/e29e7f24-94f5-5324-8fde-ca145f7a565c/formatters/sdm-html?root=div-sdm) support the subset interpretation. The metadata lists SITEID as numeric, optional and non-unique. No reviewed source establishes a common persistent namespace or the WFS ID lifecycle.

The BORESG Access Constraint lists CC BY 4.0 and also says “Can't supply Coal or Groundwater Boreholes to external Clients”. Its application to the open endpoint and aggregate publication is unclear. Obtain an official clarification before further live acquisition or publication. Record the supporting Victorian government document, decision and review date in supply_review only if the intended use is permitted. If exclusions are required, implement and test them before approval.

## Planning verification without bore acquisition

The owner-only `verify-planning` mode requests schema and features for PLAN_OVERLAY, LGA_POLYGON and LOCALITY_POLYGON only. Capabilities describe the shared endpoint. It never requests BORES or BORESG features. The overlay filter retains the extent and exact EMO1 to EMO7 list.

The check repeats the PFI-ordered read with a smaller requested page size. It rejects unchanged actual page boundaries, unexpected codes, mismatched content or counts, duplicate or non-increasing IDs, incomplete extent and missing EMO7 area. It validates the expected scheme and clips the dissolved EMO7 area to the municipal boundary. Only the aggregate planning-verification.json can be uploaded on success. This mode cannot publish.

After owner review of a successful planning report, verify its ZIP digest against GitHub and record verification_run_id and verification_zip_sha256 in pfi_verification in a separate reviewed change. Run 8 used UFI and cannot supply the PFI evidence. The application checks for separate references. Reviewers must independently check the referenced report. Do not mark ordering verified before this review.

## Evidence needed to unblock the review

1. Use the [draft Geological Survey enquiry](GSV_ENQUIRY.md) to ask Resources Victoria whether SITEID has the same namespace and reuse rules in both layers, which values are invalid, and whether the top-level BORES WFS ID reliably distinguishes rows. Resolve the external supply condition above.
2. Review the separate Planning verification before approving PFI. Investigate a failed check with Vicmap Planning. Never fall back silently to UFI.
3. Record evidence for the outstanding reviews and flags in a reviewed change. Recheck `make readiness` and `make verify`. Keep depth, accuracy, lithology counts and intervals unavailable until separately supported. Never infer a Shire or EMO7 population from bounding-box counts.
