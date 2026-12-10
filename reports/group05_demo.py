"""Run a classroom-closure simulation using the real Group 7 rule engine."""

import argparse
import json
from pathlib import Path

from modules.group05_planner import run as plan
from modules.group07_inference import format_atom, load_facts_from_data, run as infer
from shared.contract_validation import validate_response
from shared.contracts import build_request

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _read(name):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def build_demo_request():
    payload = _read("group05_room_closure.json")
    payload.pop("description")
    course_id = payload["initial_state"]["course_id"]
    closed = payload["initial_state"]["room_id"]
    slot = payload["initial_state"]["slot_id"]
    rooms = [
        room | {"status": "unavailable"} if room["room_id"] == closed else room
        for room in _read("rooms.json")
    ]
    courses = [row for row in _read("courses.json") if row["course_id"] == course_id]
    facts = [format_atom(fact) for fact in load_facts_from_data(rooms, courses, [])]
    facts.append(f"scheduled_in({course_id}, {closed}, {slot})")
    for option in payload["feasible_options"].values():
        facts.append(f"available_at({option['room_id']}, {option['slot_id']})")

    decisions = {}
    queries = dict.fromkeys(query for action in payload["actions"] for query in action["rule_queries"])
    for index, query in enumerate(queries, start=1):
        request = build_request(
            "infer_rules", {"query": query, "facts": facts}, f"G5-DEMO-RULE-{index}",
        )
        decisions[query] = infer(request)
    payload["rule_checks"] = {
        action["id"]: [decisions[query] for query in action["rule_queries"]]
        for action in payload["actions"]
    }
    return build_request("plan_contingency", payload, "G5-DEMO-CLOSURE")


def replay_policy(policy, input_data, reservation):
    """Simulate one observation path and independently check each state transition."""
    node_id = policy["initial_node"]
    state = input_data["payload"]["initial_state"].copy()
    model = {action["id"]: action for action in input_data["payload"]["actions"]}
    observed = input_data["payload"]["possible_outcomes"]
    trace = []
    visited = set()
    while node_id not in visited:
        visited.add(node_id)
        node = policy["nodes"][node_id]
        if state != node["state"]:
            raise RuntimeError("Observed state differs from the policy state.")
        if node["goal_reached"]:
            goal = input_data["payload"]["goal"]
            if not all(state.get(key) == value for key, value in goal.items()):
                raise RuntimeError("Policy terminated before reaching the goal.")
            return trace, state
        action_id = node["action_id"]
        action = model[action_id]
        if not all(state.get(key) == value for key, value in action["preconditions"].items()):
            raise RuntimeError(f"Preconditions were not met for {action_id}.")
        outcome = reservation if action_id in observed else "completed"
        transition = node["outcomes"][outcome]
        effects = action["effects"] | observed.get(action_id, {}).get(outcome, {})
        if effects != transition["effects"]:
            raise RuntimeError(f"Policy effects differ from the model for {action_id}.")
        state.update(effects)
        trace.append(f"{action_id} [{outcome}]")
        node_id = transition["next_node"]
    raise RuntimeError("The policy contains a cycle.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the shared response")
    args = parser.parse_args()
    request = build_demo_request()
    response = plan(request)
    errors = validate_response(response, expected_request_id=request["request_id"])
    if errors or response["status"] != "success":
        print(json.dumps(response, indent=2))
        raise SystemExit(1)
    if args.json:
        print(json.dumps(response, indent=2))
        return

    result = response["result"]
    print("Group 5 | Classroom closure | AI501, MON_09")
    print("Group 4 feasibility and Group 10 ranking: offline fixture")
    print("Group 7: real inference from synthetic course, room and timetable facts")
    for action_id, checks in request["payload"]["rule_checks"].items():
        for check in checks:
            answer = check["result"]
            print(f"  {action_id}: {answer['query']} = {answer['status_of_query']}")
    print(f"Planner: {result['algorithm']} | goal verified: {result['goal_verified']}")
    for reservation in ("approved", "denied"):
        trace, state = replay_policy(result["conditional_policy"], request, reservation)
        print(f"  Reservation {reservation}: {' -> '.join(trace)}")
        print(f"  Final: {state['room_id']}, {state['slot_id']}, class_can_proceed={state['class_can_proceed']}")
    print(f"Worst-case actions: {result['worst_case_actions']}")
    for metric, value in response["metrics"].items():
        print(f"{metric}: {value}")


if __name__ == "__main__":
    main()
