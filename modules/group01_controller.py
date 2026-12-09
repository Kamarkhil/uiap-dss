"""Goal-based request controller and module coordinator."""

import importlib
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from shared.contracts import (
    error_response,
    invalid_input_response,
    no_solution_response,
    success_response,
)
from shared.contract_validation import validate_request, validate_response
from shared.loader import DataLoadingError, get_course, load_environment
from shared.state import AgentState


MODULE_NAME = "group01_controller"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.json"

# Task payload requirements follow the shared communication contract.
TASK_REGISTRY = {
    "find_route": {
        "module": "group02_search",
        "required": ("start", "goal", "algorithm", "blocked_edges"),
    },
    "optimize_allocation": {
        "module": "group03_optimizer",
        "required": ("assignments", "preferences", "seed"),
    },
    "schedule_class": {
        "module": "group04_scheduler",
        "required": (),
    },
    "plan_contingency": {
        "module": "group05_planner",
        "required": ("initial_state", "goal", "actions", "possible_outcomes"),
    },
    "query_knowledge": {
        "module": "group06_knowledge",
        "required": ("facts", "query"),
    },
    "infer_rules": {
        "module": "group07_inference",
        "required": ("facts", "rules", "query"),
    },
    "estimate_availability": {
        "module": "group08_bayesian",
        "required": ("room_id", "evidence"),
    },
    "predict_status": {
        "module": "group09_temporal",
        "required": ("room_id", "observations", "transition_model"),
    },
    "rank_options": {
        "module": "group10_utility",
        "required": ("options", "weights", "hard_constraints"),
    },
}


def select_action(state: AgentState, goal: str) -> str | None:
    """Choose the registered module that can work toward the requested goal."""
    task = TASK_REGISTRY.get(goal)
    if task is None:
        state.execution_status = "unsupported"
        return None
    state.current_goal = goal
    state.execution_status = "selected"
    return task["module"]


def _mock_modules_enabled() -> bool:
    try:
        with CONFIG_PATH.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError):
        return False
    return config.get("use_mock_modules") is True


def _request_id(input_data: Any) -> str | None:
    if not isinstance(input_data, dict):
        return None
    candidate = input_data.get("request_id")
    return candidate if isinstance(candidate, str) and candidate.strip() else None


def _validate_task_payload(task: str, payload: dict) -> list[str]:
    if task == "schedule_class":
        if "course_id" in payload:
            if not isinstance(payload["course_id"], str) or not payload["course_id"].strip():
                return ["course_id must be a non-empty string."]
            return []
        required_dataset_fields = ("courses", "rooms", "slots", "fixed_assignments")
        if not any(field in payload for field in required_dataset_fields):
            return ["Missing course ID."]
        missing = [field for field in required_dataset_fields if field not in payload]
        if missing:
            return ["Missing payload fields: " + ", ".join(missing)]
        return []

    required = TASK_REGISTRY[task]["required"]
    missing = [field for field in required if field not in payload]
    if missing:
        return ["Missing payload fields: " + ", ".join(missing)]
    return []


def _precondition_errors(task: str, payload: dict) -> list[str]:
    if task == "schedule_class":
        environment = load_environment()
        if "course_id" in payload:
            if get_course(payload["course_id"], environment) is None:
                return [f"Unknown course ID: {payload['course_id']}"]
        elif "courses" in payload:
            known_course_ids = {course["course_id"] for course in environment["courses"]}
            requested_courses = payload["courses"]
            if not isinstance(requested_courses, list):
                return ["courses must be a list."]
            unknown_ids = []
            for course in requested_courses:
                if not isinstance(course, dict):
                    unknown_ids.append("<invalid course>")
                elif course.get("course_id") not in known_course_ids:
                    unknown_ids.append(course.get("course_id"))
            if unknown_ids:
                return [f"Unknown or invalid course ID(s): {unknown_ids}"]

    if task == "find_route":
        environment = load_environment()
        locations = {node["node_id"] for node in environment["campus_graph"]["nodes"]}
        for field in ("start", "goal"):
            if payload[field] not in locations:
                return [f"Unknown campus location for {field}: {payload[field]}"]

    if task in ("estimate_availability", "predict_status"):
        environment = load_environment()
        room_ids = {room["room_id"] for room in environment["rooms"]}
        if payload["room_id"] not in room_ids:
            return [f"Unknown room ID: {payload['room_id']}"]
    return []


