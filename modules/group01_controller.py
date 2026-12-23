"""Goal-based request controller and module coordinator."""

import importlib
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from shared.contracts import (
    build_response,
    error_response,
    invalid_input_response,
    success_response,
)
from shared.contract_validation import validate_request, validate_response
from shared.loader import DataLoadingError, get_course, load_environment
from shared.state import AgentState


MODULE_NAME = "group01_controller"
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.json"
MODULE_IMPORT_PATHS = {
    "group09_temporal": (
        "modules.group09_temporal",
        "group09.modules.group09_temporal",
    ),
}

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


def _normalize_legacy_schedule_context(input_data: Any) -> tuple[Any, list[dict]]:
    """Supply configured simulation context only for complete legacy G4 requests."""
    required_payload_fields = {"courses", "rooms", "slots", "fixed_assignments"}
    if (
        not isinstance(input_data, dict)
        or input_data.get("task") != "schedule_class"
        or "context" in input_data
        or not isinstance(input_data.get("payload"), dict)
        or not required_payload_fields.issubset(input_data["payload"])
    ):
        return input_data, []

    try:
        with CONFIG_PATH.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError):
        return input_data, []

    version = config.get("dataset_version")
    simulation = config.get("simulation")
    if not isinstance(version, str) or not version.strip() or type(simulation) is not bool:
        return input_data, []

    normalized = dict(input_data)
    normalized["context"] = {
        "dataset_version": version,
        "simulation": simulation,
    }
    trace = [{
        "task": "request_normalization",
        "module": MODULE_NAME,
        "status": "success",
        "explanation": (
            "Added the omitted shared context from config.json for a complete "
            "Group 4 scheduling request."
        ),
        "mock": False,
    }]
    return normalized, trace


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
        if "course_id" in payload:
            environment = load_environment()
            if get_course(payload["course_id"], environment) is None:
                return [f"Unknown course ID: {payload['course_id']}"]
        elif "courses" in payload:
            requested_courses = payload["courses"]
            if not isinstance(requested_courses, list):
                return ["courses must be a list."]
            seen_course_ids = set()
            for course in requested_courses:
                if not isinstance(course, dict):
                    return ["Each course must be an object."]
                course_id = course.get("course_id")
                if not isinstance(course_id, str) or not course_id.strip():
                    return ["Each course must have a non-empty course_id."]
                if course_id in seen_course_ids:
                    return [f"Duplicate course ID in request: {course_id}"]
                seen_course_ids.add(course_id)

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
    import_paths = MODULE_IMPORT_PATHS.get(module_name, (f"modules.{module_name}",))
    run_module = None
    import_errors = []
    for import_path in import_paths:
        try:
            module = importlib.import_module(import_path)
        except ModuleNotFoundError as error:
            if error.name == import_path or import_path.startswith(f"{error.name}."):
                import_errors.append(str(error))
                continue
            return error_response(request_id, module_name, f"Module import failed: {error}")
        except Exception as error:
            return error_response(request_id, module_name, f"Module import failed: {error}")
        candidate = getattr(module, "run", None)
        if callable(candidate):
            run_module = candidate
            break

    if run_module is None:
        if _mock_modules_enabled():
            return _mock_response(module_name, task, request_id, request["payload"])
        if import_errors:
            return error_response(
                request_id,
                module_name,
                f"Module {module_name} is unavailable: {'; '.join(import_errors)}",
            )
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
        "task_executed": bool(trace),
        "execution_trace": trace,
    }
    explanation = response["explanation"]
    if response["status"] == "success":
        explanation = f"Goal {task} was dispatched to {response['module']}."
    return build_response(
        request_id=request_id,
        module=MODULE_NAME,
        status=response["status"],
        result=result,
        explanation=explanation,
        metrics=metrics,
        error=response["error"],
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


def _run_direct_schedule(input_data: dict, started: float, state: AgentState,
                         normalizations: list[dict] | None = None) -> dict:
    """Forward caller-supplied scheduler data without reshaping Group 4's contract."""
    request_id = input_data["request_id"]
    response = _execute_module(
        "group04_scheduler",
        "schedule_class",
        _stage_request(input_data, "schedule_class", input_data["payload"]),
    )
    trace = list(normalizations or [])
    trace.append(_trace_entry("schedule_class", response))
    state.execution_status = response["status"]
    state.execution_trace.extend(trace)
    metrics = dict(response["metrics"])
    metrics["execution_trace"] = trace
    metrics["controller_runtime_ms"] = round((perf_counter() - started) * 1000, 4)
    return build_response(
        request_id=response["request_id"],
        module=response["module"],
        status=response["status"],
        result=response["result"],
        explanation=response["explanation"],
        metrics=metrics,
        error=response["error"],
    )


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

    ranking_response = None
    ranking_payload = payload.get("ranking")
    if ranking_payload is None and any(
        field in payload
        for field in ("options", "weights", "hard_constraints", "attribute_ranges")
    ):
        ranking_fields = ("options", "weights", "hard_constraints", "attribute_ranges")
        ranking_payload = {field: payload[field] for field in ranking_fields if field in payload}
    if ranking_payload is not None:
        if not isinstance(ranking_payload, dict):
            error = error_response(
                request_id, MODULE_NAME, "The ranking payload must be an object."
            )
            return _controller_response(request_id, error, trace, started, "schedule_class")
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
        "received_task": "schedule_class",
        "contract_valid": True,
        "task_executed": True,
        "execution_trace": trace,
        "mock": mocked,
    }
    if ranking_response is not None:
        result["decision"] = ranking_response["result"]
    state.execution_status = "success"
    state.execution_trace[:] = trace
    explanation = "Scheduling workflow dispatched to G4 and G3."
    if ranking_response is not None:
        explanation = "Scheduling workflow dispatched to G4, G3, and G10."
    else:
        explanation += " G10 ranking was not requested because no candidate-ranking payload was supplied."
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
    input_data, normalizations = _normalize_legacy_schedule_context(input_data)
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
            if "course_id" not in payload:
                return _run_direct_schedule(input_data, started, state, normalizations)
            return _run_schedule_workflow(input_data, started, state)

        module_request = _stage_request(input_data, task, payload)
        module_response = _execute_module(module_name, task, module_request)
        trace = [_trace_entry(task, module_response)]
        state.execution_status = module_response["status"]
        state.execution_trace.extend(trace)
        return _controller_response(request_id, module_response, trace, started, task)
    except DataLoadingError as error:
        return error_response(request_id, MODULE_NAME, str(error))
