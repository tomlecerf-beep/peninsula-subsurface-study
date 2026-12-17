import re

from defusedxml.ElementTree import fromstring

from .errors import require


def local(name):
    return name.split("}")[-1].split(":")[-1]


def xml(raw, root):
    tree = fromstring(raw, forbid_dtd=True)
    require(local(tree.tag) == root, "unexpected XML or service exception")
    return tree


def identifier(s):
    require(re.fullmatch("(?:[\\w.-]+:)?[\\w.-]{1,120}", s), "invalid identifier")
    return s


def capabilities(raw, hint):
    tree = xml(raw, "WFS_Capabilities")
    layers = [
        e
        for e in tree.iter()
        if local(e.tag) == "FeatureType"
        and any(
            local(c.tag) == "Name" and local(c.text).casefold() == hint.casefold()
            for c in e
        )
    ]
    require(len(layers) == 1, "missing or ambiguous layer")
    name = next(c.text for c in layers[0] if local(c.tag) == "Name")
    crs = sorted({c.text for c in layers[0] if local(c.tag).endswith(("CRS", "SRS"))})
    ops = sorted(
        {
            identifier(e.attrib["name"])
            for e in tree.iter()
            if local(e.tag) == "Operation"
        }
    )
    formats = sorted(
        {
            v.text
            for e in tree.iter()
            if e.get("name") == "outputFormat"
            for v in e.iter()
            if local(v.tag) == "Value" and re.fullmatch("[\\w./+;= -]{1,100}", v.text)
        }
    )
    require(
        all(
            re.fullmatch(
                "(?:EPSG:\\d+|urn:[a-zA-Z0-9:.]+|https?://www.opengis.net/[a-zA-Z0-9./#]+)",
                v,
            )
            for v in crs
        ),
        "unexpected CRS identifier",
    )
    return {"name": identifier(name), "operations": ops, "crs": crs, "formats": formats}


def describe(raw, metadata, source):
    schema = xml(raw, "schema")
    fields = []
    geometry = None
    for seq in schema.iter():
        if local(seq.tag) == "sequence":
            for e in seq:
                if local(e.tag) == "element":
                    name = identifier(e.attrib["name"])
                    typ = identifier(e.attrib["type"])
                    fields.append({"name": name, "type": typ})
                    if re.search("Point|Geometry|Polygon|Surface", typ):
                        require(not geometry, "ambiguous geometry")
                        geometry = name
    require(fields, "missing fields")
    names = [f["name"] for f in fields]
    # A field-name screen can nominate a table, never authorise an interval join.
    roles = {
        "site": {"siteid", "bore", "bore_id", "site_id"},
        "log": {"log", "log_id", "logid"},
        "top": {"from", "from_m", "depth_from", "from_depth"},
        "bottom": {"to", "to_m", "depth_to", "to_depth"},
        "description": {
            "text",
            "description",
            "lithology",
            "lith_desc",
            "lithology_description",
        },
    }
    missing = [
        role
        for role, aliases in roles.items()
        if not aliases.intersection(n.casefold() for n in names)
    ]
    interval_fields = [
        n for n in names if any(n.casefold() in aliases for aliases in roles.values())
    ]
    return dict(
        metadata,
        id=source,
        fields=fields,
        geometry=geometry,
        count=None,
        gaps=[
            "Verify identifiers, stable sort, CRS, geometry, scheme, units and depth reference",
            "Missing possible interval roles — " + ", ".join(missing)
            if missing
            else "Review possible interval table and identifier join before use",
        ],
        join_candidates=[n for n in names if re.search("id|bore", n, re.IGNORECASE)],
        interval_candidates=[] if missing else interval_fields,
    )
