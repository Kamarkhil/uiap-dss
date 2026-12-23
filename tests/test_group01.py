from types import SimpleNamespace

from modules import group01_controller
from shared.contracts import (
    build_request,
    error_response,
    no_solution_response,
    success_response,
)
from shared.contract_validation import validate_response


def test_valid_route_request_dispatches_to_group02():
    request = build_request(
        "find_route",
        {
            "start": "Gate",
            "goal": "Library",
            "algorithm": "astar",
            "blocked_edges": [],
        },
        request_id="TEST_ROUTE",
    )

    response = group01_controller.run(request)

    assert response["status"] == "success"
    assert response["module"] == "group01_controller"
    assert response["result"]["selected_module"] == "group02_search"
    assert response["result"]["module_result"]["mock"] is True
    assert response["result"]["task_executed"] is True
    assert validate_response(
        response,
        expected_request_id="TEST_ROUTE",
        expected_module="group01_controller",
    ) == []


def test_scheduling_request_runs_multi_module_workflow():
    request = build_request(
        "schedule_class",
        {"course_id": "AI501", "preferred_slot": "MON_09"},
        request_id="TEST_SCHEDULE",
    )

    response = group01_controller.run(request)

    assert response["status"] == "success"
    assert response["result"]["task_executed"] is True
    assert [entry["module"] for entry in response["result"]["execution_trace"]] == [
        "group04_scheduler",
        "group03_optimizer",
    ]
    assert "decision" not in response["result"]


def test_full_scheduler_request_is_forwarded_to_group04(monkeypatch):
    payload = {
        "courses": [
            {
                "course_id": "SYN101",
                "lecturer_id": "LECT1",
                "enrollment": 12,
                "required_equipment": ["projector"],
            }
        ],
        "rooms": [
            {"room_id": "ROOM1", "capacity": 20, "equipment": ["projector"]}
        ],
        "slots": ["MON_09"],
        "fixed_assignments": [],
    }
    request = build_request("schedule_class", payload, request_id="TEST_DIRECT_SCHEDULE")
    dispatched = {}

    def scheduler(module_name, task, module_request):
        dispatched.update(module=module_name, task=task, request=module_request)
        return success_response(
            request_id=module_request["request_id"],
            module=module_name,
            result={"assignments": [
                {"course_id": "SYN101", "session_number": 1, "room_id": "ROOM1", "slot_id": "MON_09"}
            ]},
            explanation="A feasible timetable was produced.",
        )

    monkeypatch.setattr(group01_controller, "_execute_module", scheduler)

    response = group01_controller.run(request)

    assert dispatched["module"] == "group04_scheduler"
    assert dispatched["task"] == "schedule_class"
    assert dispatched["request"]["payload"] == payload
    assert response["module"] == "group04_scheduler"
    assert response["result"]["assignments"][0]["room_id"] == "ROOM1"
    assert response["metrics"]["execution_trace"][0]["module"] == "group04_scheduler"


def test_optional_rank_payload_is_forwarded_without_rebuilding_options(monkeypatch):
    ranking_payload = {
        "weights": {"suitability": 1.0},
        "hard_constraints": {},
        "options": [
            {
                "option_id": "PLAN_A",
                "attributes": {"suitability": 0.9},
                "facts": {},
                "rule_evaluations": {},
            }
        ],
    }
    request = build_request(
        "schedule_class",
        {"course_id": "AI501", "ranking": ranking_payload},
        request_id="TEST_RANKING_HANDOFF",
    )
    dispatched = []

    def dispatch(module_name, task, module_request):
        dispatched.append((module_name, task, module_request["payload"]))
        if module_name == "group04_scheduler":
            result = {"assignments": [
                {"course_id": "AI501", "session_number": 1, "room_id": "R101", "slot_id": "MON_09"}
            ]}
        elif module_name == "group03_optimizer":
            result = {"assignments": [
                {"course_id": "AI501", "session_number": 1, "room_id": "R101", "slot_id": "MON_09"}
            ]}
        else:
            result = {"recommendation": "PLAN_A", "ranked_options": []}
        return success_response(
            request_id=module_request["request_id"],
            module=module_name,
            result=result,
            explanation="Stage complete.",
        )

    monkeypatch.setattr(group01_controller, "_execute_module", dispatch)

    response = group01_controller.run(request)

    assert dispatched[-1] == ("group10_utility", "rank_options", ranking_payload)
    assert response["result"]["decision"]["recommendation"] == "PLAN_A"
    assert [entry["module"] for entry in response["result"]["execution_trace"]] == [
        "group04_scheduler",
        "group03_optimizer",
        "group10_utility",
    ]


