
"""
Group 3 - Resource Allocation Optimizer Tests.

University Intelligent Academic Planning
and Decision Support System (UIAP-DSS).
"""

import pytest

from copy import deepcopy

from shared.loader import load_environment
from shared.contracts import build_request
from shared.contract_validation import validate_response

from scripts.group03_experiment import (
    check_timetable,
    generate_feasible_timetable,
    optimize_timetable,
)

from modules.group03_optimizer import (
    hill_climbing,
    simulated_annealing,
    compare_algorithms,
    validate_assignments,
    generate_swap_neighbors,
    generate_neighbors,
    run
)


# ==========================================
# Shared Test Fixtures
# ==========================================

@pytest.fixture
def environment():
    return load_environment()


@pytest.fixture
def inefficient_assignments():
    return [
        {
            "course_id": "AI501",
            "room_id": "R101",
            "slot_id": "MON_09"
        },
        {
            "course_id": "AI501",
            "room_id": "R201",
            "slot_id": "MON_11"
        }
    ]


@pytest.fixture
def preferences():
    return {
        "preferred_buildings": {
            "AI501": ["B1"]
        }
    }


# ==========================================
# T1 - Inefficient Feasible Timetable
# ==========================================

@pytest.mark.parametrize(
    "algorithm",
    [hill_climbing, simulated_annealing]
)
def test_t1_inefficient_timetable(
    algorithm,
    environment,
    inefficient_assignments,
    preferences
):
    original = deepcopy(inefficient_assignments)

    assert not validate_assignments(
        original, environment
    )

    result = algorithm(
        inefficient_assignments,
        environment,
        preferences,
        seed=42
    )

    assert result["final_cost"] <= result["initial_cost"]

    assert not validate_assignments(
        result["assignments"],
        environment,
        original
    )

    assert inefficient_assignments == original


# ==========================================
# T2 - Already Optimized Timetable
# ==========================================

@pytest.mark.parametrize(
    "algorithm",
    [hill_climbing, simulated_annealing]
)
def test_t2_already_optimized(
    algorithm,
    environment,
    preferences
):
    assignments = [
        {
            "course_id": "AI501",
            "room_id": "R102",
            "slot_id": "MON_09"
        },
        {
            "course_id": "AI501",
            "room_id": "R102",
            "slot_id": "MON_11"
        }
    ]

    result = algorithm(
        assignments,
        environment,
        preferences,
        seed=42
    )

    assert result["initial_cost"] == pytest.approx(0.0)
    assert result["final_cost"] == pytest.approx(0.0)

    assert not validate_assignments(
        result["assignments"],
        environment,
        assignments
    )


# ==========================================
# T3 - Invalid Room Swap Rejection
# ==========================================

def test_t3_invalid_room_swap(environment):

    assignments = [
        {
            "course_id": "AI501",
            "room_id": "R102",
            "slot_id": "MON_09"
        },
        {
            "course_id": "AI502",
            "room_id": "R101",
            "slot_id": "MON_09"
        }
    ]

    assert not validate_assignments(
        assignments, environment
    )

    invalid_swap = deepcopy(assignments)

    invalid_swap[0]["room_id"] = "R101"
    invalid_swap[1]["room_id"] = "R102"

    errors = validate_assignments(
        invalid_swap, environment
    )

    assert any("RULE001" in error for error in errors)

    neighbors = generate_swap_neighbors(
        assignments, environment
    )

    assert len(neighbors) == 0
    assert invalid_swap not in neighbors


# ==========================================
# T4 - Fixed Seed Reproducibility
# ==========================================

@pytest.mark.parametrize(
    "algorithm",
    [hill_climbing, simulated_annealing]
)
def test_t4_reproducibility(
    algorithm,
    environment,
    inefficient_assignments,
    preferences
):
    first = algorithm(
        inefficient_assignments,
        environment,
        preferences,
        seed=42
    )

    second = algorithm(
        inefficient_assignments,
        environment,
        preferences,
        seed=42
    )

    assert first["assignments"] == second["assignments"]

    assert first["final_cost"] == second["final_cost"]

    assert first["iterations"] == second["iterations"]

    assert first["cost_history"] == second["cost_history"]

    assert first["improvements"] == second["improvements"]


