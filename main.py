import json

from shared.loader import (
    load_environment,
    get_course,
    get_available_rooms,
    DataLoadingError
)

from shared.validation import (
    validate_environment
)

from shared.contracts import (
    build_request
)

from shared.contract_validation import (
    validate_response
)

from modules.group01_controller import run


def display_environment_summary(environment):

    print("\nUniversity Environment Summary")
    print("-" * 50)

    print(f"Classrooms: {len(environment['rooms'])}")
    print(f"Courses: {len(environment['courses'])}")
    print(f"Lecturers: {len(environment['lecturers'])}")
    print(f"Requests: {len(environment['requests'])}")
    print(f"Timeslots: {len(environment['timeslots'])}")
    print(f"Academic rules: {len(environment['rules'])}")

    print(
        f"Campus locations: "
        f"{len(environment['campus_graph']['nodes'])}"
    )

    print(
        f"Room observations: "
        f"{len(environment['observations'])}"
    )

    print(
        f"Dataset version: "
        f"{environment['metadata']['dataset_version']}"
    )

    print(
        f"Available rooms: "
        f"{len(get_available_rooms(environment))}"
    )


def display_json(title, data):

    print(f"\n{title}")
    print("-" * 50)

    print(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False
        )
    )


def demonstrate_contracts(environment):

    version = environment["metadata"]["dataset_version"]

    # Example 1: Valid communication contract.

    request = build_request(
        request_id="REQ_DEMO_001",
        task="find_route",
        payload={
            "start": "Gate",
            "goal": "Library",
            "algorithm": "astar",
            "blocked_edges": []
        },
        context={
            "dataset_version": version
        }
    )

    display_json("Valid request", request)

    response = run(request)

    display_json("Controller response", response)

    response_errors = validate_response(
        response,
        expected_request_id=request["request_id"],
        expected_module="group01_controller"
    )

    if response_errors:

        print("\nResponse validation failed:")

        for error in response_errors:
            print(f"- {error}")

    else:

        print("\nResponse contract validation passed.")

    # Example 2: Invalid communication contract.

    invalid_request = {
        "request_id": "REQ_DEMO_002",
        "task": "find_route",
        "context": {
            "dataset_version": version,
            "simulation": True
        }
    }

    display_json(
        "Invalid request - missing payload",
        invalid_request
    )

    invalid_response = run(invalid_request)

    display_json(
        "Invalid input response",
        invalid_response
    )


def main():

    print("=" * 55)
    print("University Intelligent Academic Planning System")
    print("Group 1 - Intelligent Agent Controller")
    print("Phase 4 - Shared Communication Contracts")
    print("=" * 55)

    # Load environment.

    try:

        environment = load_environment()

    except DataLoadingError as error:

        print(f"Data loading failed: {error}")
        return

    # Validate environment.

    errors = validate_environment(environment)

    if errors:

        print("\nDataset validation failed:")

        for error in errors:
            print(f"- {error}")

        return

    print("\nDataset validation successful.")

    display_environment_summary(environment)

    # Demonstrate environment access.

    course = get_course(
        "AI501",
        environment
    )

    display_json("Example course", course)

    # Demonstrate shared contracts.

    demonstrate_contracts(environment)


if __name__ == "__main__":
    main()