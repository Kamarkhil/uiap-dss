"""Plan recoveries from academic disruptions over finite-valued states."""

from collections import deque
from dataclasses import dataclass
from time import perf_counter

from shared.contract_validation import (
    is_non_empty_string,
    validate_request,
    validate_response,
)
from shared.contracts import (
    error_response,
    invalid_input_response,
    no_solution_response,
    success_response,
)

MODULE = "group05_planner"
TASK = "plan_contingency"
Facts = dict[str, str | bool | int]
StateKey = tuple[tuple[str, type, str | bool | int], ...]


@dataclass(frozen=True)
class Action:
    id: str
    preconditions: Facts
    outcomes: dict[str, Facts]
    option_id: str | None
    rule_queries: tuple[str, ...]


def _record(value, label):
    if not isinstance(value, dict) or not all(is_non_empty_string(k) for k in value):
        raise ValueError(f"{label} must be an object with non-empty string keys.")
    return value


def _facts(value, label):
    facts = _record(value, label)
    if any(type(v) not in (str, int, bool) for v in facts.values()):
        raise ValueError(f"{label} values must be strings, integers or booleans.")
    return facts.copy()


def _option_rows(value):
    rows = _record(value, "feasible_options")
    for option_id, row in rows.items():
        _record(row, f"Option {option_id}")
        for key in ("course_id", "room_id", "slot_id"):
            if not is_non_empty_string(row.get(key)):
                raise ValueError(f"Option {option_id} requires a non-empty {key}.")
        session = row.get("session_number", 1)
        if type(session) is not int or session < 1:
            raise ValueError(f"Option {option_id} has an invalid session_number.")
    return rows


def _rule_decision(expected, replies):
    if (
        not isinstance(expected, list)
        or not expected
        or not all(is_non_empty_string(query) for query in expected)
        or len(expected) != len(set(expected))
    ):
        raise ValueError("Every action needs distinct, non-empty rule_queries.")
    if not isinstance(replies, list):
        raise ValueError("Each rule_checks entry must be a list of Group 7 responses.")

    approved = set()
    for reply in replies:
        errors = validate_response(reply, expected_module="group07_inference")
        if errors:
            raise ValueError("Invalid Group 7 response: " + " ".join(errors))
        result = reply["result"]
        query = result.get("query")
        if (
            reply["status"] != "success"
            or query not in expected
            or result.get("status_of_query") != "true"
            or result.get("agree") is not True
            or result.get("contradictions")
        ):
            return f"Group 7 did not establish approval for {query or 'the action'}."
        approved.add(query)
    missing = [query for query in expected if query not in approved]
    if missing:
        return "Missing Group 7 approval for " + ", ".join(missing) + "."
    return None


def _parse_actions(raw, outcomes, rules, options, order):
    if not isinstance(raw, list):
        raise ValueError("actions must be a list.")
    actions, rejected, seen = [], {}, set()
    for entry in raw:
        _record(entry, "Action")
        action_id = entry.get("id")
        if not is_non_empty_string(action_id) or action_id in seen:
            raise ValueError("Every action needs a unique non-empty id.")
        seen.add(action_id)
        preconditions = _facts(entry.get("preconditions"), f"{action_id}.preconditions")
        effects = _facts(entry.get("effects"), f"{action_id}.effects")
        option_id = entry.get("option_id")
        if option_id is not None and not is_non_empty_string(option_id):
            raise ValueError(f"{action_id}.option_id must be a non-empty string.")

        transitions = {"completed": effects}
        if action_id in outcomes:
            alternatives = _record(outcomes[action_id], f"Outcomes for {action_id}")
            if len(alternatives) < 2:
                raise ValueError(f"{action_id} needs at least two named outcomes.")
            transitions = {
                name: effects | _facts(overlay, f"{action_id}.{name}")
                for name, overlay in alternatives.items()
            }

        queries = entry.get("rule_queries")
        reason = _rule_decision(queries, rules.get(action_id, []))
        if option_id is not None:
            if option_id not in options:
                reason = f"Option {option_id} is outside Group 4's feasible options."
            else:
                row = options[option_id]
                assignment = {key: row[key] for key in ("course_id", "room_id", "slot_id")}
                assignment["session_number"] = row.get("session_number", 1)
                for transition in transitions.values():
                    for key, value in assignment.items():
                        if key in transition and _key({key: transition[key]}) != _key({key: value}):
                            raise ValueError(f"{action_id} effects conflict with option {option_id}.")

        if reason:
            rejected[action_id] = reason
        else:
            actions.append(Action(action_id, preconditions, transitions, option_id, tuple(queries)))

    unknown = (outcomes.keys() | rules.keys()) - seen
    if unknown:
        raise ValueError("Unknown action IDs: " + ", ".join(sorted(unknown)))
    rank = {option_id: index for index, option_id in enumerate(order)}
    actions.sort(key=lambda action: rank.get(action.option_id, len(order)))
    return actions, rejected


def _key(state: Facts) -> StateKey:
    # Python considers True equal to 1, but these are distinct planning facts.
    return tuple((name, type(value), value) for name, value in sorted(state.items()))


def _matches(state, conditions):
    return all(
        type(state.get(name)) is type(value) and state[name] == value
        for name, value in conditions.items()
    )


def _record_step(action, options):
    step = {
        "action_id": action.id,
        "preconditions": action.preconditions,
        "rule_queries": list(action.rule_queries),
    }
    if action.option_id is not None:
        step["option_id"] = action.option_id
        step["assignment"] = options[action.option_id]
    return step


