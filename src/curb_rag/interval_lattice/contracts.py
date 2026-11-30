from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "按通话范围、固定分格和法规端点分割，确保每格条件不变。"
STAGE = "interval_lattice"


class EligibleStreetRulesRow(TypedDict):
    direction: NotRequired[StrictStr]
    effect: NotRequired[StrictStr]
    end: StrictInt
    id: NotRequired[StrictStr]
    road: NotRequired[StrictStr]
    rule_text: NotRequired[StrictStr]
    scope: NotRequired[StrictStr]
    start: StrictInt
    valid_from: NotRequired[StrictInt]
    valid_until: NotRequired[StrictInt]


class IntervalLattice(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    permit_focus: dict[str, JsonValue]
    eligible_street_rules: list[EligibleStreetRulesRow]
    grid_step: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not 0 <= entry["minute"] < 1440 for entry in self.permit_focus["bounds"]):
            raise ValueError("临停时段超出当天范围")
        if len(self.eligible_street_rules) > 4_000:
            raise ValueError("请缩小过大的街面法规范围")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> IntervalLattice:
    try:
        return IntervalLattice.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = IntervalLattice.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
