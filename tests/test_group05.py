from copy import deepcopy

import pytest

from modules.group05_planner import run
from reports.group05_demo import build_demo_request, replay_policy
from shared.contract_validation import validate_response
from shared.contracts import build_request, build_response


def action(name, when, effects, option=None):
    row = {
        "id": name, "preconditions": when, "effects": effects,
        "rule_queries": ["approved_action(AI501)"],
    }
    if option is not None:
        row["option_id"] = option
    return row


def assignment(room):
    return {"course_id": "AI501", "room_id": room, "slot_id": "MON_09", "session_number": 1}


def rule_reply(status="true"):
    return build_response(
        "MOCK-G7", "group07_inference", "success",
        result={"query": "approved_action(AI501)", "status_of_query": status, "agree": True},
        explanation="Synthetic Group 7 result for an isolated planner test.",
    )


def request(actions, *, initial=None, outcomes=None, options=None, order=None):
    return build_request(
        "plan_contingency", {
            "initial_state": initial if initial is not None else {
                "room_id": "R103", "checked": False, "class_can_proceed": False,
            },
            "goal": {"class_can_proceed": True},
            "actions": actions,
            "possible_outcomes": outcomes or {},
            "feasible_options": options or {},
            "ranked_option_ids": order or [],
            "rule_checks": {row["id"]: [rule_reply()] for row in actions},
        }, "REQ-G5-TEST",
    )


def test_t1_room_unavailable_bfs_finds_replacement_and_uses_ranking():
    rows = [
        action("move_r102", {"checked": True}, {"room_id": "R102", "class_can_proceed": True}, "backup"),
        action("move_r101", {"checked": True}, {"room_id": "R101", "class_can_proceed": True}, "preferred"),
        action("check_room", {"checked": False}, {"checked": True}),
        action("recheck", {"checked": True}, {"checked": False}),
    ]
    original = request(rows, options={"backup": assignment("R102"), "preferred": assignment("R101")},
                       order=["preferred", "backup"])
    before = deepcopy(original)
    reply = run(original)
    assert original == before
    assert not validate_response(reply, "REQ-G5-TEST", "group05_planner")
    assert reply["status"] == "success"
    result = reply["result"]
    assert result["algorithm"] == "bfs"
    assert result["goal_verified"] is True
    assert [step["action_id"] for step in result["plan"]] == ["check_room", "move_r101"]
    assert result["plan"][-1]["state_after"]["room_id"] == "R101"
    assert result["worst_case_actions"] == 2


def test_t2_equipment_failure_uses_portable_projector():
    actions = [
        action("continue", {"projector_ready": True}, {"class_can_proceed": True}),
        action("request_portable", {"projector_ready": False, "portable_in_stock": True},
               {"projector_ready": True}),
    ]
    reply = run(request(actions, initial={
        "projector_ready": False, "portable_in_stock": True, "class_can_proceed": False,
    }))
    assert reply["status"] == "success"
    assert [step["action_id"] for step in reply["result"]["plan"]] == [
        "request_portable", "continue",
    ]


def test_t3_reservation_success_and_failure_have_verified_branches():
    original = build_demo_request()
    reply = run(original)
    assert reply["status"] == "success"
    result = reply["result"]
    assert result["algorithm"] == "and_or"
    assert result["goal_verified"] is True
    policy = result["conditional_policy"]
    reserve = next(node for node in policy["nodes"].values()
                   if node.get("action_id") == "reserve_alternative")
    assert set(reserve["outcomes"]) == {"approved", "denied"}
    approved, state_approved = replay_policy(policy, original, "approved")
    denied, state_denied = replay_policy(policy, original, "denied")
    assert (state_approved["room_id"], state_denied["room_id"]) == ("R101", "R102")
    assert "reserve_backup [completed]" in denied
    assert result["worst_case_actions"] == max(len(approved), len(denied)) == 4


def test_t4_no_feasible_alternative():
    rows = [action("move", {"room_id": "R103"}, {"room_id": "R101", "class_can_proceed": True},
                   "unlisted")]
    reply = run(request(rows))
    assert reply["status"] == "no_solution"
    assert reply["result"]["goal_verified"] is False
    assert "outside Group 4" in reply["result"]["rejected_actions"]["move"]
    assert reply["error"] is None


