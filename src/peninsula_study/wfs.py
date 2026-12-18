import json
import re
from itertools import pairwise

from .config import CFG, LGA, MANIFEST, OVERLAY, encode
from .discovery import local, xml
from .errors import require


def coordinate(x, y, crs):
    if crs.endswith("4326"):
        if crs.startswith(("urn:", "http://www.opengis.net/def/")):
            x, y = (y, x)
        require(140 < x < 151 and -40 < y < -33, "implausible geographic coordinates")
    else:
        require(
            crs == "EPSG:7855" and 0 < x < 1000000 and (5000000 < y < 6500000),
            "unsupported or implausible CRS",
        )
    return [x, y]


def gml(raw, expected=None):
    tree = xml(raw, "FeatureCollection")
    for member in tree:
        require(local(member.tag) == "member" and len(member) == 1, "GML member")
        record = member[0]
        point = record.find(".//{*}Point")
        require(point is not None, "expected GML point")
        crs = point.attrib["srsName"]
        require(expected is None or crs == expected, "unverified GML CRS")
        x, y = map(float, point.findtext("{*}pos").split())
        yield {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coordinate(x, y, crs)},
            "properties": {local(e.tag): e.text for e in record if not len(e)},
        }


def page(raw, expected, *, complete_total=None):
    if raw.lstrip().startswith(b"<"):
        return list(gml(raw, expected))
    data = json.loads(raw)
    require(
        data["type"] == "FeatureCollection" and isinstance(data["features"], list),
        "malformed page",
    )
    if complete_total is not None:
        for field in ("numberMatched", "numberReturned", "totalFeatures"):
            require(
                str(data.get(field, complete_total)) == str(complete_total),
                "incomplete BORES response",
            )
    crs = data["crs"]["properties"]["name"]
    if crs in {
        "urn:ogc:def:crs:EPSG::7855",
        "urn:x-ogc:def:crs:EPSG:7855",
        "http://www.opengis.net/def/crs/EPSG/0/7855",
    }:
        crs = "EPSG:7855"
    require(crs == expected, "unverified CRS")

    def transform(coords):
        if isinstance(coords[0], list):
            return [transform(c) for c in coords]
        x, y = coords
        return coordinate(x, y, crs)

    for f in data["features"]:
        require(f["type"] == "Feature", "feature")
        f["geometry"]["coordinates"] = transform(f["geometry"]["coordinates"])
    return data["features"]


def sort_fields(fields):
    if "bore" in fields:
        return (
            [fields["bore"], fields["tie_breaker"]]
            if "tie_breaker" in fields
            else [fields["bore"]]
        )
    return [fields["id"]]