def test_legacy_full_scheduler_request_gets_explicit_configured_context():
    request = {
        "request_id": "TEST_MISSING_CONTEXT",
        "task": "schedule_class",
        "payload": {
            "courses": [],
            "rooms": [],
            "slots": [],
            "fixed_assignments": [],
        },
    }

    response = group01_controller.run(request)

    assert response["status"] == "success"
    assert response["module"] == "group04_scheduler"
    assert response["metrics"]["execution_trace"][0]["task"] == "request_normalization"
    assert "config.json" in response["metrics"]["execution_trace"][0]["explanation"]


def test_group09_falls_back_to_nested_package_module(monkeypatch):
    attempted_paths = []

    def temporal_run(request):
        return success_response(
            request_id=request["request_id"],
            module="group09_temporal",
            result={"room_id": "R101"},
            explanation="Forecast complete.",
        )

    def import_module(path):
        attempted_paths.append(path)
        if path == "modules.group09_temporal":
            return SimpleNamespace()
        if path == "group09.modules.group09_temporal":
            return SimpleNamespace(run=temporal_run)
        raise AssertionError(f"Unexpected import path: {path}")

    monkeypatch.setattr(group01_controller.importlib, "import_module", import_module)
    request = build_request(
        "predict_status",
        {"room_id": "R101", "observations": [], "transition_model": []},
        request_id="TEST_G9_PATH",
    )

    response = group01_controller._execute_module(
        "group09_temporal", "predict_status", request
    )

    assert attempted_paths == [
        "modules.group09_temporal",
        "group09.modules.group09_temporal",
    ]
    assert response["status"] == "success"
    assert response["module"] == "group09_temporal"


def test_unsupported_task_is_rejected():
    request = build_request("unknown_task", {}, request_id="TEST_UNKNOWN")

    response = group01_controller.run(request)

    assert response["status"] == "invalid_input"
    assert "Unsupported task" in response["error"]


def test_missing_course_id_is_rejected():
    request = build_request("schedule_class", {}, request_id="TEST_NO_COURSE")

    response = group01_controller.run(request)

    assert response["status"] == "invalid_input"
    assert "course ID" in response["error"]


def test_no_solution_from_module_is_propagated(monkeypatch):
    def no_solution(module_name, task, request):
        return no_solution_response(
            request_id=request["request_id"],
            module=module_name,
            explanation="No route is available.",
        )

    monkeypatch.setattr(group01_controller, "_execute_module", no_solution)
    request = build_request(
        "find_route",
        {
            "start": "Gate",
            "goal": "Library",
            "algorithm": "astar",
            "blocked_edges": [],
        },
        request_id="TEST_NO_SOLUTION",
    )

    response = group01_controller.run(request)

    assert response["status"] == "no_solution"
    assert response["request_id"] == "TEST_NO_SOLUTION"
    assert response["result"]["execution_trace"][0]["status"] == "no_solution"


def test_module_error_keeps_execution_trace(monkeypatch):
    def module_error(module_name, task, request):
        return error_response(
            request_id=request["request_id"],
            module=module_name,
            error="Route module failed.",
        )

    monkeypatch.setattr(group01_controller, "_execute_module", module_error)
    request = build_request(
        "find_route",
        {
            "start": "Gate",
            "goal": "Library",
            "algorithm": "astar",
            "blocked_edges": [],
        },
        request_id="TEST_ERROR_TRACE",
    )

    response = group01_controller.run(request)

    assert response["status"] == "error"
    assert response["error"] == "Route module failed."
    assert response["result"]["task_executed"] is True
    assert response["result"]["execution_trace"][0]["module"] == "group02_search"
    assert response["metrics"]["execution_trace"] == response["result"]["execution_trace"]
