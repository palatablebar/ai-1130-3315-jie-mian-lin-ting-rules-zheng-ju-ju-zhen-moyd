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


POLICY = "汇总已有证据并保留未知区间。任何未决格都阻止签发全时段许可说明。"
STAGE = "permit_response"


AnnotatedCellsRow = TypedDict(
    "AnnotatedCellsRow",
    {
        "evidence": list[JsonValue],
        "from": StrictInt,
        "state": StrictStr,
        "to": StrictInt,
    },
)


class PermitResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    permit_focus: dict[str, JsonValue]
    annotated_cells: list[AnnotatedCellsRow]
    redacted: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.redacted < 0:
            raise ValueError("授权裁剪计数不得为负")
        if any(
            cell["state"] not in {"allow", "deny", "unknown", "conflict"}
            for cell in self.annotated_cells
        ):
            raise ValueError("查证矩阵含未定义的许可状态")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> PermitResponse:
    try:
        return PermitResponse.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = PermitResponse.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
