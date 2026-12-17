# GIS evidence and positional sensitivity

This phase uses the existing Shire and dissolved EMO7 populations. It takes no input from the separate 957-shape bushfire study. The public summary contract and the three permitted release files remain unchanged. Stage 3 writes an aggregate report under the private run directory at reports/positional-sensitivity.json. The audit presents these tables and provenance carries their validated aggregate inputs. No contact events, site keys, coordinates or descriptions are added to the tables.

## Independent extraction benchmarks

These observations were supplied from a separate investigation. Its spatial extent, snapshot and row-selection rules have not been reconciled with this study. They are neither production results nor acceptance thresholds. No extract has been imported.

| Independent observation | Value |
|---|---:|
| BORES rows | 1,384 |
| Distinct BORES site IDs | 1,327 |
| BORESG IDs | 1,257 |
| BORESG IDs without a BORES match | 0 |
| Sites with positive raw litho_no | 1,249 |
| Sites with raw locn_acc equal to 100 or 300 | 1,236 |

The difference of 57 rows makes it unsafe to assume siteid uniquely orders BORES rows. It does not identify how many sites have conflicting records. In the previous [verification failure](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50142118649) BORES GetFeature returned HTTP 200. The diagnostic did not establish why processing stopped.

Use [the bore row checks](MAPPING_VERIFICATION.md#bore-row-identity-and-approval) for verification and coverage. Reconcile hits and reject missing or overlapping WFS feature IDs. Compare sets of positions for shared site IDs without multiplying joins. Count a site once if any row meets a raw benchmark condition. These are bounding-box diagnostics. Ties may be unstable between pages. No observation authorises coverage. Obtain a documented, stable unique row sort key before production paging. Keep siteid as a separate candidate bore join. Never resolve ambiguous IDs by proximity.

## Field review register

The saved [discovery report](https://github.com/tomlecerf-beep/peninsula-subsurface-study/actions/runs/50036262078) confirmed these XML names and types. Its ZIP SHA-256 was `40bfd0f08ac092a55b09cc360230b951b097f3abcba1d2c86b43655b34591154`. The owner workflow checks candidate types against subsequent WFS schemas. It does not download these extra fields merely to inspect their types.

| Layer | Observed fields | Required custodian evidence |
|---|---|---|
| BORES | parishno (string), parishhole (int) | Verification-only collision check with siteid. Confirm scope, reuse, missing codes and persistence before considering a sort change. |
| Both | feature (string) | Test as a secondary sort field and document its stability, sentinel values and meaning. |
| Both | siteid (int) | Scope, persistence, sentinel IDs, reuse, row cardinality and shared namespace |
| BORES | depth (double), litho_no (short) | Units, final depth reference, meaning of count, absent logs, censored and sentinel values |
| BORES | locn_acc (int), locn_meth (string) | Horizontal accuracy definition, units, codes, rounding, method, zero and unknown conventions |
| BORES | elev_gl (double), elev_acc (short) | Ground-level reference, vertical datum, precision classes and units |
| BORES | datum (string), zone (short), easting and northing (double) | Original CRS, axis order, transformation history and units |
| BORESG | coll_incl, coll_azi, eoh (double), eohlith1 (string), locn_acc (int) | Angle conventions, depth reference, end-of-hole meaning and accuracy definitions independent of BORES |

All reviews start null. Populate each applicable review in data/field_mappings.json through a separate reviewed change, with a Victorian government documentation URL, date, definition, unit and explicit sentinel list. An empty list needs evidence that there are no sentinel codes. Verify that raw locn_acc is a horizontal distance in metres before enabling it. A code lookup or a different unit requires a separately tested conversion first. Review siteid on both sources. Do not convert reported inclination to vertical depth or assume missing inclination means vertical.

## Evidence measures

Report each distinct reconciled Shire collar and the subset whose recorded point is covered by EMO7. Distinct IDs and distinct positions differ where sites coincide. Within each population report all collars, ≤25 m, >25–100 m, >100–300 m, >300 m and unknown. Count unique positions within rows independently. Do not add position counts across groups. Unverified accuracy leaves all collars unknown and the metre rows unavailable.

A positive count requires at least one known reviewed litho_no value. The positive total is null if no counts are known. A count does not establish access. Accessible means at least one joined, individually valid interval, even if overlapping sections later exclude the log. The summary's interval metric uses retained logs after conflict checks. Continuous and classified measures retain the original single-log vertical 4–10 m tests. Neither requires a positive count indicator. Coverage-only runs leave interval measures null.

For each Shire collar, treat reviewed accuracy as the radius of a closed disc for sensitivity only. Inside means the point is covered and its distance to the nearest polygon boundary is at least the radius. Outside means an exterior point is farther than the radius from EMO7. Other known cases cross or touch the boundary, including contact from within a polygon hole. An interior tangent disc is covered. A documented zero radius tests the point itself. No probability or confidence level is implied. Never assign a radius to a missing, sentinel or unverified value.

## Optional terrain adapter

Real Vicmap 10 m DEM use is disabled in both the policy and source roster. No elevation file was acquired, opened or distributed for this study. Synthetic planes and curved surfaces exercise the adapter. Before activation, independently verify the exact product, version, Victorian catalogue, custodian, attribution, licence including derivatives, acquisition chain, SHA-256, vertical datum, metre units, scale, offsets and missing-data mask. A future approval PR must change the allowlist and frozen source policy, then review publication rights separately. No ELVIS or substitute terrain source is permitted.

The optional rasterio dependency supports local single-band north-up EPSG:7855 GeoTIFFs in AHD metres. The adapter streams a file checksum and works in tiles. Fit an intercept and two gradients by ordinary least squares at grid vertices over centred 6×6, 10×10 and 14×14 elevation cells. Require at least 29, 80 and 157 finite unmasked elevations respectively, including edge losses in the denominator. Slope is the arctangent of gradient magnitude in degrees. Reject singular fits.

Assign each recorded EMO7 position once to its nearest vertex, breaking ties east and south. Compare distinct positions with the entire dissolved EMO7 area weighted by the exact clipped square metres of each vertex's 10 m square. Preserve holes and partial cells. Report total and valid support, mean slope, location minus area mean, and percentage distributions with degree edges 0, 5, 10, 15, 20, 30 and 90. Bins include their lower edge and the last includes 90. Report means on support valid at all three widths to distinguish window sensitivity from changing coverage. Missing terrain is never zero slope. These comparisons do not establish landslide risk or representativeness.