def _bfs(initial, goal, actions, options, metrics):
    root = _key(initial)
    frontier = deque([root])
    states = {root: initial}
    parents = {}
    while frontier:
        key = frontier.popleft()
        state = states[key]
        if _matches(state, goal):
            steps = []
            while key != root:
                previous, action, name = parents[key]
                steps.append({
                    **_record_step(action, options),
                    "outcome": name,
                    "effects": action.outcomes[name],
                    "state_after": states[key],
                })
                key = previous
            return {"plan": list(reversed(steps)), "worst_case_actions": len(steps)}

        metrics["states_expanded"] += 1
        for action in actions:
            if not _matches(state, action.preconditions):
                continue
            name, effects = next(iter(action.outcomes.items()))
            after = state | effects
            child = _key(after)
            metrics["transitions_considered"] += 1
            if child not in states:
                states[child] = after
                parents[child] = (key, action, name)
                frontier.append(child)
    return None


def _and_or(initial, goal, actions, options, metrics):
    root = _key(initial)
    states = {root: initial}
    frontier = deque([root])
    goal_keys = set()
    graph = {}

    # OR chooses an applicable action. Its AND edge retains every named outcome.
    while frontier:
        key = frontier.popleft()
        state = states[key]
        if _matches(state, goal):
            goal_keys.add(key)
            continue
        metrics["states_expanded"] += 1
        graph[key] = []
        for action in actions:
            if not _matches(state, action.preconditions):
                continue
            children = {}
            for name, effects in action.outcomes.items():
                after = state | effects
                child = _key(after)
                metrics["transitions_considered"] += 1
                children[name] = child
                if child not in states:
                    states[child] = after
                    frontier.append(child)
            graph[key].append((action, children))

    # Grow the set of states with a guaranteed bounded plan, one action at a time.
    # Simultaneous layers keep choices acyclic and minimize the worst-case length.
    winning = {key: 0 for key in goal_keys}
    selected = {}
    depth = 0
    while root not in winning:
        layer = {}
        for key, choices in graph.items():
            if key in winning:
                continue
            for action, children in choices:
                if all(child in winning for child in children.values()):
                    layer[key] = (action, children)
                    break
        if not layer:
            return None
        depth += 1
        winning.update(dict.fromkeys(layer, depth))
        selected.update(layer)

    nodes = {}
    node_ids = {root: "S0"}
    frontier.append(root)
    while frontier:
        key = frontier.popleft()
        node = {"state": states[key], "goal_reached": key in goal_keys}
        nodes[node_ids[key]] = node
        if node["goal_reached"]:
            continue
        action, children = selected[key]
        node.update(_record_step(action, options))
        node["outcomes"] = {}
        for name, child in children.items():
            if child not in node_ids:
                node_ids[child] = f"S{len(node_ids)}"
                frontier.append(child)
            node["outcomes"][name] = {
                "effects": action.outcomes[name],
                "next_node": node_ids[child],
            }
    return {
        "conditional_policy": {"initial_node": "S0", "nodes": nodes},
        "worst_case_actions": winning[root],
    }


def run(input_data: dict) -> dict:
    """Return a verified action sequence or a policy covering all modeled outcomes."""
    started = perf_counter()
    request_id = input_data.get("request_id") if isinstance(input_data, dict) else None
    if not is_non_empty_string(request_id):
        request_id = None
    errors = validate_request(input_data)
    if errors:
        return invalid_input_response(request_id, MODULE, " ".join(errors))

    try:
        if input_data["task"] != TASK:
            raise ValueError(f"Supported task: {TASK}.")
        payload = input_data["payload"]
        initial = _facts(payload.get("initial_state"), "initial_state")
        goal = _facts(payload.get("goal"), "goal")
        if not goal:
            raise ValueError("goal must include at least one fact to verify.")
        outcomes = _record(payload.get("possible_outcomes"), "possible_outcomes")
        rules = _record(payload.get("rule_checks", {}), "rule_checks")
        options = _option_rows(payload.get("feasible_options", {}))
        order = payload.get("ranked_option_ids", [])
        if (
            not isinstance(order, list)
            or any(not isinstance(item, str) or item not in options for item in order)
            or len(order) != len(set(order))
        ):
            raise ValueError("ranked_option_ids must list distinct feasible option IDs.")
        actions, rejected = _parse_actions(
            payload.get("actions"), outcomes, rules, options, order,
        )
    except ValueError as exc:
        return invalid_input_response(request_id, MODULE, str(exc))

    conditional = any(len(action.outcomes) > 1 for action in actions)
    algorithm = "and_or" if conditional else "bfs"
    metrics = {"states_expanded": 0, "transitions_considered": 0}
    result = {"algorithm": algorithm, "goal": goal, "rejected_actions": rejected}
    planner = _and_or if conditional else _bfs
    try:
        solution = planner(initial, goal, actions, options, metrics)
    except Exception as exc:
        return error_response(request_id, MODULE, str(exc) or type(exc).__name__)
    metrics["runtime_ms"] = round((perf_counter() - started) * 1000, 3)
    if solution is None:
        return no_solution_response(
            request_id, MODULE, "No approved plan guarantees the stated goal.",
            result | {"goal_verified": False}, metrics,
        )
    explanation = (
        "Every modeled outcome reaches the goal under the returned policy."
        if conditional else "The shortest approved action sequence reaches the goal."
    )
    return success_response(
        request_id, MODULE, result | solution | {"goal_verified": True},
        explanation, metrics,
    )
