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


POLICY = "仅索引问题道路、方向、当前日和通话可公开使用的规则。"
STAGE = "street_editions"


class RulesRow(TypedDict):
    direction: StrictStr
    effect: StrictStr
    end: StrictInt
    id: StrictStr
    road: StrictStr
    rule_text: StrictStr
    scope: StrictStr
    start: StrictInt
    supersedes: NotRequired[list[StrictStr]]
    valid_from: StrictInt
    valid_until: StrictInt


class StreetEditions(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    permit_focus: dict[str, JsonValue]
    day: StrictInt
    visibility: list[StrictStr]
    rules: list[RulesRow]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(rule["valid_until"] <= rule["valid_from"] for rule in self.rules):
            raise ValueError("临停公告的发布有效期无效")
        if self.day < 0:
            raise ValueError("来电日早于公告档案起点")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> StreetEditions:
    try:
        return StreetEditions.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = StreetEditions.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