def _mock_response(module_name: str, task: str, request_id: str, payload: dict) -> dict:
    """Return a visibly marked placeholder while a group's module is unfinished."""
    result = {
        "mock": True,
        "task": task,
        "message": f"{module_name} is not implemented; no algorithm result was produced.",
    }
    if task == "schedule_class":
        result["assignments"] = []
    elif task == "optimize_allocation":
        result["assignments"] = payload.get("assignments", [])
    elif task == "rank_options":
        result["ranked_options"] = []
    return success_response(
        request_id,
        module_name,
        result,
        "Explicit development mock only; this is not an AI algorithm result.",
    )


def _execute_module(module_name: str, task: str, request: dict) -> dict:
    """Load a group's run() lazily, using a labelled mock only when configured."""
    request_id = request["request_id"]
    try:
        module = importlib.import_module(f"modules.{module_name}")
    except ModuleNotFoundError as error:
        if error.name == f"modules.{module_name}" and _mock_modules_enabled():
            return _mock_response(module_name, task, request_id, request["payload"])
        return error_response(request_id, module_name, f"Module import failed: {error}")

    run_module = getattr(module, "run", None)
    if not callable(run_module):
        if _mock_modules_enabled():
            return _mock_response(module_name, task, request_id, request["payload"])
        return error_response(request_id, module_name, f"Module {module_name} does not expose run().")

    try:
        response = run_module(request)
    except Exception as error:
        return error_response(request_id, module_name, f"Module execution failed: {error}")

    response_errors = validate_response(
        response,
        expected_request_id=request_id,
        expected_module=module_name,
    )
    if response_errors:
        return error_response(
            request_id,
            module_name,
            "Module returned an invalid response: " + "; ".join(response_errors),
        )
    return response


def _stage_request(original: dict, task: str, payload: dict) -> dict:
    return {
        "request_id": original["request_id"],
        "task": task,
        "payload": payload,
        "context": dict(original["context"]),
    }


def _trace_entry(task: str, response: dict) -> dict:
    return {
        "task": task,
        "module": response["module"],
        "status": response["status"],
        "explanation": response["explanation"],
        "mock": response["result"].get("mock", False),
    }


def _controller_response(request_id: str, response: dict, trace: list[dict],
                         started: float, task: str) -> dict:
    metrics = {
        "runtime_ms": round((perf_counter() - started) * 1000, 4),
        "execution_trace": trace,
    }
    result = {
        "selected_module": response["module"],
        "module_result": response["result"],
        "received_task": task,
        "contract_valid": True,
        "task_executed": response["status"] == "success",
        "execution_trace": trace,
    }
    explanation = f"Goal {task} was dispatched to {response['module']}."
    if response["status"] == "success":
        return success_response(request_id, MODULE_NAME, result, explanation, metrics)
    if response["status"] == "no_solution":
        return no_solution_response(
            request_id, MODULE_NAME, response["explanation"], result, metrics
        )
    if response["status"] == "invalid_input":
        return invalid_input_response(
            request_id, MODULE_NAME, response["error"] or response["explanation"]
        )
    return error_response(
        request_id, MODULE_NAME, response["error"] or response["explanation"]
    )


def _prepare_schedule_payload(payload: dict) -> dict:
    """Expand a course_id request into the shared scheduler data shape."""
    if "course_id" not in payload:
        return dict(payload)

    environment = load_environment()
    course = get_course(payload["course_id"], environment)
    if course is None:
        return dict(payload)
    course = dict(course)
    if payload.get("preferred_slot"):
        course["preferred_slot"] = payload["preferred_slot"]
    return {
        "courses": [course],
        "rooms": environment["rooms"],
        "slots": environment["timeslots"],
        "fixed_assignments": payload.get("fixed_assignments", []),
    }


