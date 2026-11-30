from copy import deepcopy

import pytest
from curb_rag.interval_lattice.service import execute, inspect, schema
from curb_rag.interval_lattice.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "permit_focus": {
        "road": "桂园路",
        "direction": "E",
        "bounds": [{"minute": 500, "span": [0, 5]}, {"minute": 610, "span": [8, 13]}],
    },
    "eligible_street_rules": [
        {
            "direction": "E",
            "effect": "allow",
            "end": 540,
            "id": "C-18",
            "road": "桂园路",
            "rule_text": "桂园路东向 08:00–09:00 临停允许。",
            "scope": "public",
            "start": 480,
            "valid_from": 40,
            "valid_until": 60,
        },
        {
            "direction": "E",
            "effect": "deny",
            "end": 600,
            "id": "C-21",
            "road": "桂园路",
            "rule_text": "桂园路东向 09:00–10:00 禁止临时停车。",
            "scope": "public",
            "start": 540,
            "valid_from": 40,
            "valid_until": 60,
        },
        {
            "direction": "E",
            "effect": "allow",
            "end": 660,
            "id": "C-22",
            "road": "桂园路",
            "rule_text": "桂园路东向 10:00–11:00 临停允许。",
            "scope": "public",
            "start": 600,
            "valid_from": 40,
            "valid_until": 60,
        },
    ],
    "grid_step": 60,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_interval_lattice_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "review_cells") == [
        {"from": 500, "to": 540},
        {"from": 540, "to": 600},
        {"from": 600, "to": 610},
    ]


def test_mid_hour_regulation_boundary_splits_a_fixed_grid(inputs):
    amendment = {"eligible_street_rules": [{"start": 515, "end": 540}]}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "review_cells.0.to") == 515
    assert value_at(payload, "review_cells.1.from") == 515


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "interval_lattice"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["permit_focus"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "permit_focus"
    assert "permit_focus" in schema()["required"]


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
