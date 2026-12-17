import re
from copy import deepcopy

from .config import CORE, SOURCES, validate
from .coverage import pct
from .errors import require

LIMITS = [
    "Missing public records cannot establish that no investigation occurred.",
    "Provisional lithology proxies cannot establish hydraulic conductivity, failure planes, perched water or landslide risk.",
    "Coverage is not site representativeness. No causal inference or government endorsement.",
    "BORESG may include assay-only or minerals records. It does not establish accessible intervals.",
    "Independent expert review is required. Shire edges truncate proximity measures.",
]
TERRAIN = "No approved terrain source. Slope comparisons deferred."


def check(s, public=True):
    validate("peninsula_borehole_summary", s)
    require(
        re.fullmatch(
            "[A-Za-z0-9_-]{1,80}",
            s["run_id"],
        )
        and s["limitations"] == LIMITS
        and (s["terrain_bias"]["reason"] == TERRAIN),
        "unexpected text",
    )
    require([r["id"] for r in s["sources"]] == sorted(CORE), "sources")
    for r in s["sources"]:
        require(
            all(
                r[k] == SOURCES[r["id"]][k]
                for k in (
                    "name",
                    "catalogue_url",
                    "license",
                    "custodian",
                )
            ),
            "source metadata",
        )
    e, m, c, d, k, g = [
        s[key]
        for key in (
            "evidence",
            "emo7",
            "classifications",
            "depths",
            "contacts",
            "spatial_coverage",
        )
    ]
    full = s["release_status"] == "full"
    n = e["unique_collars"]
    a = m["collars_inside"]
    require(
        n == a + m["collars_outside"]
        and max(
            e["unique_collar_locations"],
            e["geological_record_indicators"],
        )
        <= n
        and (m["collars_on_boundary"] <= a)
        and (m["inside_pct"] == pct(a, n)),
        "population",
    )
    require(0 < s["region"]["emo7_area_km2"] <= s["region"]["area_km2"], "area")
    require(
        sum(r["collars"] for r in s["localities"]) + m["unassigned_locality_collars"]
        == a,
        "locality count",
    )
    if d["status"] != "unavailable":
        known = d["known_depth_bores"]
        require(
            known + d["unknown_depth_bores"] == n
            and known
            == sum(
                d[x]
                for x in (
                    "below_3m",
                    "from_3_to_below_4m",
                    "from_4_to_below_10m",
                    "at_least_10m",
                )
            )
            and (d["shallow_pct"] == pct(d["below_3m"], known)),
            "depth bins",
        )
    for r in s["localities"]:
        require(
            re.fullmatch(
                "[\\w-]{1,32}",
                r["locality_id"],
            )
            and re.fullmatch("[A-Za-z '-]{1,80}", r["name"])
            and (r["emo7_area_km2"] > 0)
            and (r["geological_record_indicators"] <= r["collars"]),
            "locality",
        )
        v = r["bores_with_contacts_4_10m"]
        require(
            r["contact_status"] == k["status"]
            and (
                v is None
                and k["status"] != "available"
                or (
                    k["status"] == "available"
                    and v <= r["bores_with_intervals"]
                    and (not public or not 0 < v < 5)
                )
            ),
            "local suppression",
        )
    for r, num in [(e, n), (m, a)] + [(r, r["collars"]) for r in s["localities"]]:
        i = r["bores_with_intervals"]
        j = r.get("continuous_band_bores", r.get("bores_with_continuous_4_10m"))
        h = r.get("classified_band_bores", r.get("bores_with_classified_4_10m"))
        require(h <= j <= i <= num if full else i is j is h is None, "band bounds")
    cells = g["intersecting_grid_cells"]
    require(
        g["occupied_grid_cells"] <= min(cells, a)
        and g["occupied_grid_pct"]
        == pct(
            g["occupied_grid_cells"],
            cells,
        )
        and (
            g["emo7_area_within_100m_pct"]
            <= g["emo7_area_within_250m_pct"]
            <= g["emo7_area_within_500m_pct"]
        ),
        "spatial",
    )
    for row, num, area in [(m, a, s["region"]["emo7_area_km2"])] + [
        (
            r,
            r["collars"],
            r["emo7_area_km2"],
        )
        for r in s["localities"]
    ]:
        require(row["collars_per_km2"] == num / area, "collar density")
        require(
            row["interval_bores_per_km2"]
            == (row["bores_with_intervals"] / area if full else None),
            "interval density",
        )
    require(
        len({r["locality_id"] for r in s["localities"]}) == len(s["localities"]),
        "duplicate locality",
    )
    if d["status"] == "unavailable":
        require(
            all((v is None for key, v in d.items() if key != "status")),
            "missing depths",
        )
    if full:
        for key, reference in [
            ("bores_with_intervals", "bores_with_intervals"),
            ("continuous_band_bores", "bores_with_continuous_4_10m"),
            ("classified_band_bores", "bores_with_classified_4_10m"),
        ]:
            require(
                sum(r[key] for r in s["localities"]) <= m[key] <= e[reference],
                "nested coverage",
            )
        t = c["valid_intervals"]
        require(
            t
            and c["status"] == "available"
            and (
                sum(c["by_class"].values())
                == t
                == c["classified_intervals"] + c["unknown_intervals"]
            )
            and (c["unknown_intervals"] == c["by_class"]["unknown"])
            and (c["classified_pct"] == pct(c["classified_intervals"], t))
            and (c["unknown_pct"] == pct(c["unknown_intervals"], t)),
            "classes",
        )
        require(
            [r["minimum_thickness_m"] for r in k["sensitivity"]] == [0.25, 0.5, 1],
            "sensitivity",
        )
        require(
            m["continuous_band_pct"] == pct(m["continuous_band_bores"], a)
            and m["classified_band_pct"] == pct(m["classified_band_bores"], a),
            "band pct",
        )
        require(k["status"] in ("available", "suppressed"), "contact status")
    else:
        require(
            m["continuous_band_pct"] is m["classified_band_pct"] is None,
            "unavailable coverage",
        )
        require(
            c["status"] == k["status"] == "unavailable"
            and (not k["sensitivity"])
            and all(
                (v is None for key, v in c.items() if key not in ("status", "by_class"))
            )
            and all(v is None for v in c["by_class"].values()),
            "coverage only",
        )
    if k["status"] == "available":
        require(
            k["bores_with_contacts_4_10m"]
            <= k["bores_with_contacts"]
            <= k["eligible_bores"]
            <= e["bores_with_intervals"]
            and k["bores_with_contacts_4_10m"]
            <= k["contacts_4_10m"]
            == k["depth_distribution"]["from_4_through_10m"]
            and (sum(k["depth_distribution"].values()) == k["candidate_contacts"]),
            "contacts",
        )
        q = [
            k[x]
            for x in (
                "q25_contact_depth_m",
                "median_contact_depth_m",
                "q75_contact_depth_m",
            )
        ]
        require(
            q[0] <= q[1] <= q[2] if k["candidate_contacts"] else q == [None] * 3,
            "quantiles",
        )
        for field in ("candidate_contacts", "bores_with_contacts", "contacts_4_10m"):
            low, primary, high = [row[field] for row in k["sensitivity"]]
            require(
                low >= primary >= high and primary == k[field], "sensitivity counts"
            )
        for row in [k, *k["sensitivity"]]:
            require(
                max(
                    row["bores_with_contacts"],
                    row["contacts_4_10m"],
                )
                <= row["candidate_contacts"],
                "event bounds",
            )
            if public:
                require(
                    not any(
                        0 < x < 5
                        for x in [
                            row["bores_with_contacts"],
                            row["contacts_4_10m"],
                            k["bores_with_contacts_4_10m"],
                            *k["depth_distribution"].values(),
                        ]
                    ),
                    "small group",
                )
    else:
        require(
            all(
                (
                    v is None
                    for key, v in k.items()
                    if key
                    not in (
                        "status",
                        "depth_distribution",
                        "sensitivity",
                    )
                )
            )
            and all(v is None for v in k["depth_distribution"].values())
            and all(
                (
                    v is None
                    for r in k["sensitivity"]
                    for key, v in r.items()
                    if key != "minimum_thickness_m"
                )
            ),
            "suppression",
        )
    return s


def suppress(summary, small):
    s = deepcopy(check(summary, False))
    if small or any(
        0 < (r["bores_with_contacts_4_10m"] or 0) < 5 for r in s["localities"]
    ):
        k = s["contacts"]
        for group in [k, k["depth_distribution"], *k["sensitivity"]]:
            for key, v in group.items():
                if key != "minimum_thickness_m" and (not isinstance(v, (dict, list))):
                    group[key] = None
        k["status"] = "suppressed"
        for r in s["localities"]:
            r.update(contact_status="suppressed", bores_with_contacts_4_10m=None)
    return check(s)
