"""
Group 3 - Resource Allocation Optimizer
University Intelligent Academic Planning
and Decision Support System (UIAP-DSS).

Algorithms:
    1. Hill Climbing
    2. Simulated Annealing

Algorithm concepts based on AIMA Python.
"""

import math
import random
import time

from copy import deepcopy

from shared.loader import load_environment
from shared.validation import validate_environment
from shared.contract_validation import validate_request

from shared.contracts import (
    success_response,
    no_solution_response,
    invalid_input_response,
    error_response
)


# ==========================================
# Module constants
# ==========================================

MODULE_NAME = "group03_optimizer"
TASK_NAME = "optimize_allocation"

DEFAULT_SEED = 42
# ==========================================
# Input validation
# ==========================================

def validate_optimizer_input(input_data: dict) -> list[str]:
    """
    Validate the standard request and Group 3 payload.

    An empty list indicates valid input structure.
    """

    errors = validate_request(input_data)

    if errors:
        return errors

    # Validate task name.

    if input_data["task"] != TASK_NAME:
        errors.append(
            f"Unsupported task: {input_data['task']}"
        )

    payload = input_data["payload"]

    # Check required payload fields.

    required_fields = (
        "assignments",
        "preferences",
        "seed"
    )

    for field in required_fields:
        if field not in payload:
            errors.append(
                f"Missing required payload field: {field}"
            )

    if errors:
        return errors

    # Validate assignments.

    assignments = payload["assignments"]

    if not isinstance(assignments, list):
        errors.append(
            "assignments must be a list."
        )

    elif not assignments:
        errors.append(
            "assignments must not be empty."
        )

    else:
        for index, assignment in enumerate(assignments):

            if not isinstance(assignment, dict):
                errors.append(
                    f"Assignment {index} must be a dictionary."
                )
                continue

            for field in ("course_id", "room_id", "slot_id"):

                value = assignment.get(field)

                if not isinstance(value, str) or not value.strip():
                    errors.append(
                        f"Assignment {index}: invalid {field}."
                    )

    # Validate preferences.

    if not isinstance(payload["preferences"], dict):
        errors.append(
            "preferences must be a dictionary."
        )

    # Validate random seed.

    if type(payload["seed"]) is not int:
        errors.append(
            "seed must be an integer."
        )

    return errors
# ==========================================
# Hard constraint validation
# ==========================================

def validate_assignments(
    assignments: list,
    environment: dict,
    original_assignments: list | None = None
) -> list[str]:
    """
    Validate timetable assignments against hard constraints.

    An empty list indicates a feasible allocation
    under the implemented constraints.
    """

    errors = []

    # Build lookup dictionaries.

    rooms = {
        room["room_id"]: room
        for room in environment["rooms"]
    }

    courses = {
        course["course_id"]: course
        for course in environment["courses"]
    }

    lecturers = {
        lecturer["lecturer_id"]: lecturer
        for lecturer in environment["lecturers"]
    }

    slots = {
        slot["slot_id"]
        for slot in environment["timeslots"]
    }

    occupied_rooms = set()
    occupied_lecturers = set()

    for index, assignment in enumerate(assignments):

        course_id = assignment.get("course_id")
        room_id = assignment.get("room_id")
        slot_id = assignment.get("slot_id")

        # Validate entity references.

        if course_id not in courses:
            errors.append(f"Unknown course: {course_id}")
            continue

        if room_id not in rooms:
            errors.append(f"Unknown room: {room_id}")
            continue

        if slot_id not in slots:
            errors.append(f"Unknown timeslot: {slot_id}")
            continue

        course = courses[course_id]
        room = rooms[room_id]

        lecturer_id = course["lecturer_id"]
        lecturer = lecturers[lecturer_id]

        # RULE001: Room capacity.

        if room["capacity"] < course["enrollment"]:
            errors.append(
                f"RULE001: Insufficient capacity "
                f"for {course_id} in {room_id}."
            )

        # RULE002: Equipment requirements.

        required = set(course["required_equipment"])
        available = set(room["equipment"])

        if not required.issubset(available):
            errors.append(
                f"RULE002: Missing equipment "
                f"for {course_id} in {room_id}."
            )

        # RULE003: Room conflicts.

        room_key = (room_id, slot_id)

        if room_key in occupied_rooms:
            errors.append(
                f"RULE003: Room conflict "
                f"in {room_id} at {slot_id}."
            )

        occupied_rooms.add(room_key)

        # RULE004: Lecturer conflicts.

        lecturer_key = (lecturer_id, slot_id)

        if lecturer_key in occupied_lecturers:
            errors.append(
                f"RULE004: Lecturer conflict "
                f"for {lecturer_id} at {slot_id}."
            )

        occupied_lecturers.add(lecturer_key)

        # RULE005: Room availability.

        if room["status"] != "available":
            errors.append(
                f"RULE005: Room {room_id} is unavailable."
            )

        # RULE006: Lecturer availability.

        if slot_id not in lecturer["available_slots"]:
            errors.append(
                f"RULE006: Lecturer {lecturer_id} "
                f"is unavailable at {slot_id}."
            )

        # RULE007: Accessibility.

        if (
            assignment.get("requires_accessibility", False)
            and not room["accessible"]
        ):
            errors.append(
                f"RULE007: Room {room_id} is not accessible."
            )

    # RULE008: Fixed assignments and preservation
    # of original assignment identities.

    if original_assignments is not None:

        if len(assignments) != len(original_assignments):
            errors.append(
                "Assignment count has changed."
            )

        else:
            for index, original in enumerate(
                original_assignments
            ):

                current = assignments[index]

                # Preserve all fields except room and slot.

                original_identity = {
                    key: value
                    for key, value in original.items()
                    if key not in ("room_id", "slot_id")
                }

                current_identity = {
                    key: value
                    for key, value in current.items()
                    if key not in ("room_id", "slot_id")
                }

                if original_identity != current_identity:
                    errors.append(
                        f"Assignment {index}: identity changed."
                    )

                if original.get("fixed", False):
                    if current != original:
                        errors.append(
                            f"RULE008: Fixed assignment "
                            f"{index} was modified."
                        )

    return errors
