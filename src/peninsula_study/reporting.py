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
