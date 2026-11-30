from copy import deepcopy

import pytest
from curb_rag.street_editions.service import execute, inspect, schema
from curb_rag.street_editions.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "permit_focus": {
        "road": "桂园路",
        "direction": "E",
        "bounds": [{"minute": 500, "span": [0, 5]}, {"minute": 610, "span": [8, 13]}],
    },
    "day": 45,
    "visibility": ["public"],
    "rules": [
        {
            "id": "C-18",
            "road": "桂园路",
            "direction": "E",
            "valid_from": 40,
            "valid_until": 60,
            "start": 480,
            "end": 540,
            "effect": "allow",
            "scope": "public",
            "rule_text": "桂园路东向 08:00–09:00 临停允许。",
        },
        {
            "id": "C-21",
            "road": "桂园路",
            "direction": "E",
            "valid_from": 40,
            "valid_until": 60,
            "start": 540,
            "end": 600,
            "effect": "deny",
            "scope": "public",
            "rule_text": "桂园路东向 09:00–10:00 禁止临时停车。",
        },
        {
            "id": "C-22",
            "road": "桂园路",
            "direction": "E",
            "valid_from": 40,
            "valid_until": 60,
            "start": 600,
            "end": 660,
            "effect": "allow",
            "scope": "public",
            "rule_text": "桂园路东向 10:00–11:00 临停允许。",
        },
        {
            "id": "C-99",
            "road": "桂园路",
            "direction": "E",
            "valid_from": 40,
            "valid_until": 60,
            "start": 540,
            "end": 630,
            "effect": "allow",
            "scope": "internal",
            "rule_text": "内部校验版本，无公开引用。",
        },
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_street_editions_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "eligible_street_rules.1.id") == "C-21"
    assert value_at(payload, "redacted") == 1


def test_hidden_text_is_never_in_the_retrieval_corpus(inputs):
    amendment = {"visibility": []}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "eligible_street_rules") == []
    assert value_at(payload, "redacted") == 4


def test_partial_correction_only_invalidates_the_overlapping_minutes(inputs):
    inputs["rules"].append(
        {
            "id": "C-30",
            "road": "桂园路",
            "direction": "E",
            "valid_from": 45,
            "valid_until": 60,
            "start": 555,
            "end": 585,
            "effect": "allow",
            "scope": "public",
            "rule_text": "桂园路东向 09:15–09:45 更正为临停允许。",
            "supersedes": ["C-21"],
        }
    )
    payload = execute(inputs)
    old_rule = [row for row in payload["eligible_street_rules"] if row["id"] == "C-21"]
    assert [(row["start"], row["end"], row["effect"]) for row in old_rule] == [
        (540, 555, "deny"),
        (585, 600, "deny"),
    ]
    assert value_at(payload, "permit_focus.restricted_spans") == []


def test_hidden_deny_that_overlaps_a_public_allow_shadows_without_leaking(inputs):
    inputs["rules"][3] = {
        "id": "C-99",
        "road": "桂园路",
        "direction": "E",
        "valid_from": 40,
        "valid_until": 60,
        "start": 480,
        "end": 510,
        "effect": "deny",
        "scope": "internal",
        "rule_text": "内部禁令，不得外泄。",
    }
    payload = execute(inputs)
    assert value_at(payload, "permit_focus.restricted_spans") == [{"start": 480, "end": 540}]
    assert all(row["id"] != "C-99" for row in payload["eligible_street_rules"])
    assert "C-99" not in str(payload)
    assert "内部禁令" not in str(payload)


def test_a_public_deny_is_not_shadowed_by_a_hidden_deny(inputs):
    inputs["rules"][3] = {
        "id": "C-99",
        "road": "桂园路",
        "direction": "E",
        "valid_from": 40,
        "valid_until": 60,
        "start": 540,
        "end": 570,
        "effect": "deny",
        "scope": "internal",
        "rule_text": "内部禁令，不得外泄。",
    }
    payload = execute(inputs)
    assert value_at(payload, "permit_focus.restricted_spans") == []
    assert value_at(payload, "eligible_street_rules.1.id") == "C-21"


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "street_editions"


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
