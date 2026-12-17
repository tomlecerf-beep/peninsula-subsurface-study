def report(summary, meta):
    s = summary
    lines = [
        "# Mornington Peninsula subsurface evidence audit",
        "",
        f"Run {s['run_id']} · {s['release_status']} · methodology {s['methodology_version']} · rules {s['rules_version']}",
        f"Snapshot `{meta['snapshot']}` retrieved from {meta['started']} to {meta['ended']}.",
        "",
        "Adjacent vertical granular over clay intervals use a 0.5 m minimum on both sides. The inclusive 4–10 m test is independent of complete coverage.",
        "Inside uses all Shire collars. Band percentages use EMO7 collars. Shallow uses known vertical depths. Classification uses valid intervals. Occupancy uses positive-area cells and proximity uses dissolved EMO7 area.",
        "Geological record indicators count matched BORESG identifiers. Conflicts, non-vertical contacts and ambiguous locality joins are excluded from their respective measures.",
        "Missing or withheld values appear as —. Small contact groups and related totals are withheld together.",
    ]

    def table(value, prefix=""):
        if isinstance(value, dict):
            for k, v in sorted(value.items()):
                table(v, prefix + " " + k.replace("_", " "))
        elif isinstance(value, list):
            for i, v in enumerate(value):
                table(v, prefix + " " + str(i + 1))
        else:
            lines.append(f"| {prefix.strip()} | {('—' if value is None else value)} |")

    for key in (
        "region",
        "evidence",
        "emo7",
        "depths",
        "classifications",
        "contacts",
        "spatial_coverage",
        "quality",
        "localities",
        "terrain_bias",
    ):
        lines.extend(
            [
                "",
                "## " + key.replace("_", " ").title(),
                "",
                "| Measure | Value |",
                "|---|---:|",
            ]
        )
        table(s[key])
    position = meta["positional_sensitivity"]
    lines.extend(
        [
            "",
            "## Positional sensitivity",
            "",
            "Rows count distinct collar IDs at recorded positions. Co-located IDs share a location. A positive lithology count is an indicator only. Accessible intervals include joined valid rows before competing or overlapping sections are excluded from band evidence.",
            "A dash means unavailable. Unknown accuracy includes missing, sentinel and unverified values. Metre bands require a documented field review.",
            "",
        ]
    )
    for scope, title in (("shire", "Shire"), ("emo7", "Recorded inside EMO7")):
        lines.extend(
            [
                "### " + title,
                "",
                "| Accuracy | Collars | Locations | Known lithology counts | Positive counts | Accessible intervals | Continuous 4–10 m | Classified 4–10 m |",
                "|---|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for name, label in (
            ("all", "All"),
            ("up_to_25m", "≤25 m"),
            ("over_25_to_100m", ">25–100 m"),
            ("over_100_to_300m", ">100–300 m"),
            ("over_300m", ">300 m"),
            ("unknown", "Unknown"),
        ):
            row = position[scope][name] or {}
            values = [
                row.get(k)
                for k in (
                    "collars",
                    "unique_locations",
                    "known_lithology_count",
                    "positive_lithology_count",
                    "accessible_intervals",
                    "continuous_4_10m",
                    "classified_4_10m",
                )
            ]
            lines.append(
                "| "
                + label
                + " | "
                + " | ".join("—" if v is None else str(v) for v in values)
                + " |"
            )
        lines.append("")
    lines.extend(
        [
            "### EMO7 boundary sensitivity",
            "",
            "Circular buffers around Shire collars are sensitivity assumptions with no assigned probability. Crossing includes external tangency. No distance is inferred for unknown accuracy.",
            "",
            "| Buffer | Collars |",
            "|---|---:|",
        ]
    )
    for key in ("inside", "crossing", "outside", "unknown"):
        table(position["boundary"][key], key.capitalize())
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            *["- " + x for x in s["limitations"]],
            "",
            "## Attribution",
            "",
            "Adapted, clipped and aggregated under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).",
        ]
    )
    counts = {r["id"]: r["count"] for r in meta["sources"]}
    for r in s["sources"]:
        lines.append(
            f"- [{r['name']}]({r['catalogue_url']}) — {r['custodian']} ({counts[r['id']]} records)"
        )
    lines.extend(
        [
            "",
            "Use the recorded commit, frozen lock and retained private snapshot. Follow docs/REPRODUCIBILITY.md for offline replay.",
        ]
    )
    return ("\n".join(lines) + "\n").encode()
