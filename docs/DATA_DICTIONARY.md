# Evidence and missing values

The JSON Schemas define the exact contract. IDs remain strings, preserving leading zeros. Source record IDs distinguish custodian rows. Namespace and bore ID identify a bore. Log ID separates different logs. Measured downhole and unknown references stay separate from verified vertical metres below ground level. No inclination correction is inferred. Original rows remain in private snapshots.

The evidence block describes Shire-wide collars, unique positions, matched geological indicators and progressively stronger log tests. The EMO7 block counts the boundary as inside. Localities include only positive EMO7 area. Shire-wide depths use disjoint bins below 3, [3,4), [4,10) and 10 or more metres. Class counts are interval counts. Contact events may exceed contributing bores. Quality combines record counts and distinct bore counts as indicated by field names.

Available means evaluated. Partial indicates incomplete data such as missing depths. Unavailable indicates missing capability. Suppressed protects small groups. Null is never evidence of zero. Coverage runs leave interval and contact results unavailable. The public contract excludes individual record details.
