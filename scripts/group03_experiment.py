"""Schedule the shared university week with Group 4 and optimize it with Group 3."""

import argparse
import json
from collections import Counter

from modules.group01_controller import run as dispatch
from modules.group04_scheduler import validate_timetable
from shared.contracts import build_request
from shared.loader import load_environment
from shared.validation import validate_environment

from modules.group03_optimizer import (
    run as optimize,
    validate_assignments,
    calculate_capacity_cost,
    calculate_preference_cost,
    calculate_movement_cost,
    calculate_objective_cost
)


DEFAULT_SEED = 42


def scheduling_payload(environment):
    """Map shared timeslots and resources to Group 4's scheduling contract."""
    return {
        "courses": environment["courses"],
        "rooms": environment["rooms"],
        "lecturers": environment["lecturers"],
        "slots": environment["timeslots"],
        "fixed_assignments": [],
        "algorithm": "mrv_forward_checking",
    }


def check_timetable(assignments, environment, original=None):
    errors = validate_timetable(scheduling_payload(environment), assignments)
    if not errors:
        errors.extend(validate_session_coverage(assignments, environment))
        errors.extend(validate_assignments(assignments, environment, original))
    if errors:
        raise ValueError("Invalid timetable: " + "; ".join(errors))


def generate_feasible_timetable(environment, seed=DEFAULT_SEED):
    """Group 4 is deterministic. Accept seed for older experiment callers."""
    request = build_request("schedule_class", scheduling_payload(environment))
    response = dispatch(request)
    if response["status"] != "success":
        reason = response["error"] or response["explanation"]
        raise RuntimeError(f"Group 4 {response['status']}: {reason}")
    assignments = response["result"]["assignments"]
    check_timetable(assignments, environment)
    return assignments


def validate_session_coverage(
    assignments,
    environment
):
    errors = []

    expected = Counter(
        {
            course["course_id"]:
            course["sessions_per_week"]
            for course in environment["courses"]
        }
    )

    actual = Counter(
        assignment["course_id"]
        for assignment in assignments
    )

    if actual != expected:

        errors.append(
            "Weekly course session counts do not match."
        )

    expected_sessions = Counter(
        (
            request["payload"]["course_id"],
            request["payload"]["session_number"]
        )
        for request in environment["requests"]
    )

    actual_sessions = Counter(
        (
            assignment["course_id"],
            assignment["session_number"]
        )
        for assignment in assignments
    )

    if actual_sessions != expected_sessions:

        errors.append(
            "Required session identities do not match."
        )

    return errors


# ==========================================
# 3. Build Experimental Preferences
# ==========================================

def build_experimental_preferences(environment, *, include_buildings=True):

    preferred_slots = {}

    for request in environment["requests"]:

        payload = request["payload"]

        course_id = payload["course_id"]
        preferred_slot = payload.get("preferred_slot")

        if preferred_slot:

            preferred_slots.setdefault(course_id, [])

            if preferred_slot not in preferred_slots[course_id]:

                preferred_slots[course_id].append(
                    preferred_slot
                )

    if not include_buildings:
        return {"preferred_slots": preferred_slots}

    # Building preferences are synthetic
    # and are used for experimental evaluation.

    return {
        "preferred_slots": preferred_slots,

        "preferred_buildings": {
            "AI501": ["B1"],
            "AI502": ["B1"],
            "AI503": ["B1"],
            "AI504": ["B1"],
            "AI505": ["B1"],
            "CS501": ["B2"],
            "CS502": ["B2"],
            "CS503": ["B3"],
            "CS504": ["B1"],
            "CS505": ["B1"],
            "LAB501": ["B2"],
            "LAB502": ["B2"],
            "LAB503": ["B2"],
            "LAB504": ["B2"],
            "LAB505": ["B2"]
        }
    }


# ==========================================
# 4. Calculate Baseline Objective Costs
# ==========================================

def calculate_baseline_costs(
    assignments,
    environment,
    preferences
):

    capacity_cost = calculate_capacity_cost(
        assignments,
        environment
    )

    preference_cost = calculate_preference_cost(
        assignments,
        environment,
        preferences
    )

    movement_cost = calculate_movement_cost(
        assignments,
        environment
    )

    objective_cost = calculate_objective_cost(
        assignments,
        environment,
        preferences
    )

    print("\nBASELINE OBJECTIVE COSTS")
    print("-" * 65)

    print(f"Capacity cost:   {capacity_cost:.6f}")
    print(f"Preference cost: {preference_cost:.6f}")
    print(f"Movement cost:   {movement_cost:.6f}")

    print("-" * 65)

    print(f"Weighted capacity:   {0.5 * capacity_cost:.6f}")
    print(f"Weighted preference: {0.3 * preference_cost:.6f}")
    print(f"Weighted movement:   {0.2 * movement_cost:.6f}")

    print("-" * 65)

    print(f"Initial objective cost: {objective_cost:.6f}")

    return {
        "capacity_cost": capacity_cost,
        "preference_cost": preference_cost,
        "movement_cost": movement_cost,
        "objective_cost": objective_cost
    }


def optimize_timetable(environment, assignments, seed=DEFAULT_SEED):
    """Run Group 3 and recheck the result against the original Group 4 problem."""
    request = build_request("optimize_allocation", {
        "assignments": assignments,
        "preferences": build_experimental_preferences(environment, include_buildings=False),
        "seed": seed,
    })
    response = optimize(request)
    if response["status"] != "success":
        reason = response["error"] or response["explanation"]
        raise RuntimeError(f"Group 3 {response['status']}: {reason}")
    check_timetable(response["result"]["assignments"], environment, assignments)
    return request, response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true",
                        help="Print the optimizer request and response as JSON.")
    args = parser.parse_args()
    environment = load_environment()
    errors = validate_environment(environment)
    if errors:
        raise ValueError(errors)

    assignments = generate_feasible_timetable(environment)
    request, response = optimize_timetable(environment, assignments)
    if args.json:
        print(json.dumps({"request": request, "response": response}, indent=2))
        return

    result = response["result"]
    print("GROUP 4 SCHEDULE AND GROUP 3 ROOM ALLOCATION")
    print(f"{'Course':<12}{'Session':<10}{'Timeslot':<12}{'Initial':<12}Optimized")
    for before, after in zip(assignments, result["assignments"]):
        print(f"{before['course_id']:<12}{before['session_number']:<10}"
              f"{before['slot_id']:<12}{before['room_id']:<12}{after['room_id']}")
    print(f"Both timetables passed validation for all {len(assignments)} sessions.")
    calculate_baseline_costs(assignments, environment, request["payload"]["preferences"])
    print(f"Best algorithm: {result['best_algorithm']} (seed {result['seed']})")
    print(f"Final objective cost: {result['final_cost']:.6f}")
    print(f"Cost reduction: {result['improvement_percentage']:.2f}%")


if __name__ == "__main__":
    main()
