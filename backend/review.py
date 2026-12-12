"""Combine validated chart evidence with normalized ingredients and DDInter."""
from .interactions import lookup
from .ontology import formulary, resolve


def check_interactions(extraction, dates):
    proposal = extraction["proposed_medicine"]
    if proposal is None:
        return {"outcome": "no_proposal", "proposal_resolution": None, "findings": []}
    proposed = resolve(proposal["name"])
    if proposed["status"] != "resolved":
        return {"outcome": proposed["status"], "proposal_resolution": proposed, "findings": []}

    groups = {}
    findings = []
    for mention in extraction["medicines"]:
        resolution = resolve(mention["name"])
        evidence = {**mention, "entry_date": dates[mention["document_id"]]}
        if resolution["status"] != "resolved":
            findings.append({"outcome": resolution["status"], "medicine": resolution,
                             "evidence": [evidence], "interaction": None})
        else:
            groups.setdefault(resolution["rxcui"], []).append(evidence)

    ingredient_names = {rxcui: name for name, rxcui in formulary().items()}
    for rxcui, evidence in groups.items():
        latest_date = max(item["entry_date"] for item in evidence)
        statuses = {item["status"] for item in evidence if item["entry_date"] == latest_date}
        current_use = statuses.pop() if len(statuses) == 1 else "unknown"
        record = lookup(proposed["rxcui"], rxcui)
        if record["status"] == "match":
            outcome = {"taking": "conflict", "stopped": "stopped",
                       "unknown": "needs_confirmation"}[current_use]
        elif record["status"] == "no_recorded_pair":
            outcome = "no_major_alert"
        else:
            outcome = "outside_coverage"
        findings.append({"outcome": outcome, "medicine": {"status": "resolved", "rxcui": rxcui},
                         "ingredient_name": ingredient_names.get(rxcui),
                         "current_use": current_use, "evidence": evidence, "interaction": record})

    outcomes = {item["outcome"] for item in findings}
    priority = ("conflict", "needs_confirmation", "ambiguous", "unsupported",
                "outside_coverage", "no_major_alert", "stopped")
    overall = next((value for value in priority if value in outcomes), "no_existing_medicines")
    return {"outcome": overall, "proposal_resolution": proposed, "findings": findings}
