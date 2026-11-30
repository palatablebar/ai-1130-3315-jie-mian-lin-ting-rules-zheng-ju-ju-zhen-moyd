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


POLICY = "各格只标注完全覆盖的可信条款，多个效力类型并存时标记冲突。"
STAGE = "restriction_lookup"


ReviewCellsRow = TypedDict(
    "ReviewCellsRow",
    {
        "from": StrictInt,
        "to": StrictInt,
    },
)


class EligibleStreetRulesRow(TypedDict):
    direction: StrictStr
    effect: StrictStr
    end: StrictInt
    id: StrictStr
    road: StrictStr
    rule_text: StrictStr
    scope: StrictStr
    start: StrictInt
    valid_from: StrictInt
    valid_until: StrictInt


class RestrictionLookup(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    review_cells: list[ReviewCellsRow]
    eligible_street_rules: list[EligibleStreetRulesRow]
    trusted_ids: list[StrictStr]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(cell["from"] >= cell["to"] for cell in self.review_cells):
            raise ValueError("查证格结束时间须晚于开始")
        if any(not key.strip() for key in self.trusted_ids):
            raise ValueError("法规可信名单须包含公告号")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> RestrictionLookup:
    try:
        return RestrictionLookup.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = RestrictionLookup.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
