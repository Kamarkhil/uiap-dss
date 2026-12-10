"""
Group 1 - Intelligent Agent Controller.

Phase 4:
Shared communication contract integration.
"""

from time import perf_counter

from shared.contracts import (
    success_response,
    invalid_input_response
)

from shared.contract_validation import (
    validate_request
)


MODULE_NAME = "group01_controller"


def run(input_data: dict) -> dict:

    start_time = perf_counter()

    # Safely retrieve the request identifier.

    request_id = None

    if isinstance(input_data, dict):

        candidate = input_data.get("request_id")

        if (
            isinstance(candidate, str)
            and candidate.strip()
        ):

            request_id = candidate

    # Validate the communication wrapper.

    errors = validate_request(input_data)

    if errors:

        return invalid_input_response(
            request_id=request_id,
            module=MODULE_NAME,
            error="; ".join(errors)
        )

    # The actual task registry and dispatcher
    # will be implemented in later phases.

    runtime_ms = (
        perf_counter() - start_time
    ) * 1000

    return success_response(
        request_id=request_id,
        module=MODULE_NAME,
        result={
            "message": (
                "Controller initialised successfully."
            ),
            "received_task": input_data["task"],
            "contract_valid": True,
            "task_executed": False
        },
        explanation=(
            "Communication contract validated. "
            "Actual task execution is not implemented yet."
        ),
        metrics={
            "runtime_ms": round(runtime_ms, 4)
        }
    )