# ==========================================
# Objective function weights
# ==========================================

CAPACITY_WEIGHT = 0.5
PREFERENCE_WEIGHT = 0.3
MOVEMENT_WEIGHT = 0.2


# ==========================================
# Room capacity cost
# ==========================================

def calculate_capacity_cost(
    assignments: list,
    environment: dict
) -> float:
    """
    Calculate the normalized unused room capacity.

    Lower cost indicates better room utilization.
    Assumes assignments are feasible.
    """

    if not assignments:
        return 0.0

    rooms = {
        room["room_id"]: room
        for room in environment["rooms"]
    }

    courses = {
        course["course_id"]: course
        for course in environment["courses"]
    }

    total_cost = 0.0

    for assignment in assignments:

        room = rooms[assignment["room_id"]]
        course = courses[assignment["course_id"]]

        capacity = room["capacity"]
        enrollment = course["enrollment"]

        unused_capacity = capacity - enrollment

        cost = unused_capacity / capacity

        total_cost += cost

    return total_cost / len(assignments)
# ==========================================
# Preference cost
# ==========================================

def calculate_preference_cost(
    assignments: list,
    environment: dict,
    preferences: dict
) -> float:
    """
    Calculate normalized preference violations.

    Lower cost indicates better preference satisfaction.
    Assumes assignments are feasible.
    """

    rooms = {
        room["room_id"]: room
        for room in environment["rooms"]
    }

    preferred_slots = preferences.get(
        "preferred_slots", {}
    )

    preferred_buildings = preferences.get(
        "preferred_buildings", {}
    )

    total_preferences = 0
    violations = 0

    for assignment in assignments:

        course_id = assignment["course_id"]
        room_id = assignment["room_id"]
        slot_id = assignment["slot_id"]

        building = rooms[room_id]["building"]

        # Check preferred timeslot.

        if course_id in preferred_slots:

            total_preferences += 1

            if slot_id not in preferred_slots[course_id]:
                violations += 1

        # Check preferred building.

        if course_id in preferred_buildings:

            total_preferences += 1

            if building not in preferred_buildings[course_id]:
                violations += 1

    if total_preferences == 0:
        return 0.0

    return violations / total_preferences
# ==========================================
# Campus shortest path distance
# ==========================================

from heapq import heappush, heappop


