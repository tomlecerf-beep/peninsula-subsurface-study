"""Offline production mapping checks shared with the live preflight."""

from .config import BORES, CFG, CORE, GEO, LGA, LOCAL, OVERLAY, load


def blockers(mappings):
    issues = []
    pending = [
        key
        for key in CORE
        if not (
            mappings[key]["verified"]
            and mappings[key]["unique_sort_verified"]
            and mappings[key]["crs"] == CFG["analysis_crs"]
        )
    ]
    if pending:
        issues.append("review all five mappings, pending " + ", ".join(pending))
    for key, needed in zip(
        CORE, ("id scheme code", "bore", "bore", "id name", "id name")
    ):
        if not set(("geometry " + needed).split()) <= mappings[key]["fields"].keys():
            issues.append("incomplete mapping for " + key)
    bores, geo = mappings[BORES], mappings[GEO]
    namespace = bores["identifier_namespace"]
    if not (
        namespace
        and namespace.strip()
        and namespace == geo["identifier_namespace"]
        and all(source["reviews"]["siteid"] for source in (bores, geo))
    ):
        issues.append("unverified join, review both siteid definitions and namespace")
    identity = bores["complete_response_review"]
    if not identity:
        issues.append("review BORES response identity")
    elif any(identity.get(k) != v for k, v in bores["verification_evidence"].items()):
        issues.append(
            "BORES review does not match the recorded verification run and ZIP digest"
        )
    pfi = mappings[OVERLAY]["pfi_verification"]
    if not pfi or any(pfi[k] == v for k, v in bores["verification_evidence"].items()):
        issues.append("verify Planning PFI ordering and record the run and ZIP digest")
    if not geo["supply_review"]:
        issues.append("resolve BORESG coal and groundwater supply conditions")
    for key in (OVERLAY, LGA, LOCAL):
        if not mappings[key]["polygon_review"]:
            issues.append("review polygon identity for " + key)
    if not (
        mappings[OVERLAY]["scheme_value"] == "EMO"
        and mappings[OVERLAY]["scheme_review"]
    ):
        issues.append("review the planning scheme code")
    return issues


def status():
    issues = blockers(load("field_mappings"))
    return (
        "Spatial coverage blocked\n- " + "\n- ".join(issues)
        if issues
        else "Spatial mapping checks passed. Owner dispatch only."
    )