# ==========================================
# T5 - Group 4 scheduler integration
# ==========================================

def test_t5_group04_to_group03(environment):
    # Exercise the full optimizer on one real course to keep the unit suite fast.
    environment["courses"] = [
        c for c in environment["courses"] if c["course_id"] == "AI501"
    ]
    environment["requests"] = [
        r for r in environment["requests"] if r["payload"]["course_id"] == "AI501"
    ]
    assignments = generate_feasible_timetable(environment)
    original = deepcopy(assignments)
    request, response = optimize_timetable(environment, assignments)

    assert len(assignments) == 2
    assert assignments == original
    assert request["payload"]["assignments"] == original
    assert request["payload"]["preferences"]["preferred_slots"] == {
        "AI501": ["MON_09", "MON_11"]
    }
    assert validate_response(
        response,
        expected_request_id=request["request_id"],
        expected_module="group03_optimizer",
    ) == []
    assert response["status"] == "success"
    result = response["result"]
    assert result["final_cost"] <= result["initial_cost"]
    assert [s["slot_id"] for s in result["assignments"]] == [
        s["slot_id"] for s in original
    ]


def test_group04_shared_week(environment):
    assignments = generate_feasible_timetable(environment)
    assert len(assignments) == len(environment["requests"])
    assert not validate_assignments(assignments, environment)
    with pytest.raises(ValueError, match="Missing session"):
        check_timetable(assignments[:-1], environment)


def test_group04_no_solution(environment):
    for room in environment["rooms"]:
        room["status"] = "unavailable"
    with pytest.raises(RuntimeError, match="Group 4 no_solution"):
        generate_feasible_timetable(environment)


# ==========================================
# Additional Test - Invalid Input
# ==========================================

def test_invalid_input():

    request = build_request(
        task="optimize_allocation",
        payload={
            "assignments": [],
            "preferences": {},
            "seed": 42
        }
    )

    response = run(request)

    assert response["status"] == "invalid_input"
    assert response["error"] is not None


# ==========================================
# Additional Test - Infeasible Timetable
# ==========================================

def test_infeasible_timetable():

    request = build_request(
        task="optimize_allocation",
        payload={
            "assignments": [
                {
                    "course_id": "AI501",
                    "room_id": "R303",
                    "slot_id": "MON_09"
                }
            ],
            "preferences": {},
            "seed": 42
        }
    )

    response = run(request)

    assert response["status"] == "invalid_input"


# ==========================================
# Additional Test - Fixed Assignment
# ==========================================

def test_fixed_assignment(environment):

    assignments = [
        {
            "course_id": "AI501",
            "room_id": "R103",
            "slot_id": "MON_09",
            "fixed": True
        },
        {
            "course_id": "AI502",
            "room_id": "R101",
            "slot_id": "MON_09"
        }
    ]

    original = deepcopy(assignments)

    neighbors = generate_neighbors(
        assignments, environment
    )

    assert len(neighbors) > 0

    for neighbor in neighbors:

        assert neighbor[0] == original[0]

        assert not validate_assignments(
            neighbor,
            environment,
            original
        )

    assert assignments == original


# ==========================================
# Additional Test - Algorithm Comparison
# ==========================================

def test_algorithm_comparison(
    environment,
    inefficient_assignments,
    preferences
):
    result = compare_algorithms(
        inefficient_assignments,
        environment,
        preferences,
        seed=42
    )

    hc_cost = result["hill_climbing"]["final_cost"]

    sa_cost = result["simulated_annealing"]["final_cost"]

    assert result["final_cost"] == min(hc_cost, sa_cost)

    assert result["final_cost"] <= result["initial_cost"]

    assert not validate_assignments(
        result["best_assignments"],
        environment,
        inefficient_assignments
    )