def shortest_path_distance(
    source: str,
    target: str,
    environment: dict
) -> float:
    """
    Calculate the shortest campus travel distance
    using Dijkstra's algorithm.
    """

    graph = environment["campus_graph"]

    adjacency = {
        node["node_id"]: []
        for node in graph["nodes"]
    }

    if source not in adjacency or target not in adjacency:
        raise ValueError("Unknown campus node.")

    if source == target:
        return 0.0

    # Build an undirected weighted graph.

    for edge in graph["edges"]:

        a = edge["source"]
        b = edge["target"]
        cost = edge["cost"]

        adjacency[a].append((b, cost))
        adjacency[b].append((a, cost))

    # Initialize Dijkstra's algorithm.

    distances = {
        node: math.inf
        for node in adjacency
    }

    distances[source] = 0.0

    queue = [(0.0, source)]

    while queue:

        distance, current = heappop(queue)

        if distance > distances[current]:
            continue

        if current == target:
            return distance

        for neighbor, weight in adjacency[current]:

            new_distance = distance + weight

            if new_distance < distances[neighbor]:

                distances[neighbor] = new_distance

                heappush(
                    queue,
                    (new_distance, neighbor)
                )

    return math.inf
# ==========================================
# Normalized movement cost
# ==========================================

def calculate_movement_cost(
    assignments: list,
    environment: dict
) -> float:
    """
    Calculate normalized lecturer movement cost
    between consecutive classes on the same day.

    Assumes assignments are feasible.
    """

    rooms = {
        room["room_id"]: room
        for room in environment["rooms"]
    }

    courses = {
        course["course_id"]: course
        for course in environment["courses"]
    }

    slots = {
        slot["slot_id"]: slot
        for slot in environment["timeslots"]
    }

    # Collect classroom buildings.

    buildings = sorted({
        room["building"]
        for room in environment["rooms"]
    })

    # Calculate shortest distances between buildings.

    distances = {}

    for source in buildings:
        for target in buildings:

            distance = shortest_path_distance(
                source,
                target,
                environment
            )

            if not math.isfinite(distance):
                raise ValueError(
                    f"No campus path: {source} -> {target}"
                )

            distances[(source, target)] = distance

    max_distance = max(
        distances.values(),
        default=0.0
    )

    if max_distance == 0:
        return 0.0

    # Group assignments by lecturer and day.

    lecturer_schedules = {}

    for assignment in assignments:

        course = courses[assignment["course_id"]]
        room = rooms[assignment["room_id"]]
        slot = slots[assignment["slot_id"]]

        key = (
            course["lecturer_id"],
            slot["day"]
        )

        lecturer_schedules.setdefault(
            key, []
        ).append({
            "start": slot["start"],
            "building": room["building"]
        })

    total_distance = 0.0
    transitions = 0

    # Calculate travel between consecutive classes.

    for schedule in lecturer_schedules.values():

        schedule.sort(
            key=lambda item: item["start"]
        )

        for index in range(len(schedule) - 1):

            source = schedule[index]["building"]

            target = schedule[index + 1]["building"]

            total_distance += distances[
                (source, target)
            ]

            transitions += 1

    if transitions == 0:
        return 0.0

    return total_distance / (
        transitions * max_distance
    )
# ==========================================
# Combined objective function
# ==========================================

def calculate_objective_cost(
    assignments: list,
    environment: dict,
    preferences: dict
) -> float:
    """
    Calculate the weighted objective cost.

    Components:
        Capacity cost:   50%
        Preference cost: 30%
        Movement cost:   20%

    Lower cost indicates a better allocation.
    """

    # Reject infeasible assignments.

    errors = validate_assignments(
        assignments,
        environment
    )

    if errors:
        return math.inf

    # Calculate individual cost components.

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

    # Calculate weighted objective cost.

    total_cost = (
        CAPACITY_WEIGHT * capacity_cost
        + PREFERENCE_WEIGHT * preference_cost
        + MOVEMENT_WEIGHT * movement_cost
    )

    return total_cost
# ==========================================
# Neighbor generation - Room reassignment
# ==========================================

def generate_reassignment_neighbors(
    assignments: list,
    environment: dict
) -> list:
    """
    Generate feasible neighbors by assigning
    a course to a different room.

    Preserves:
        - Course identities
        - Original timeslots
        - Fixed assignments
        - All hard constraints
        - Original timetable
    """

    neighbors = []

    available_rooms = [
        room["room_id"]
        for room in environment["rooms"]
        if room["status"] == "available"
    ]

    for index, assignment in enumerate(assignments):

        # Do not modify fixed assignments.

        if assignment.get("fixed", False):
            continue

        current_room = assignment["room_id"]

        for new_room in available_rooms:

            # Skip the current room.

            if new_room == current_room:
                continue

            # Create an independent timetable copy.

            candidate = deepcopy(assignments)

            # Reassign the selected room.

            candidate[index]["room_id"] = new_room

            # Validate all hard constraints.

            errors = validate_assignments(
                candidate,
                environment,
                assignments
            )

            # Accept only feasible neighbors.

            if not errors:
                neighbors.append(candidate)

    return neighbors
