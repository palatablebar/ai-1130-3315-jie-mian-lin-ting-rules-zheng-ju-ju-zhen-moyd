from copy import deepcopy

import pytest
from curb_rag.restriction_lookup.service import execute, inspect, schema
from curb_rag.restriction_lookup.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "review_cells": [{"from": 500, "to": 540}, {"from": 540, "to": 600}, {"from": 600, "to": 610}],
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
    "trusted_ids": ["C-18", "C-21", "C-22"],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_restriction_lookup_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "annotated_cells.1.state") == "deny"
    assert value_at(payload, "annotated_cells.1.evidence.0.id") == "C-21"


def test_no_trusted_evidence_never_means_free_parking(inputs):
    amendment = {"trusted_ids": []}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "annotated_cells.0.state") == "unknown"
    assert value_at(payload, "annotated_cells.0.evidence") == []


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "restriction_lookup"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["review_cells"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "review_cells"
    assert "review_cells" in schema()["required"]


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
