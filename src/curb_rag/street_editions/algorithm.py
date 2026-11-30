from .contracts import StreetEditions


def calculate(request: StreetEditions) -> dict:
    permit_focus = request.permit_focus
    day = request.day
    visibility = request.visibility
    rules = request.rules
    current = {}
    redacted = 0
    for rule in rules:
        if not 0 <= rule["start"] < rule["end"] <= 1440 or rule["effect"] not in {"allow", "deny"}:
            raise ValueError("invalid signed street interval")
        visible = (
            rule["road"] == permit_focus["road"]
            and rule["direction"] == permit_focus["direction"]
            and rule["valid_from"] <= day < rule["valid_until"]
            and rule["scope"] in visibility
        )
        if not visible:
            redacted += 1
            continue
        if current.setdefault(rule["id"], rule) != rule:
            raise ValueError("conflicting citation ids")
    return {
        "eligible_street_rules": [current[key] for key in sorted(current)],
        "redacted": redacted,
    }


def review(request: StreetEditions, output: dict) -> dict:
    if not (all(row["scope"] in request.visibility for row in output["eligible_street_rules"])):
        raise ValueError("street_editions" + " 结果无法与业务输入对账")
    result = {
        "permitted_source_rules": len(output["eligible_street_rules"]),
        "redacted_street_rule_rows": output["redacted"],
        "district_rule_types": len({row["effect"] for row in output["eligible_street_rules"]}),
    }
    return result
