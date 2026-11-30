from .contracts import StreetEditions


SUPERSEDE_KEYS = ("supersedes",)


def _in_scope(rule, permit_focus, day):
    return (
        rule["road"] == permit_focus["road"]
        and rule["direction"] == permit_focus["direction"]
        and rule["valid_from"] <= day < rule["valid_until"]
    )


def _usable(rule, permit_focus, visibility, day):
    return _in_scope(rule, permit_focus, day) and rule["scope"] in visibility


def _targets(rule):
    return set(rule.get("supersedes", ()))


def _corrects(newer, older):
    """更新是否触及旧条文：只认显式 supersedes；旧条文仅在重叠分钟上失效。"""

    return older["id"] in _targets(newer)


def _overlap(first, second):
    start = max(first["start"], second["start"])
    end = min(first["end"], second["end"])
    return (start, end) if start < end else None


def _clip(interval, cuts):
    """从区间里扣除更正段，返回剩余片段。"""

    pieces = [interval]
    for cut_start, cut_end in cuts:
        remainder = []
        for start, end in pieces:
            if cut_end <= start or cut_start >= end:
                remainder.append((start, end))
                continue
            if start < cut_start:
                remainder.append((start, cut_start))
            if cut_end < end:
                remainder.append((cut_end, end))
        pieces = remainder
    return pieces


def _merge(spans):
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged]


def _public_row(rule, start, end):
    row = {key: value for key, value in rule.items() if key not in SUPERSEDE_KEYS}
    row["start"], row["end"] = start, end
    return row


def calculate(request: StreetEditions) -> dict:
    permit_focus = request.permit_focus
    day = request.day
    visibility = request.visibility
    rules = request.rules

    for rule in rules:
        if not 0 <= rule["start"] < rule["end"] <= 1440 or rule["effect"] not in {"allow", "deny"}:
            raise ValueError("invalid signed street interval")
    for rule in rules:
        if rule["id"] in _targets(rule):
            raise ValueError("临停公告不能更正自身")

    in_scope = [rule for rule in rules if _in_scope(rule, permit_focus, day)]
    public = [rule for rule in in_scope if rule["scope"] in visibility]
    internal = [rule for rule in in_scope if rule["scope"] not in visibility]

    # 规则更新只涉及部分时段：仅显式 supersedes 指向的旧条文在重叠分钟上失效，
    # 未重叠的部分继续有效。公开条文之间的更正直接裁剪；涉及内部条文时不裁剪，
    # 否则边界本身会带出禁令的精确时段。
    cuts = {}
    shadowed = set()
    for newer in public:
        for older in public:
            if newer["id"] == older["id"] or not _corrects(newer, older):
                continue
            cuts.setdefault(older["id"], []).append(_overlap(older, newer))

    # 内部条文只在冲突处遮断公开条文：公开条文被内部更正显式取代，或公开允许被内部
    # 禁令覆盖，都整条转为受限覆盖，既不签发也不引用。受限覆盖始终以公开条文自身
    # 区间表示，不暴露内部条文的编号、原文与精确时段。
    restricted = []

    def shadow(rule):
        if rule["id"] not in shadowed:
            shadowed.add(rule["id"])
            restricted.append((rule["start"], rule["end"]))

    for rule in public:
        for hidden in internal:
            if rule["id"] in _targets(hidden):
                shadow(rule)
            elif (
                hidden["effect"] == "deny"
                and rule["effect"] == "allow"
                and _overlap(rule, hidden)
            ):
                shadow(rule)

    eligible = {}
    redacted = 0
    for rule in rules:
        usable = _usable(rule, permit_focus, visibility, day)
        if not usable:
            redacted += 1
            continue
        cuts_for_rule = cuts.get(rule["id"], ())
        for start, end in _clip((rule["start"], rule["end"]), cuts_for_rule):
            row = _public_row(rule, start, end)
            key = (rule["id"], start, end)
            if eligible.setdefault(key, row) != row:
                raise ValueError("conflicting citation ids")

    focus = {
        **permit_focus,
        "restricted_spans": [
            {"start": start, "end": end} for start, end in _merge(restricted)
        ],
    }
    return {
        "permit_focus": focus,
        "eligible_street_rules": [eligible[key] for key in sorted(eligible)],
        "redacted": redacted,
    }


def review(request: StreetEditions, output: dict) -> dict:
    if not (all(row["scope"] in request.visibility for row in output["eligible_street_rules"])):
        raise ValueError("street_editions" + " 结果无法与业务输入对账")
    result = {
        "permitted_source_rules": len(output["eligible_street_rules"]),
        "redacted_street_rule_rows": output["redacted"],
        "district_rule_types": len({row["effect"] for row in output["eligible_street_rules"]}),
        "restricted_spans": len(output["permit_focus"]["restricted_spans"]),
    }
    return result
