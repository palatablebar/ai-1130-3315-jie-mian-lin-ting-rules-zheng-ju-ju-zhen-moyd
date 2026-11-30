from types import MappingProxyType

from .kerb_context import service as kerb_context
from .street_editions import service as street_editions
from .interval_lattice import service as interval_lattice
from .restriction_lookup import service as restriction_lookup
from .permit_response import service as permit_response
from .documents import read_scenario
from .receipt import seal


STAGES = MappingProxyType(
    {
        "kerb_context": kerb_context,
        "street_editions": street_editions,
        "interval_lattice": interval_lattice,
        "restriction_lookup": restriction_lookup,
        "permit_response": permit_response,
    }
)
CASE_FIELDS = frozenset(
    ["day", "dialogue", "grid_step", "roads", "rules", "trusted_ids", "visibility"]
)


class WorkflowError(ValueError):
    def __init__(self, code: str, stage: str | None = None, fields: list | None = None):
        self.code = code
        self.stage = stage
        self.fields = fields or []
        super().__init__(code)

    def as_dict(self) -> dict:
        return {"code": self.code, "stage": self.stage, "fields": self.fields}


def known_fields() -> list[str]:
    return sorted(CASE_FIELDS)


def check_envelope(values: dict) -> None:
    issues = [
        {"field": field, "kind": "missing" if field in CASE_FIELDS else "unexpected"}
        for field in sorted(CASE_FIELDS ^ values.keys())
    ]
    if issues:
        raise WorkflowError("INVALID_DOCUMENT", fields=issues)


def run(values: dict, *, stop_at: str | None = None) -> dict:
    check_envelope(values)
    if stop_at is not None and stop_at not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", stop_at)
    current, trail = dict(values), []
    for stage in STAGES:
        step = probe(stage, current)
        trail.append(step)
        current.update(step["data"])
        if stage == stop_at:
            break
    return seal(values, trail, trail[-1]["data"], completed=stage == "permit_response")


def probe(name: str, values: dict | None) -> dict:
    module = STAGES.get(name)
    if module is None:
        raise WorkflowError("UNKNOWN_STAGE", name)
    if values is None:
        base = read_scenario("regular")
        for upstream in tuple(STAGES)[: tuple(STAGES).index(name)]:
            base.update(STAGES[upstream].execute(base))
        values = base
    try:
        return module.inspect(values)
    except ValueError as error:
        raise WorkflowError("STAGE_INPUT_REJECTED", name, getattr(error, "fields", [])) from error
