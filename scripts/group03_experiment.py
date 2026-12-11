
"""
Group 3 - Experimental Evaluation
Resource Allocation Optimizer

University Intelligent Academic Planning
and Decision Support System (UIAP-DSS).

This script generates a temporary feasible timetable
for experimental evaluation of Hill Climbing
and Simulated Annealing.

Note:
This is not the actual Group 4 scheduler.
"""

import random

from collections import Counter
from copy import deepcopy

from shared.loader import load_environment
from shared.validation import validate_environment

from modules.group03_optimizer import (
    validate_assignments,
    calculate_capacity_cost,
    calculate_preference_cost,
    calculate_movement_cost,
    calculate_objective_cost
)


DEFAULT_SEED = 42


# ==========================================
# 1. Generate Feasible Experimental Timetable
# ==========================================

def generate_feasible_timetable(
    environment,
    seed=DEFAULT_SEED
):
    rng = random.Random(seed)

    assignments = []

    courses = {
        course["course_id"]: course
        for course in environment["courses"]
    }

    available_rooms = [
        room
        for room in environment["rooms"]
        if room["status"] == "available"
    ]

    requests = deepcopy(environment["requests"])

    # Prioritize courses with more equipment
    # requirements and larger enrollment.
    requests.sort(
        key=lambda request: (
            len(
                courses[
                    request["payload"]["course_id"]
                ]["required_equipment"]
            ),
            courses[
                request["payload"]["course_id"]
            ]["enrollment"]
        ),
        reverse=True
    )

    for request in requests:

        payload = request["payload"]

        course_id = payload["course_id"]
        session_number = payload["session_number"]
        preferred_slot = payload.get("preferred_slot")

        candidates = []

        for slot in environment["timeslots"]:

            for room in available_rooms:

                candidate = {
                    "course_id": course_id,
                    "session_number": session_number,
                    "room_id": room["room_id"],
                    "slot_id": slot["slot_id"]
                }

                trial = assignments + [candidate]

                errors = validate_assignments(
                    trial,
                    environment
                )

                if not errors:
                    candidates.append(candidate)

        if not candidates:

            raise RuntimeError(
                f"No feasible allocation found for "
                f"{course_id}, session {session_number}."
            )

        # Prefer the requested timeslot where feasible.
        preferred_candidates = [
            candidate
            for candidate in candidates
            if candidate["slot_id"] == preferred_slot
        ]

        if preferred_candidates:
            selected = rng.choice(preferred_candidates)
        else:
            selected = rng.choice(candidates)

        assignments.append(selected)

    return assignments


# ==========================================
# 2. Validate Complete Session Coverage
# ==========================================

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

def build_experimental_preferences(environment):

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


# ==========================================
# 5. Main Experimental Entry Point
# ==========================================

def main():

    environment = load_environment()

    environment_errors = validate_environment(
        environment
    )

    if environment_errors:
        raise ValueError(environment_errors)

    print("=" * 65)
    print("GROUP 3 - EXPERIMENTAL TIMETABLE")
    print("=" * 65)

    assignments = generate_feasible_timetable(
        environment,
        seed=DEFAULT_SEED
    )

    # Display dataset summary.

    print("\nDATASET SUMMARY")
    print("-" * 65)

    print("Courses:", len(environment["courses"]))
    print("Rooms:", len(environment["rooms"]))
    print("Lecturers:", len(environment["lecturers"]))
    print("Timeslots:", len(environment["timeslots"]))
    print("Required sessions:", len(environment["requests"]))
    print("Generated assignments:", len(assignments))
    print("Random seed:", DEFAULT_SEED)

    # Display generated timetable.

    print("\nGENERATED TIMETABLE")
    print("-" * 65)

    print(
        f"{'Course':<12}"
        f"{'Session':<12}"
        f"{'Room':<12}"
        f"{'Timeslot':<12}"
    )

    print("-" * 65)

    for assignment in assignments:

        print(
            f"{assignment['course_id']:<12}"
            f"{assignment['session_number']:<12}"
            f"{assignment['room_id']:<12}"
            f"{assignment['slot_id']:<12}"
        )

    # Validate hard constraints.

    hard_errors = validate_assignments(
        assignments,
        environment
    )

    # Validate all required weekly sessions.

    coverage_errors = validate_session_coverage(
        assignments,
        environment
    )

    # Verify reproducibility.

    repeated_assignments = generate_feasible_timetable(
        environment,
        seed=DEFAULT_SEED
    )

    reproducible = assignments == repeated_assignments

    # Display validation results.

    print("\nVALIDATION RESULTS")
    print("-" * 65)

    print("Hard constraint violations:", len(hard_errors))
    print("Session coverage errors:", len(coverage_errors))

    print(
        "Hard constraint validation:",
        "PASS" if not hard_errors else "FAIL"
    )

    print(
        "Session coverage validation:",
        "PASS" if not coverage_errors else "FAIL"
    )

    print(
        "Fixed seed reproducibility:",
        "PASS" if reproducible else "FAIL"
    )

    if hard_errors or coverage_errors:

        for error in hard_errors + coverage_errors:
            print(error)

        raise RuntimeError("Timetable validation failed.")

    if not reproducible:
        raise RuntimeError("Reproducibility test failed.")

    print("\n" + "=" * 65)
    print("EXPERIMENTAL TIMETABLE GENERATION: PASS")
    print("=" * 65)

    # ======================================
    # Step 37.4.4 - Build Preferences
    # ======================================

    preferences = build_experimental_preferences(
        environment
    )

    # Calculate baseline objective costs.

    baseline = calculate_baseline_costs(
        assignments,
        environment,
        preferences
    )

    print("\n" + "=" * 65)
    print("BASELINE OBJECTIVE CALCULATION: COMPLETE")
    print("=" * 65)


# ==========================================
# 6. Execute Main Function
# ==========================================

if __name__ == "__main__":
    main()
