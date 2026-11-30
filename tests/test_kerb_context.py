from copy import deepcopy

import pytest
from curb_rag.kerb_context.service import execute, inspect, schema
from curb_rag.kerb_context.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "dialogue": [
        {"role": "caller", "text": "我在桂园路 东向"},
        {"role": "official", "text": "请问哪个时间"},
        {"role": "caller", "text": "08:20 到 10:10 可停吗"},
    ],
    "roads": ["桂园路", "风荷街"],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_kerb_context_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "permit_focus.road") == "桂园路"
    assert value_at(payload, "permit_focus.direction") == "E"
    assert value_at(payload, "permit_focus.bounds.1.minute") == 610


def test_response_does_not_steal_the_caller_context(inputs):
    amendment = {
        "dialogue": [
            {"role": "caller", "text": "桂园路 东向"},
            {"role": "official", "text": "风荷街"},
            {"role": "caller", "text": "０８:００ 到 ０９:００"},
        ]
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "permit_focus.road") == "桂园路"
    assert value_at(payload, "permit_focus.bounds.0.span") == [0, 5]


@pytest.mark.parametrize(
    "utterance,minutes",
    [
        ("08:20 到 10:10，我想连续停 50 分钟", 50),
        ("连续停车45分钟可以吗", 45),
        ("至少要停 30 分钟", 30),
        ("08:20 到 10:10 可停吗", None),
    ],
)
def test_caller_continuous_minutes_are_read_from_the_dialogue(inputs, utterance, minutes):
    inputs["dialogue"] = inputs["dialogue"][:2] + [{"role": "caller", "text": utterance}]
    payload = execute(inputs)
    assert value_at(payload, "permit_focus.continuous_minutes") == minutes


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "kerb_context"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["dialogue"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "dialogue"
    assert "dialogue" in schema()["required"]


def test_stage_observations_are_present_and_stable(inputs):
    stage_record = inspect(inputs)
    assert stage_record["observations"]
    assert stage_record["observations"] == inspect(inputs)["observations"]


def test_stage_never_mutates_the_request(inputs):
    pristine = deepcopy(inputs)
    first = execute(inputs)
    second = execute(inputs)
    assert inputs == pristine
    assert first == second
    assert first is not second