# ==========================================
# Neighbor generation - Room swapping
# ==========================================

def generate_swap_neighbors(
    assignments: list,
    environment: dict
) -> list:
    """
    Generate feasible neighbors by swapping
    rooms between two assignments.

    Preserves:
        - Course identities
        - Original timeslots
        - Fixed assignments
        - All hard constraints
        - Original timetable
    """

    neighbors = []

    for i in range(len(assignments)):

        # Skip fixed assignments.

        if assignments[i].get("fixed", False):
            continue

        for j in range(i + 1, len(assignments)):

            # Skip fixed assignments.

            if assignments[j].get("fixed", False):
                continue

            # Get the current rooms.

            room_i = assignments[i]["room_id"]
            room_j = assignments[j]["room_id"]

            # Skip assignments using the same room.

            if room_i == room_j:
                continue

            # Create an independent timetable copy.

            candidate = deepcopy(assignments)

            # Swap the rooms.

            candidate[i]["room_id"] = room_j
            candidate[j]["room_id"] = room_i

            # Validate all hard constraints.

            errors = validate_assignments(
                candidate,
                environment,
                assignments
            )

            # Accept only feasible neighbors.

            if not errors:
                neighbors.append(candidate)

    return neighbors
# ==========================================
# Combined neighbor generation
# ==========================================

def generate_neighbors(
    assignments: list,
    environment: dict
) -> list:
    """
    Generate all unique feasible neighbors
    using room reassignment and room swapping.

    Preserves all implemented hard constraints.
    """

    # Generate room reassignment neighbors.

    reassignment_neighbors = (
        generate_reassignment_neighbors(
            assignments,
            environment
        )
    )

    # Generate room swap neighbors.

    swap_neighbors = generate_swap_neighbors(
        assignments,
        environment
    )

    # Combine both types of neighbors.

    all_neighbors = (
        reassignment_neighbors + swap_neighbors
    )

    # Remove duplicate neighbors.

    unique_neighbors = []
    seen = set()

    for neighbor in all_neighbors:

        signature = tuple(
            (
                assignment["course_id"],
                assignment["room_id"],
                assignment["slot_id"]
            )
            for assignment in neighbor
        )

        if signature not in seen:

            seen.add(signature)
            unique_neighbors.append(neighbor)

    return unique_neighbors
# ==========================================
# Hill Climbing Algorithm
# ==========================================

def hill_climbing(
    assignments: list,
    environment: dict,
    preferences: dict,
    seed: int = DEFAULT_SEED,
    max_iterations: int = 1000
) -> dict:
    """
    Optimize a feasible timetable using
    steepest-descent Hill Climbing.

    Based on AIMA Python local search concepts,
    adapted for objective cost minimization.
    """

    start_time = time.perf_counter()

    # Initialize reproducible random generator.

    rng = random.Random(seed)

    # Validate the initial timetable.

    errors = validate_assignments(
        assignments,
        environment
    )

    if errors:
        raise ValueError(
            "Initial timetable is infeasible: "
            + "; ".join(errors)
        )

    # Preserve the original timetable.

    current = deepcopy(assignments)

    initial_cost = calculate_objective_cost(
        current,
        environment,
        preferences
    )

    current_cost = initial_cost

    iterations = 0
    improvements = 0

    cost_history = [initial_cost]

    termination_reason = "iteration_limit"

    # Main optimization loop.

    for _ in range(max_iterations):

        iterations += 1

        # Generate feasible neighbors.

        neighbors = generate_neighbors(
            current,
            environment
        )

        if not neighbors:

            termination_reason = "no_neighbors"
            break

        # Evaluate all feasible neighbors.

        evaluated_neighbors = [
            (
                calculate_objective_cost(
                    neighbor,
                    environment,
                    preferences
                ),
                neighbor
            )
            for neighbor in neighbors
        ]

        # Find the lowest neighbor cost.

        best_cost = min(
            cost
            for cost, _ in evaluated_neighbors
        )

        # Stop when no improvement exists.

        if best_cost >= current_cost - 1e-12:

            termination_reason = "local_optimum"
            break

        # Collect equally good neighbors.

        best_neighbors = [
            neighbor
            for cost, neighbor in evaluated_neighbors
            if abs(cost - best_cost) <= 1e-12
        ]

        # Random tie-breaking with fixed seed.

        current = deepcopy(
            rng.choice(best_neighbors)
        )

        current_cost = calculate_objective_cost(
            current,
            environment,
            preferences
        )

        improvements += 1

        cost_history.append(current_cost)

    # Validate the final allocation.

    final_errors = validate_assignments(
        current,
        environment,
        assignments
    )

    if final_errors:
        raise RuntimeError(
            "Hill Climbing produced an invalid allocation."
        )

    # Calculate execution time.

    runtime_ms = (
        time.perf_counter() - start_time
    ) * 1000

    # Return optimization results.

    return {
        "algorithm": "Hill Climbing",
        "assignments": current,
        "initial_cost": initial_cost,
        "final_cost": current_cost,
        "cost_reduction": initial_cost - current_cost,
        "iterations": iterations,
        "improvements": improvements,
        "runtime_ms": runtime_ms,
        "seed": seed,
        "cost_history": cost_history,
        "termination_reason": termination_reason
    }
