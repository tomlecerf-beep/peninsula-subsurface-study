from .config import CORE, SOURCES, load
from .errors import require


def approve(ids, purpose, parents=None, trail=()):
    policy = load("source_policy")
    for key in ids:
        require(key not in trail, "lineage cycle")
        if parents and key in parents:
            require(key not in SOURCES and parents[key], "invalid derivative")
            approve(parents[key], purpose, parents, (*trail, key))
        else:
            require(
                key in CORE
                and policy[key][purpose + "_allowed"]
                and (
                    policy[key]["approved_licence"]
                    == SOURCES[key]["license"]
                    == "CC BY 4.0"
                ),
                "unapproved source",
            )
