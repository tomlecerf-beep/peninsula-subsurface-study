import time
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx

from .config import CFG, LGA, OVERLAY, SOURCES, digest
from .errors import Invalid, require
from .licensing import approve


def fetch(source, params, folder, requests, clock, transport=None, sleep=time.sleep):
    approve(
        [source], "discovery" if params["request"] != "GetFeature" else "acquisition"
    )
    scope = "none"
    if params["request"] == "GetFeature":
        expr = params.get("CQL_FILTER", "")
        if source == LGA:
            require(expr.endswith(" ILIKE 'Mornington Peninsula'"), "municipal filter")
            scope = "municipality"
        else:
            require(expr.startswith("BBOX("), "spatial filter")
            scope = "bbox"
        if source == OVERLAY:
            codes = ",".join("'" + c + "'" for c in CFG["allowed_overlay_codes"])
            require(
                " AND " in expr and expr.endswith(" IN (" + codes + ")"),
                "overlay filter",
            )
            scope = "bbox and exact EMO1 through EMO7"
    base = SOURCES[source]["base_url"]
    require(base == "https://opendata.maps.vic.gov.au/geoserver/wfs", "host")
    timeout = httpx.Timeout(
        CFG["read_timeout_seconds"],
        connect=CFG["connect_timeout_seconds"],
    )
    with httpx.Client(
        transport=transport,
        timeout=timeout,
        trust_env=False,
        headers={
            "User-Agent": "PropertyExplained-PeninsulaStudy/1.0 (propertyexplained.com.au)"
        },
    ) as client:
        delay: float = 1
        for i in range(CFG["maximum_attempts"]):
            sleep(delay)
            item = {
                "source_id": source,
                "start": clock(),
                "end": clock(),
                "status": None,
                "content_type": "",
                "bytes": 0,
                "url": base + "?request=" + params["request"],
                "filter": scope,
                "method": "GET",
                "body": digest(b""),
                "layer": params.get("typeNames", source),
                "crs": params.get("srsName", ""),
                "offset": params.get("startIndex", 0),
                "count": params.get("count", 0),
                "file": None,
                "validation": "failed",
                "sha256": None,
            }
            requests.append(item)
            delay = 2**i
            try:
                res = client.get(base, params=params)
            except httpx.TimeoutException:
                continue
            finally:
                item["end"] = clock()
            item.update(
                status=res.status_code,
                content_type=res.headers.get("Content-Type", "").split(";")[0],
                bytes=len(res.content),
            )
            if res.status_code == 200:
                name = f"raw/{len(requests):07}.bin"
                (folder / name).write_bytes(res.content)
                item.update(
                    file=name, sha256=digest(res.content), validation="received"
                )
                return res.content
            require(
                res.status_code in {408, 429, 500, 502, 503, 504},
                "permanent error or redirect",
            )
            retry = res.headers.get("Retry-After", "0")
            delay = max(
                delay,
                int(retry)
                if retry.isdigit()
                else (
                    parsedate_to_datetime(retry) - datetime.fromisoformat(clock())
                ).total_seconds(),
            )
    raise Invalid("retry limit")
