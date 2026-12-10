from modules import group01_controller
from shared.contracts import build_request, error_response, no_solution_response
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
    assert response["result"]["mock"] is True
    assert [entry["module"] for entry in response["result"]["execution_trace"]] == [
        "group04_scheduler",
        "group03_optimizer",
        "group10_utility",
    ]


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