def _run_schedule_workflow(input_data: dict, started: float, state: AgentState) -> dict:
    request_id = input_data["request_id"]
    payload = input_data["payload"]
    trace = []

    scheduler_request = _stage_request(
        input_data, "schedule_class", _prepare_schedule_payload(payload)
    )
    scheduler_response = _execute_module("group04_scheduler", "schedule_class", scheduler_request)
    trace.append(_trace_entry("schedule_class", scheduler_response))
    state.execution_status = scheduler_response["status"]
    state.execution_trace.extend(trace)
    if scheduler_response["status"] != "success":
        return _controller_response(request_id, scheduler_response, trace, started, "schedule_class")

    assignments = scheduler_response["result"].get("assignments", [])
    optimization_payload = {
        "assignments": assignments,
        "preferences": payload.get("preferences", {}),
        "seed": payload.get("seed", 42),
        "fixed_assignments": payload.get("fixed_assignments", []),
    }
    optimizer_request = _stage_request(input_data, "optimize_allocation", optimization_payload)
    optimizer_response = _execute_module("group03_optimizer", "optimize_allocation", optimizer_request)
    trace.append(_trace_entry("optimize_allocation", optimizer_response))
    state.execution_status = optimizer_response["status"]
    state.execution_trace[:] = trace
    if optimizer_response["status"] != "success":
        return _controller_response(request_id, optimizer_response, trace, started, "schedule_class")

    optimized_assignments = optimizer_response["result"].get("assignments", assignments)
    options = []
    for index, assignment in enumerate(optimized_assignments):
        if isinstance(assignment, dict):
            options.append({
                "id": assignment.get(
                    "assignment_id",
                    f"{assignment.get('course_id', 'course')}:{assignment.get('room_id', index)}:"
                    f"{assignment.get('slot_id', index)}",
                ),
                "assignment": assignment,
                "attributes": assignment.get("attributes", {}),
                "feasible": assignment.get("feasible", True),
            })
    ranking_payload = {
        "options": options,
        "weights": payload.get("weights", {}),
        "hard_constraints": payload.get("hard_constraints", {}),
    }
    ranking_request = _stage_request(input_data, "rank_options", ranking_payload)
    ranking_response = _execute_module("group10_utility", "rank_options", ranking_request)
    trace.append(_trace_entry("rank_options", ranking_response))
    state.execution_status = ranking_response["status"]
    state.execution_trace[:] = trace
    if ranking_response["status"] != "success":
        return _controller_response(request_id, ranking_response, trace, started, "schedule_class")

    mocked = any(item["mock"] for item in trace)
    result = {
        "selected_module": "group04_scheduler",
        "schedule": scheduler_response["result"],
        "optimization": optimizer_response["result"],
        "decision": ranking_response["result"],
        "received_task": "schedule_class",
        "contract_valid": True,
        "task_executed": True,
        "execution_trace": trace,
        "mock": mocked,
    }
    state.execution_status = "success"
    state.execution_trace[:] = trace
    explanation = "Scheduling workflow dispatched to G4, G3, and G10."
    if mocked:
        explanation += " One or more outputs are explicit development mocks, not algorithm results."
    return success_response(
        request_id,
        MODULE_NAME,
        result,
        explanation,
        {"runtime_ms": round((perf_counter() - started) * 1000, 4),
         "execution_trace": trace},
    )


def run(input_data: dict) -> dict:
    """Validate a request, select a goal-directed action, and coordinate its module."""
    started = perf_counter()
    request_id = _request_id(input_data)
    errors = validate_request(input_data)
    if errors:
        return invalid_input_response(request_id, MODULE_NAME, "; ".join(errors))

    try:
        task = input_data["task"]
        if task not in TASK_REGISTRY:
            return invalid_input_response(request_id, MODULE_NAME, f"Unsupported task: {task}")

        payload = input_data["payload"]
        payload_errors = _validate_task_payload(task, payload)
        if payload_errors:
            return invalid_input_response(request_id, MODULE_NAME, "; ".join(payload_errors))

        preconditions = _precondition_errors(task, payload)
        if preconditions:
            return invalid_input_response(request_id, MODULE_NAME, "; ".join(preconditions))

        state = AgentState(current_goal=task)
        state.task_history.append(task)
        module_name = select_action(state, task)
        if module_name is None:
            return invalid_input_response(request_id, MODULE_NAME, f"Unsupported task: {task}")

        if task == "schedule_class":
            return _run_schedule_workflow(input_data, started, state)

        module_request = _stage_request(input_data, task, payload)
        module_response = _execute_module(module_name, task, module_request)
        trace = [_trace_entry(task, module_response)]
        state.execution_status = module_response["status"]
        state.execution_trace.extend(trace)
        return _controller_response(request_id, module_response, trace, started, task)
    except DataLoadingError as error:
        return error_response(request_id, MODULE_NAME, str(error))
