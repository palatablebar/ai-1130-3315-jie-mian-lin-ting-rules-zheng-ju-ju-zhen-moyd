from .contracts import KerbContext
import re
import unicodedata as ud


CONTINUOUS_MINUTES = re.compile(
    r"连续(?:临时停车|临时停|停车|停)?\s*(\d{1,4})\s*分钟?"
    r"|(?:至少|最少|需要|需|要|想)\s*(?:连续)?\s*停(?:车)?\s*(\d{1,4})\s*分钟"
    r"|(\d{1,4})\s*分钟\s*连续"
)


def continuous_minutes(text: str) -> int | None:
    """读出来电人要求的连续停放分钟数；没有明确时长则返回 None。"""

    for match in CONTINUOUS_MINUTES.finditer(text):
        value = next(group for group in match.groups() if group is not None)
        minutes = int(value)
        if 0 < minutes <= 1440:
            return minutes
    return None


def calculate(request: KerbContext) -> dict:
    dialogue = request.dialogue
    roads = request.roads
    road = None
    direction = None
    question = ""
    requested = None
    for row in dialogue:
        if row["role"] != "caller":
            continue
        question = ud.normalize("NFKC", row["text"]).strip()
        street = [entry for entry in set(roads) if entry in question]
        if street:
            if len(street) != 1 or street[0] != road:
                direction = None
            road = street[0] if len(street) == 1 else None
        sides = [
            symbol
            for phrase, symbol in [("东向", "E"), ("西向", "W"), ("北向", "N"), ("南向", "S")]
            if phrase in question
        ]
        if sides:
            direction = sides[0] if len(sides) == 1 else None
        mentioned = continuous_minutes(question)
        if mentioned is not None:
            requested = mentioned
    points = []
    for time in re.finditer(r"(?<!\d)(\d\d?):(\d\d)(?!\d)", question):
        h, m = map(int, time.groups())
        if h < 24 and m < 60:
            points.append({"minute": h * 60 + m, "span": list(time.span())})
    return {
        "permit_focus": {
            "road": road,
            "direction": direction,
            "bounds": points,
            "continuous_minutes": requested,
        }
    }


def review(request: KerbContext, output: dict) -> dict:
    if not (all(0 <= row["minute"] < 1440 for row in output["permit_focus"]["bounds"])):
        raise ValueError("kerb_context" + " 结果无法与业务输入对账")
    result = {
        "caller_lines": sum(row["role"] == "caller" for row in request.dialogue),
        "resolved_street_direction": output["permit_focus"]["direction"] is not None,
        "parseable_minutes": len(output["permit_focus"]["bounds"]),
    }
    bounds = output["permit_focus"]["bounds"]
    if len(bounds) == 2:
        duration = bounds[1]["minute"] - bounds[0]["minute"]
        result["requested_interval_minutes"] = duration if duration > 0 else None
    else:
        result["requested_interval_minutes"] = None
    result["requested_continuous_minutes"] = output["permit_focus"]["continuous_minutes"]
    result["needs_clock_clarification"] = result["requested_interval_minutes"] is None
    return result