# ==========================================
# Simulated Annealing - Cooling Schedule
# ==========================================

def exponential_schedule(
    iteration: int,
    initial_temperature: float = 0.05,
    cooling_rate: float = 0.005,
    limit: int = 1000
) -> float:
    """
    Calculate the exponential cooling temperature.

    Based on AIMA Python's exponential
    schedule concept.
    """

    if iteration >= limit:
        return 0.0

    return initial_temperature * math.exp(
        -cooling_rate * iteration
    )
# ==========================================
# Simulated Annealing - Acceptance Probability
# ==========================================

def acceptance_probability(
    current_cost: float,
    candidate_cost: float,
    temperature: float
) -> float:
    """
    Calculate the probability of accepting
    a candidate solution.

    Adapted for objective cost minimization.
    """

    # Calculate the cost difference.

    delta_cost = candidate_cost - current_cost

    # Always accept better or equal solutions.

    if delta_cost <= 0:
        return 1.0

    # Reject worse solutions at zero temperature.

    if temperature <= 0:
        return 0.0

    # Calculate probability for worse solutions.

    return math.exp(
        -delta_cost / temperature
    )
# ==========================================
# Simulated Annealing Algorithm
# ==========================================

def simulated_annealing(
    assignments: list,
    environment: dict,
    preferences: dict,
    seed: int = DEFAULT_SEED,
    max_iterations: int = 1000,
    initial_temperature: float = 0.05,
    cooling_rate: float = 0.005
) -> dict:
    """
    Optimize a feasible timetable using
    Simulated Annealing.

    Based on AIMA Python local search concepts,
    adapted for objective cost minimization.
    """

    start_time = time.perf_counter()

    # Initialize reproducible random generator.

    rng = random.Random(seed)

    # Validate the initial timetable.

    errors = validate_assignments(
        assignments,
        environment
    )

    if errors:
        raise ValueError(
            "Initial timetable is infeasible: "
            + "; ".join(errors)
        )

    # Initialize current solution.

    current = deepcopy(assignments)

    initial_cost = calculate_objective_cost(
        current,
        environment,
        preferences
    )

    current_cost = initial_cost

    # Initialize best solution.

    best = deepcopy(current)
    best_cost = current_cost

    # Initialize performance counters.

    iterations = 0
    improvements = 0
    accepted_moves = 0
    accepted_worse_moves = 0
    rejected_moves = 0

    cost_history = [initial_cost]
    best_cost_history = [initial_cost]
    temperature_history = []

    termination_reason = "iteration_limit"

    # Main optimization loop.

    for iteration in range(max_iterations):

        # Calculate current temperature.

        temperature = exponential_schedule(
            iteration,
            initial_temperature,
            cooling_rate,
            max_iterations
        )

        if temperature <= 0:

            termination_reason = "zero_temperature"
            break

        iterations += 1

        temperature_history.append(temperature)

        # Generate feasible neighbors.

        neighbors = generate_neighbors(
            current,
            environment
        )

        if not neighbors:

            termination_reason = "no_neighbors"
            break

        # Select a random feasible neighbor.

        candidate = rng.choice(neighbors)

        candidate_cost = calculate_objective_cost(
            candidate,
            environment,
            preferences
        )

        # Calculate acceptance probability.

        probability = acceptance_probability(
            current_cost,
            candidate_cost,
            temperature
        )

        # Decide whether to accept the candidate.

        if rng.random() < probability:

            accepted_moves += 1

            if candidate_cost > current_cost:

                accepted_worse_moves += 1

            current = deepcopy(candidate)
            current_cost = candidate_cost

            # Update best solution.

            if current_cost < best_cost:

                best = deepcopy(current)
                best_cost = current_cost

                improvements += 1

        else:

            rejected_moves += 1

        # Record optimization history.

        cost_history.append(current_cost)
        best_cost_history.append(best_cost)

    # Validate the best allocation.

    final_errors = validate_assignments(
        best,
        environment,
        assignments
    )

    if final_errors:
        raise RuntimeError(
            "Simulated Annealing produced "
            "an invalid allocation."
        )

    # Calculate execution time.

    runtime_ms = (
        time.perf_counter() - start_time
    ) * 1000

    # Return optimization results.

    return {
        "algorithm": "Simulated Annealing",
        "assignments": best,
        "initial_cost": initial_cost,
        "final_cost": best_cost,
        "cost_reduction": initial_cost - best_cost,
        "iterations": iterations,
        "improvements": improvements,
        "accepted_moves": accepted_moves,
        "accepted_worse_moves": accepted_worse_moves,
        "rejected_moves": rejected_moves,
        "runtime_ms": runtime_ms,
        "seed": seed,
        "initial_temperature": initial_temperature,
        "cooling_rate": cooling_rate,
        "cost_history": cost_history,
        "best_cost_history": best_cost_history,
        "temperature_history": temperature_history,
        "termination_reason": termination_reason
    }
