from .contracts import PermitResponse
from collections import Counter


RESOLVED = {"allow", "deny"}
RESTRICTED = "restricted"


def _overlaps(cell, span):
    return span["start"] < cell["to"] and cell["from"] < span["end"]


def _longest_run(intervals):
    """最长一段连续可停分钟数；中间隔断即重新计数。"""

    best = run = 0
    previous_end = None
    for start, end in sorted(intervals):
        if previous_end is not None and start == previous_end:
            run += end - start
        else:
            run = end - start
        previous_end = end
        best = max(best, run)
    return best


def calculate(request: PermitResponse) -> dict:
    permit_focus = request.permit_focus
    annotated_cells = request.annotated_cells
    redacted = request.redacted
    spans = [
        {"start": span["start"], "end": span["end"]}
        for span in permit_focus.get("restricted_spans", [])
    ]

    # 受限覆盖下的公开许可不得作为签发依据；整格遮断，避免按内部边界切出精确时段。
    # 公开条文已经禁止或本就未决的格保持原状，不借遮断泄露内部信息。
    matrix = []
    for cell in annotated_cells:
        if cell["state"] == "allow" and any(_overlaps(cell, span) for span in spans):
            matrix.append({**cell, "state": RESTRICTED, "evidence": []})
        else:
            matrix.append(dict(cell))

    counts = Counter(cell["state"] for cell in matrix)
    requested = permit_focus.get("continuous_minutes")
    requested = requested if isinstance(requested, int) and requested > 0 else None
    longest = _longest_run(
        (cell["from"], cell["to"]) for cell in matrix if cell["state"] == "allow"
    )

    if not permit_focus.get("road") or not permit_focus.get("direction") or not matrix:
        decision = "ASK_LOCATION_OR_TIME"
    elif counts["unknown"] or counts["conflict"] or counts[RESTRICTED]:
        # 未决或受限的格都阻止签发全时段许可说明。
        decision = "PENDING_STREET_AUTHORITY"
    elif requested is not None and longest < requested:
        # 零散可停分钟数之和不能凑数；没有满足要求的一整段连续窗口就不签发。
        decision = "INSUFFICIENT_CONTINUOUS_WINDOW"
    else:
        decision = "ISSUE_TIME_GRID"

    coverage = sum(
        cell["to"] - cell["from"] for cell in matrix if cell["state"] in RESOLVED
    )
    outcome = {
        "decision": decision,
        "road": permit_focus["road"],
        "direction": permit_focus["direction"],
        "matrix": matrix,
        "resolved_minutes": coverage,
        "states": dict(counts),
        "restricted": redacted,
        "continuous_minutes": requested,
        "longest_continuous_minutes": longest,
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
        "continuous_window_met": (
            output["continuous_minutes"] is None
            or output["longest_continuous_minutes"] >= output["continuous_minutes"]
        ),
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
        elif entry["state"] == RESTRICTED:
            # 受限时段的原文、编号与精确时段都不进入坐席话术，只转路政核实。
            pending.append(
                {"reason": RESTRICTED, "readout": "该段受限，请转路政核实后再答复司机"}
            )
        else:
            pending.append({**notice, "reason": entry["state"]})
    issued = outcome["decision"] == "ISSUE_TIME_GRID"
    return {
        "street": outcome["road"],
        "readout_by_interval": announcements,
        "send_to_road_authority": pending,
        "signed_minutes": outcome["resolved_minutes"] if issued else 0,
    }
