from .contracts import RestrictionLookup


def calculate(request: RestrictionLookup) -> dict:
    review_cells = request.review_cells
    eligible_street_rules = request.eligible_street_rules
    trusted_ids = request.trusted_ids
    trusted = set(trusted_ids)
    annotated = []
    for cell in review_cells:
        matches = {}
        for rule in eligible_street_rules:
            if rule["id"] in trusted and rule["start"] <= cell["from"] < cell["to"] <= rule["end"]:
                matches[rule["id"]] = {
                    "id": rule["id"],
                    "text": rule["rule_text"],
                    "effect": rule["effect"],
                }
        evidence = [matches[key] for key in sorted(matches)]
        effects = {row["effect"] for row in evidence}
        state = next(iter(effects)) if len(effects) == 1 else "conflict" if effects else "unknown"
        annotated.append({**cell, "state": state, "evidence": evidence})
    waiting_intervals = []
    for row in annotated:
        if row["state"] in {"unknown", "conflict"}:
            waiting_intervals.append(
                {
                    "starts_at": row["from"],
                    "until": row["to"],
                    "minutes": row["to"] - row["from"],
                    "needs": row["state"],
                }
            )
    return {"annotated_cells": annotated, "awaiting_street_review": waiting_intervals}


def review(request: RestrictionLookup, output: dict) -> dict:
    if not (
        all(
            entry["id"] in request.trusted_ids
            for row in output["annotated_cells"]
            for entry in row["evidence"]
        )
    ):
        raise ValueError("restriction_lookup" + " 结果无法与业务输入对账")
    result = {
        "trusted_references": sum(len(row["evidence"]) for row in output["annotated_cells"]),
        "unresolved_cells": sum(
            row["state"] in {"unknown", "conflict"} for row in output["annotated_cells"]
        ),
        "allowed_cells": sum(row["state"] == "allow" for row in output["annotated_cells"]),
    }
    return result
