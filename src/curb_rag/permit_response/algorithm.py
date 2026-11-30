from .contracts import PermitResponse
from collections import Counter


def calculate(request: PermitResponse) -> dict:
    permit_focus = request.permit_focus
    annotated_cells = request.annotated_cells
    redacted = request.redacted
    counts = Counter(cell["state"] for cell in annotated_cells)
    if not permit_focus["road"] or not permit_focus["direction"] or not annotated_cells:
        decision = "ASK_LOCATION_OR_TIME"
    elif counts["unknown"] or counts["conflict"]:
        decision = "PENDING_STREET_AUTHORITY"
    else:
        decision = "ISSUE_TIME_GRID"
    coverage = sum(
        cell["to"] - cell["from"] for cell in annotated_cells if cell["state"] in {"allow", "deny"}
    )
    outcome = {
        "decision": decision,
        "road": permit_focus["road"],
        "direction": permit_focus["direction"],
        "matrix": annotated_cells,
        "resolved_minutes": coverage,
        "states": dict(counts),
        "restricted": redacted,
    }
    outcome["handoff"] = handoff(request, outcome)
    return outcome


def review(request: PermitResponse, output: dict) -> dict:
    if not (sum(output["states"].values()) == len(output["matrix"])):
        raise ValueError("permit_response" + " 结果无法与业务输入对账")
    result = {
        "verifiable_minutes": output["resolved_minutes"],
        "covered_source_rules": len(
            {entry["id"] for row in output["matrix"] for entry in row["evidence"]}
        ),
        "rule_grid_total": sum(output["states"].values()),
    }
    return result


def handoff(request: PermitResponse, outcome: dict) -> dict:
    """将临停矩阵变成接线员可逐段读出的时间解释，未决格只转派不作许可承诺。"""

    def civil_clock(minute):
        return "%02d:%02d" % divmod(minute, 60)

    announcements = []
    pending = []
    for entry in outcome["matrix"]:
        start, end = civil_clock(entry["from"]), civil_clock(entry["to"])
        ids = [item["id"] for item in entry["evidence"]]
        notice = {"from_local": start, "to_local": end, "references": ids}
        if entry["state"] == "allow":
            announcements.append({**notice, "readout": "该时段可临时停车"})
        elif entry["state"] == "deny":
            announcements.append({**notice, "readout": "该时段禁止临时停车"})
        else:
            pending.append({**notice, "reason": entry["state"]})
    return {
        "street": outcome["road"],
        "readout_by_interval": announcements,
        "send_to_road_authority": pending,
        "signed_minutes": outcome["resolved_minutes"],
    }
