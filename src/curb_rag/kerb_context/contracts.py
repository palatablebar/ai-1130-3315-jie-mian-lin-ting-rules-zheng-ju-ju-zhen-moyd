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


POLICY = "末轮取指定时间段，延续来电人给出的最近道路和方向，坐席文本不覆盖道路事实。"
STAGE = "kerb_context"


class DialogueRow(TypedDict):
    role: StrictStr
    text: StrictStr


class KerbContext(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    dialogue: list[DialogueRow]
    roads: list[StrictStr]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if len(self.dialogue) > 80:
            raise ValueError("只支持最近80条来电对话")
        if any(not road.strip() for road in self.roads):
            raise ValueError("街名词表不能含空行")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> KerbContext:
    try:
        return KerbContext.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = KerbContext.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
