# Deterministic lithology

Preserve original descriptions. Apply Unicode NFKC, case folding and whitespace collapse. Check uncertainty, negation and punctuation before matching complete descriptions against every expression in data/lithology_rules.json. Blank, uncertain, conflicting and unmatched text is unknown. Lowest numeric priority breaks equivalent ties. A new rule needs a version, review, positive examples and counterexamples.

Only explicit sand and gravel rules qualify above explicit clay. Mixed cohesive and granular descriptions and silt remain semi-permeable proxies. Competent rock is separate. Pug, unspecified rock, fill, weathered or fractured material and ambiguous deposits cannot establish the required contrast. Unknown descriptions go to a private spreadsheet-safe CSV. Canonical originals stay unchanged.

Sort each log independently. Deduplicate identical intervals and exclude overlapping logs. Never splice, interpolate or reinterpret a measured hole length as vertical depth. Missing descriptions interrupt classified coverage. Contacts require adjacent included intervals even where the complete band is unavailable.