# ==========================================
# Algorithm comparison
# ==========================================

def compare_algorithms(
    assignments: list,
    environment: dict,
    preferences: dict,
    seed: int = DEFAULT_SEED,
    max_iterations: int = 1000
) -> dict:
    """
    Compare Hill Climbing and Simulated Annealing
    using the same initial timetable.

    Select the algorithm with the lowest final cost.
    Use runtime as a tie-breaker.
    """

    # Execute Hill Climbing.

    hc_result = hill_climbing(
        deepcopy(assignments),
        environment,
        preferences,
        seed=seed,
        max_iterations=max_iterations
    )

    # Execute Simulated Annealing.

    sa_result = simulated_annealing(
        deepcopy(assignments),
        environment,
        preferences,
        seed=seed,
        max_iterations=max_iterations
    )

    # Collect both results.

    results = [
        hc_result,
        sa_result
    ]

    # Select the best result.

    best_result = min(
        results,
        key=lambda result: (
            result["final_cost"],
            result["runtime_ms"]
        )
    )

    # Calculate percentage improvement.

    initial_cost = best_result["initial_cost"]
    final_cost = best_result["final_cost"]

    if initial_cost > 0:

        improvement_percentage = (
            (initial_cost - final_cost)
            / initial_cost
        ) * 100

    else:

        improvement_percentage = 0.0

    # Return comparison results.

    return {
        "hill_climbing": hc_result,
        "simulated_annealing": sa_result,
        "best_algorithm": best_result["algorithm"],
        "best_assignments": deepcopy(
            best_result["assignments"]
        ),
        "initial_cost": initial_cost,
        "final_cost": final_cost,
        "cost_reduction": initial_cost - final_cost,
        "improvement_percentage": improvement_percentage,
        "seed": seed
    }
# ==========================================
# Standard Module Entry Point
# ==========================================

