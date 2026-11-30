from copy import deepcopy

import pytest
from curb_rag.permit_response.service import execute, inspect, schema
from curb_rag.permit_response.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "permit_focus": {
        "road": "桂园路",
        "direction": "E",
        "bounds": [{"minute": 500, "span": [0, 5]}, {"minute": 610, "span": [8, 13]}],
    },
    "annotated_cells": [
        {
            "from": 500,
            "to": 540,
            "state": "allow",
            "evidence": [
                {"id": "C-18", "text": "桂园路东向 08:00–09:00 临停允许。", "effect": "allow"}
            ],
        },
        {
            "from": 540,
            "to": 600,
            "state": "deny",
            "evidence": [
                {"id": "C-21", "text": "桂园路东向 09:00–10:00 禁止临时停车。", "effect": "deny"}
            ],
        },
        {
            "from": 600,
            "to": 610,
            "state": "allow",
            "evidence": [
                {"id": "C-22", "text": "桂园路东向 10:00–11:00 临停允许。", "effect": "allow"}
            ],
        },
    ],
    "redacted": 1,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_permit_response_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "decision") == "ISSUE_TIME_GRID"
    assert value_at(payload, "resolved_minutes") == 110
    assert value_at(payload, "states") == {"allow": 2, "deny": 1}


def test_unclear_time_pieces_cannot_be_filled_from_an_adjacent_rule(inputs):
    amendment = {
        "annotated_cells": [
            {"from": 500, "to": 540, "state": "allow", "evidence": []},
            {"from": 540, "to": 550, "state": "unknown", "evidence": []},
        ]
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "PENDING_STREET_AUTHORITY"
    assert value_at(payload, "resolved_minutes") == 40


def test_hiding_another_interval_does_not_change_proven_citations(inputs):
    amendment = {"redacted": 12}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "ISSUE_TIME_GRID"
    assert value_at(payload, "resolved_minutes") == 110
    assert value_at(payload, "restricted") == 12


def test_restricted_overlap_withdraws_an_allow_without_exposing_the_ban(inputs):
    inputs["permit_focus"]["restricted_spans"] = [{"start": 480, "end": 540}]
    payload = execute(inputs)
    assert value_at(payload, "decision") == "PENDING_STREET_AUTHORITY"
    assert value_at(payload, "matrix.0.state") == "restricted"
    assert value_at(payload, "matrix.0.evidence") == []
    assert value_at(payload, "handoff.signed_minutes") == 0
    restricted_note = payload["handoff"]["send_to_road_authority"][0]
    assert restricted_note["reason"] == "restricted"
    assert "from_local" not in restricted_note and "to_local" not in restricted_note
    assert "480" not in str(restricted_note) and "08:00" not in str(restricted_note)


def test_scattered_minutes_do_not_satisfy_a_continuous_request(inputs):
    inputs["permit_focus"]["continuous_minutes"] = 50
    payload = execute(inputs)
    assert value_at(payload, "longest_continuous_minutes") == 40
    assert value_at(payload, "decision") == "INSUFFICIENT_CONTINUOUS_WINDOW"
    assert value_at(payload, "handoff.signed_minutes") == 0


def test_a_continuous_request_that_fits_is_issued(inputs):
    inputs["permit_focus"]["continuous_minutes"] = 30
    payload = execute(inputs)
    assert value_at(payload, "longest_continuous_minutes") == 40
    assert value_at(payload, "decision") == "ISSUE_TIME_GRID"
    assert value_at(payload, "handoff.signed_minutes") == 110


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "permit_response"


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
