import time
from datetime import datetime
from email.utils import parsedate_to_datetime

import httpx

from .config import CFG, LGA, OVERLAY, SOURCES, digest
from .errors import Invalid, require
from .licensing import approve


def retry_after(value, now):
    """Treat malformed hints as absent. A long embargo must never be retried early."""
    try:
        return (
            int(value)
            if value.isdigit()
            else (
                parsedate_to_datetime(value) - datetime.fromisoformat(now)
            ).total_seconds()
        )
    except (ValueError, TypeError, OverflowError):
        return 0


def fetch(
    source,
    params,
    folder,
    requests,
    clock,
    transport=None,
    sleep=time.sleep,
    *,
    attempts=None,
):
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
    if attempts is None:
        attempts = []
    with httpx.Client(
        transport=transport,
        trust_env=False,
        headers={
            "User-Agent": "PropertyExplained-PeninsulaStudy/1.0 (propertyexplained.com.au)"
        },
    ) as client:
        delay: float = CFG["request_interval_seconds"]
        for i in range(CFG["maximum_attempts"]):
            # Grow the inactivity budget gradually, without changing the attempt cap.
            timeout = httpx.Timeout(
                CFG["read_timeout_seconds"] + 30 * i,
                connect=CFG["connect_timeout_seconds"] + 5 * i,
            )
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
            diagnostic = {
                "attempt": i + 1,
                "started_utc": item["start"],
                "wait_seconds": delay,
                "connect_timeout_seconds": timeout.connect,
                "read_timeout_seconds": timeout.read,
                "status": None,
                "outcome": "transport_error",
            }
            attempts.append(diagnostic)
            delay = 2 ** (i + 1)
            try:
                res = client.get(base, params=params, timeout=timeout)
            except httpx.TimeoutException as error:
                diagnostic["outcome"] = {
                    httpx.ConnectTimeout: "connect_timeout",
                    httpx.ReadTimeout: "read_timeout",
                    httpx.WriteTimeout: "write_timeout",
                    httpx.PoolTimeout: "pool_timeout",
                }.get(type(error), "timeout")
                continue
            except (httpx.NetworkError, httpx.RemoteProtocolError):
                diagnostic["outcome"] = "network_error"
                continue
            finally:
                diagnostic["ended_utc"] = item["end"] = clock()
            diagnostic.update(
                status=res.status_code,
                outcome="received" if res.status_code == 200 else "http_error",
            )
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
            retry = retry_after(
                res.headers.get("Retry-After", "0").strip(), item["end"]
            )
            require(retry <= 300, "Retry-After exceeds five-minute wait budget")
            delay = max(delay, retry)
    raise Invalid("retry limit")