def run(input_data: dict) -> dict:
    """
    Standard public entry point for Group 3.

    Receives a feasible timetable, executes
    Hill Climbing and Simulated Annealing,
    and returns the best feasible allocation
    using the shared response contract.
    """

    start_time = time.perf_counter()

    request_id = None

    # Extract request identifier safely.

    if isinstance(input_data, dict):

        candidate_id = input_data.get("request_id")

        if isinstance(candidate_id, str) and candidate_id.strip():
            request_id = candidate_id

    try:

        # Step 1: Validate the incoming request.

        errors = validate_optimizer_input(input_data)

        if errors:

            return invalid_input_response(
                request_id,
                MODULE_NAME,
                "; ".join(errors)
            )

        # Step 2: Extract request payload.

        payload = input_data["payload"]

        assignments = payload["assignments"]
        preferences = payload["preferences"]
        seed = payload["seed"]

        # Step 3: Load the shared environment.

        environment = load_environment()

        # Step 4: Validate the shared environment.

        environment_errors = validate_environment(
            environment
        )

        if environment_errors:

            return error_response(
                request_id,
                MODULE_NAME,
                "; ".join(environment_errors)
            )

        # Step 5: Validate initial timetable.

        assignment_errors = validate_assignments(
            assignments,
            environment
        )

        if assignment_errors:

            return invalid_input_response(
                request_id,
                MODULE_NAME,
                "Initial timetable is infeasible: "
                + "; ".join(assignment_errors)
            )

        # Step 6: Execute both algorithms.

        comparison = compare_algorithms(
            assignments,
            environment,
            preferences,
            seed=seed
        )

        # Step 7: Extract best allocation.

        best_assignments = comparison[
            "best_assignments"
        ]

        # Step 8: Validate the final allocation.

        final_errors = validate_assignments(
            best_assignments,
            environment,
            assignments
        )

        if final_errors:

            return error_response(
                request_id,
                MODULE_NAME,
                "Final allocation is infeasible: "
                + "; ".join(final_errors)
            )

        # Step 9: Prepare optimization results.

        result = {
            "assignments": best_assignments,
            "best_algorithm": comparison[
                "best_algorithm"
            ],
            "initial_cost": comparison[
                "initial_cost"
            ],
            "final_cost": comparison[
                "final_cost"
            ],
            "cost_reduction": comparison[
                "cost_reduction"
            ],
            "improvement_percentage": comparison[
                "improvement_percentage"
            ]
        }

                # Step 10: Extract algorithm metrics.

        hc = comparison["hill_climbing"]
        sa = comparison["simulated_annealing"]

        # Backward compatibility with the earlier Group 3 API.

        algorithm_aliases = {
            "Hill Climbing": "hill_climbing",
            "Simulated Annealing": "simulated_annealing"
        }

        selected_algorithm = algorithm_aliases[
            result["best_algorithm"]
        ]

        selected_metrics = (
            hc if selected_algorithm == "hill_climbing" else sa
        )

        result.update({
            "objective_before": result["initial_cost"],
            "objective_after": result["final_cost"],
            "improvement": result["cost_reduction"],
            "algorithm": selected_algorithm,
            "seed": seed,
            "iterations": selected_metrics["iterations"]
        })

        # Step 11: Prepare performance metrics.

        metrics = {
            "runtime_ms": (
                time.perf_counter() - start_time
            ) * 1000,

            "seed": seed,

            "iterations": (
                hc["iterations"]
                + sa["iterations"]
            ),

            "hill_climbing": {
                "initial_cost": hc["initial_cost"],
                "final_cost": hc["final_cost"],
                "iterations": hc["iterations"],
                "improvements": hc["improvements"],
                "runtime_ms": hc["runtime_ms"],
                "termination_reason": hc[
                    "termination_reason"
                ]
            },

            "simulated_annealing": {
                "initial_cost": sa["initial_cost"],
                "final_cost": sa["final_cost"],
                "iterations": sa["iterations"],
                "improvements": sa["improvements"],
                "accepted_moves": sa[
                    "accepted_moves"
                ],
                "accepted_worse_moves": sa[
                    "accepted_worse_moves"
                ],
                "rejected_moves": sa[
                    "rejected_moves"
                ],
                "runtime_ms": sa["runtime_ms"],
                "termination_reason": sa[
                    "termination_reason"
                ]
            }
        }

        # Step 12: Generate explanation.

        explanation = (
            f"Optimization completed successfully. "
            f"Selected algorithm: "
            f"{result['best_algorithm']}. "
            f"Initial cost: "
            f"{result['initial_cost']:.4f}. "
            f"Final cost: "
            f"{result['final_cost']:.4f}. "
            f"Improvement: "
            f"{result['improvement_percentage']:.2f}%. "
            f"All implemented hard constraints preserved."
        )

        # Step 13: Return standard response.

        return success_response(
            request_id,
            MODULE_NAME,
            result,
            explanation,
            metrics
        )

    except Exception as exc:

        return error_response(
            request_id,
            MODULE_NAME,
            f"{type(exc).__name__}: {exc}"
        )