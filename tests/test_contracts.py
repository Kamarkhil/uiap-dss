import pytest

from shared.contracts import (
    Status,
    REQUEST_FIELDS,
    RESPONSE_FIELDS,
    build_request,
    build_response,
    success_response,
    no_solution_response,
    invalid_input_response,
    error_response
)

from shared.contract_validation import (
    validate_request,
    validate_response
)

from modules.group01_controller import run


# ==========================================
# Shared test fixtures
# ==========================================

@pytest.fixture
def valid_request():

    return build_request(
        request_id="TEST001",
        task="find_route",
        payload={
            "start": "Gate",
            "goal": "Library",
            "algorithm": "astar",
            "blocked_edges": []
        }
    )


@pytest.fixture
def valid_response():

    return success_response(
        request_id="TEST001",
        module="group02_search",
        result={
            "path": ["Gate", "B1", "Library"],
            "total_cost": 90,
            "expanded_nodes": 3
        },
        explanation="Valid route found."
    )


# ==========================================
# Request builder tests
# ==========================================

def test_request_contains_required_fields(
    valid_request
):

    assert all(
        field in valid_request
        for field in REQUEST_FIELDS
    )


def test_valid_request_passes_validation(
    valid_request
):

    assert validate_request(valid_request) == []


def test_automatic_request_id_generation():

    request = build_request(
        task="find_route",
        payload={}
    )

    assert request["request_id"].startswith("REQ-")


def test_generated_request_ids_are_unique():

    first = build_request("find_route", {})
    second = build_request("find_route", {})

    assert (
        first["request_id"]
        != second["request_id"]
    )


def test_default_context():

    request = build_request(
        task="find_route",
        payload={}
    )

    assert request["context"] == {
        "dataset_version": "1.0",
        "simulation": True
    }


# ==========================================
# Invalid request tests
# ==========================================

def test_non_dictionary_request():

    errors = validate_request("invalid")

    assert errors


def test_missing_request_id(valid_request):

    del valid_request["request_id"]

    assert validate_request(valid_request)


def test_missing_task(valid_request):

    del valid_request["task"]

    assert validate_request(valid_request)


def test_missing_payload(valid_request):

    del valid_request["payload"]

    assert validate_request(valid_request)


def test_missing_context(valid_request):

    del valid_request["context"]

    assert validate_request(valid_request)


def test_invalid_request_id(valid_request):

    valid_request["request_id"] = ""

    assert validate_request(valid_request)


def test_invalid_task_type(valid_request):

    valid_request["task"] = 123

    assert validate_request(valid_request)


def test_invalid_payload_type(valid_request):

    valid_request["payload"] = []

    assert validate_request(valid_request)


def test_invalid_context_type(valid_request):

    valid_request["context"] = "invalid"

    assert validate_request(valid_request)


def test_dataset_version_mismatch(valid_request):

    valid_request["context"][
        "dataset_version"
    ] = "2.0"

    errors = validate_request(valid_request)

    assert any(
        "Dataset version mismatch" in error
        for error in errors
    )


def test_invalid_simulation_flag(valid_request):

    valid_request["context"][
        "simulation"
    ] = "true"

    assert validate_request(valid_request)


# ==========================================
# Response builder tests
# ==========================================

def test_response_contains_required_fields(
    valid_response
):

    assert all(
        field in valid_response
        for field in RESPONSE_FIELDS
    )


def test_success_response(valid_response):

    assert valid_response["status"] == "success"
    assert valid_response["error"] is None

    assert validate_response(
        valid_response
    ) == []


def test_no_solution_response():

    response = no_solution_response(
        request_id="TEST002",
        module="group04_scheduler",
        explanation="No suitable room found."
    )

    assert response["status"] == "no_solution"

    assert validate_response(response) == []


def test_invalid_input_response():

    response = invalid_input_response(
        request_id="TEST003",
        module="group01_controller",
        error="Missing course_id."
    )

    assert response["status"] == "invalid_input"

    assert validate_response(response) == []


def test_execution_error_response():

    response = error_response(
        request_id="TEST004",
        module="group02_search",
        error="Module execution failed."
    )

    assert response["status"] == "error"

    assert validate_response(response) == []


def test_invalid_status_builder():

    with pytest.raises(ValueError):

        build_response(
            request_id="TEST005",
            module="group02_search",
            status="completed",
            explanation="Invalid status."
        )


def test_status_enum():

    assert Status.SUCCESS.value == "success"

    assert (
        Status.NO_SOLUTION.value
        == "no_solution"
    )


# ==========================================
# Response validation tests
# ==========================================

def test_missing_response_field(valid_response):

    del valid_response["result"]

    assert validate_response(valid_response)


def test_invalid_response_status(valid_response):

    valid_response["status"] = "completed"

    assert validate_response(valid_response)


def test_response_request_id_mismatch(
    valid_response
):

    errors = validate_response(
        valid_response,
        expected_request_id="WRONG_ID"
    )

    assert errors


def test_response_module_mismatch(
    valid_response
):

    errors = validate_response(
        valid_response,
        expected_module="group04_scheduler"
    )

    assert errors


def test_success_response_with_error(
    valid_response
):

    valid_response["error"] = "Unexpected failure."

    assert validate_response(valid_response)


def test_invalid_response_result_type(
    valid_response
):

    valid_response["result"] = []

    assert validate_response(valid_response)


def test_error_response_without_details():

    response = build_response(
        request_id="TEST006",
        module="group02_search",
        status=Status.ERROR,
        explanation="Module failed."
    )

    assert validate_response(response)


# ==========================================
# Controller contract integration tests
# ==========================================

def test_controller_accepts_valid_contract(
    valid_request
):

    response = run(valid_request)

    assert response["status"] == "success"

    assert response["result"][
        "contract_valid"
    ] is True

    assert response["result"][
        "task_executed"
    ] is False

    assert validate_response(
        response,
        expected_request_id="TEST001",
        expected_module="group01_controller"
    ) == []


def test_controller_rejects_missing_payload(
    valid_request
):

    del valid_request["payload"]

    response = run(valid_request)

    assert response["status"] == "invalid_input"

    assert response["request_id"] == "TEST001"

    assert validate_response(response) == []


def test_controller_rejects_non_dictionary():

    response = run(None)

    assert response["status"] == "invalid_input"

    assert response["request_id"] is None

    assert validate_response(response) == []