def test_t5_group7_rejection_beats_top_utility_rank():
    rows = [
        action("invalid_move", {}, {"room_id": "R104", "class_can_proceed": True}, "top_rank"),
        action("valid_move", {}, {"room_id": "R102", "class_can_proceed": True}, "backup"),
    ]
    original = request(rows, options={"top_rank": assignment("R104"), "backup": assignment("R102")},
                       order=["top_rank", "backup"])
    original["payload"]["rule_checks"]["invalid_move"] = [rule_reply("false")]
    reply = run(original)
    assert reply["status"] == "success"
    assert "invalid_move" in reply["result"]["rejected_actions"]
    assert [step["action_id"] for step in reply["result"]["plan"]] == ["valid_move"]


def test_and_or_rejects_outcome_that_only_retries_forever():
    rows = [
        action("reserve", {"reserved": False}, {}),
        action("move", {"reserved": True}, {"class_can_proceed": True}),
    ]
    reply = run(request(rows, initial={"reserved": False, "class_can_proceed": False},
                        outcomes={"reserve": {"approved": {"reserved": True}, "denied": {}}}))
    assert reply["status"] == "no_solution"
    assert reply["result"]["algorithm"] == "and_or"
    assert "conditional_policy" not in reply["result"]


def test_and_or_skips_high_rank_when_one_outcome_has_no_recovery():
    rows = [
        action("risky", {"outcome": "pending"}, {}, "preferred"),
        action("safe", {"outcome": "pending"}, {"class_can_proceed": True}, "backup"),
    ]
    reply = run(request(
        rows, initial={"outcome": "pending", "class_can_proceed": False},
        outcomes={"risky": {
            "approved": {"class_can_proceed": True},
            "denied": {"outcome": "dead_end"},
        }},
        options={"preferred": assignment("R101"), "backup": assignment("R102")},
        order=["preferred", "backup"],
    ))
    assert reply["status"] == "success"
    policy = reply["result"]["conditional_policy"]
    assert policy["nodes"][policy["initial_node"]]["action_id"] == "safe"
    assert reply["result"]["worst_case_actions"] == 1


@pytest.mark.parametrize("status", ["unknown", "disagreement", "unrelated", "missing"])
def test_incomplete_or_disputed_rule_evidence_blocks_action(status):
    original = request([action("move", {}, {"class_can_proceed": True})])
    rules = original["payload"]["rule_checks"]
    if status == "unknown":
        rules["move"] = [rule_reply("unknown")]
    elif status == "disagreement":
        rules["move"][0]["result"]["agree"] = False
    elif status == "unrelated":
        rules["move"][0]["result"]["query"] = "approved_action(AI502)"
    else:
        rules.clear()
    reply = run(original)
    assert reply["status"] == "no_solution"
    assert "move" in reply["result"]["rejected_actions"]


def test_bfs_distinguishes_boolean_and_integer_facts():
    rows = [
        action("record_confirmation", {"ready": 1}, {"ready": True}),
        action("proceed", {"ready": True}, {"class_can_proceed": True}),
    ]
    reply = run(request(rows, initial={"ready": 1, "class_can_proceed": False}))
    assert [step["action_id"] for step in reply["result"]["plan"]] == [
        "record_confirmation", "proceed",
    ]


def test_empty_plan_in_already_satisfied_state():
    reply = run(request([], initial={"class_can_proceed": True}))
    assert reply["status"] == "success"
    assert reply["result"]["plan"] == []
    assert reply["result"]["worst_case_actions"] == 0


@pytest.mark.parametrize("field,value", [
    ("possible_outcomes", {"reserve": {"only": {}}}),
    ("goal", {}),
    ("initial_state", {"room": []}),
    ("ranked_option_ids", ["unknown"]),
])
def test_invalid_input_retains_the_request_id(field, value):
    original = request([action("reserve", {}, {})])
    original["payload"][field] = value
    reply = run(original)
    assert reply["status"] == "invalid_input"
    assert not validate_response(reply, original["request_id"], "group05_planner")
