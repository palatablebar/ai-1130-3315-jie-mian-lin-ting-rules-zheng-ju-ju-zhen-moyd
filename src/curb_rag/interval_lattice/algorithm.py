from .contracts import IntervalLattice


def calculate(request: IntervalLattice) -> dict:
    permit_focus = request.permit_focus
    eligible_street_rules = request.eligible_street_rules
    grid_step = request.grid_step
    if not 1 <= grid_step <= 1440:
        raise ValueError("invalid review grid")
    bounds = permit_focus["bounds"]
    if len(bounds) != 2 or bounds[0]["minute"] >= bounds[1]["minute"]:
        return {"review_cells": []}
    start, end = (point["minute"] for point in bounds)
    ends = {start, end}
    ends.update(range(((start // grid_step) + 1) * grid_step, end, grid_step))
    for rule in eligible_street_rules:
        ends.update(point for point in (rule["start"], rule["end"]) if start < point < end)
    ordered = sorted(ends)
    return {"review_cells": [{"from": a, "to": b} for a, b in zip(ordered, ordered[1:])]}


def review(request: IntervalLattice, output: dict) -> dict:
    if not (
        all(
            a["to"] == b["from"] for a, b in zip(output["review_cells"], output["review_cells"][1:])
        )
    ):
        raise ValueError("interval_lattice" + " 结果无法与业务输入对账")
    result = {
        "segmented_parking_cells": len(output["review_cells"]),
        "widest_cell": max((row["to"] - row["from"] for row in output["review_cells"]), default=0),
        "total_requested_minutes": sum(row["to"] - row["from"] for row in output["review_cells"]),
    }
    return result
