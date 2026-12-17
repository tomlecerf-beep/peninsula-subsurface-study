import json
import re

from .config import digest, encode
from .errors import require


def snapshot(requests):
    pages: dict[str, list[str]] = {}
    for r in requests:
        if r["sha256"]:
            pages.setdefault(r["source_id"], []).append(r["sha256"])
    return digest(encode(pages))


def replay(folder):
    meta = json.loads((folder / "provenance.json").read_bytes())
    require(snapshot(meta["requests"]) == meta["snapshot"], "snapshot mismatch")
    for r in meta["requests"]:
        if r["file"]:
            require(re.fullmatch("raw/\\d{7}\\.bin", r["file"]), "unsafe page")
            path = folder / r["file"]
            require(
                not path.is_symlink()
                and path.resolve().is_relative_to(folder.resolve())
                and (digest(path.read_bytes()) == r["sha256"]),
                "tampered replay",
            )
    return meta