def query(source, layer, mapping, *, checking=False):
    require(
        (mapping["verified"] or checking) and "application/json" in layer["formats"],
        "unverified or unsupported",
    )
    fields = mapping["fields"]
    require(
        set(fields.values()) <= {x["name"] for x in layer["fields"]}
        and layer["geometry"] == fields["geometry"],
        "missing fields",
    )
    require(
        all(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*", v) for v in fields.values()),
        "unsafe field",
    )
    b = MANIFEST["study_bbox_epsg4326"]
    expr = f"BBOX({fields['geometry']},{b['min_lon']},{b['min_lat']},{b['max_lon']},{b['max_lat']},'EPSG:4326')"
    if source == LGA:
        expr = f"{fields['name']} ILIKE 'Mornington Peninsula'"
    if source == OVERLAY:
        codes = ",".join("'" + c + "'" for c in CFG["allowed_overlay_codes"])
        expr += f" AND {fields['code']} IN ({codes})"
    return {
        "typeNames": layer["name"],
        "propertyName": ",".join(dict.fromkeys(fields.values())),
        "sortBy": ",".join(name + " A" for name in sort_fields(fields)),
        "srsName": mapping["crs"],
        "CQL_FILTER": expr,
    }


def pages(
    get,
    params,
    key,
    limit=10000,
    *,
    feature_ids=False,
    size=None,
    boundaries=None,
    complete=False,
):

    def hits():
        value = xml(
            get(dict(params, resultType="hits")),
            "FeatureCollection",
        ).attrib["numberMatched"]
        require(value.isdigit(), "unknown count")
        return int(value)

    size = size or CFG["page_size"]
    total = hits()
    if complete:
        require(0 < total <= size, "BORES response limit")
        size = total
    rows: list[dict] = []
    ids = set()
    n = 0
    while len(rows) < total:
        require(n < limit, "page limit")
        batch = page(
            get(
                dict(
                    params,
                    startIndex=len(rows),
                    count=size,
                    outputFormat="application/json",
                )
            ),
            params["srsName"],
            complete_total=total if complete else None,
        )
        require(
            batch and len(batch) <= size and len(batch) + len(rows) <= total,
            "incomplete or excessive page",
        )
        require(not complete or len(batch) == total, "incomplete BORES response")
        for f in batch:
            # GeoJSON feature IDs identify rows within a layer, never sites.
            value = f.get("id") if feature_ids else f["properties"][key]
            require(
                type(value) in (int, str)
                and str(value).strip()
                and (str(value) not in ids),
                "duplicate ID",
            )
            ids.add(str(value))
        if boundaries is not None and rows:
            boundaries.append(len(rows))
        rows.extend(batch)
        n += 1
    require(hits() == total, "changed count")
    return rows


def probe_size(rows, first_size):
    """Prefer a split inside a repeated site without more than doubling pages."""
    ties = {
        i
        for i in range(1, len(rows))
        if rows[i - 1]["properties"]["siteid"] == rows[i]["properties"]["siteid"]
    }
    for size in range(first_size - 1, (first_size - 1) // 2, -1):
        if not ties.isdisjoint(range(size, len(rows), size)):
            return size
    return max(1, first_size - 1)


def compare_bore_rows(rows, repeat):
    ids = [r["id"] for r in rows]
    again = [r["id"] for r in repeat]
    require(set(ids) == set(again), "changed bore IDs")
    require(ids == again, "reordered bore IDs")
    require(encode(rows) == encode(repeat), "changed bore rows")


# An explicit request ceiling, independent of observed totals or server limits.
MAX_COMPLETE_BORES = 2000


def complete_bores(get, params, review, *, reference=None):
    """Never page across a site tie. Compare complete reads in canonical order."""

    def read():
        rows = pages(
            get,
            dict(params, sortBy="siteid A"),
            None,
            feature_ids=True,
            size=MAX_COMPLETE_BORES,
            complete=True,
        )
        sentinels = {str(v) for v in (review or {}).get("sentinels", [])}
        require(
            all(
                type(f["properties"]["siteid"]) is int and str(f["id"]) not in sentinels
                for f in rows
            ),
            "invalid BORES identity",
        )
        require(
            all(
                a["properties"]["siteid"] <= b["properties"]["siteid"]
                for a, b in pairwise(rows)
            ),
            "invalid BORES identity",
        )
        return rows

    def canonical(rows):
        return sorted(rows, key=lambda f: (f["properties"]["siteid"], str(f["id"])))

    first = canonical(read())
    second = canonical(read() if reference is None else reference)
    compare_bore_rows(first, second)
    return first


def bore_pages(get, params, *, probe=None):
    """In verification only, move page breaks on the existing second read."""
    first: list[int] = []
    second: list[int] = []
    rows = pages(get, params, None, feature_ids=True, boundaries=first)
    size = CFG["page_size"]
    if probe is not None:
        size = probe_size(rows, next(iter(first), len(rows)))
    repeat = pages(get, params, None, feature_ids=True, size=size, boundaries=second)
    compare_bore_rows(rows, repeat)
    if probe is not None:
        cuts = set(first) | set(second)
        probe.update(
            unique_wfs_ids=len(rows),
            first_page_breaks=len(first),
            repeat_page_breaks=len(second),
            page_breaks_changed=first != second,
            breaks_within_site=sum(
                rows[i - 1]["properties"]["siteid"] == rows[i]["properties"]["siteid"]
                for i in cuts
            ),
        )
    return rows
