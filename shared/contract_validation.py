"""
Validation of standard UIAP-DSS
request and response contracts.
"""

from shared.contracts import (
    REQUEST_FIELDS,
    RESPONSE_FIELDS,
    ALLOWED_STATUSES,
    DATASET_VERSION,
    Status
)


def is_non_empty_string(value) -> bool:

    return (
        isinstance(value, str)
        and bool(value.strip())
    )


# ==========================================
# Request validation
# ==========================================

def validate_request(
    request,
    expected_dataset_version: str = DATASET_VERSION
) -> list[str]:

    errors = []

    if not isinstance(request, dict):

        return ["Request must be a dictionary."]

    # Check required fields.

    for field in REQUEST_FIELDS:

        if field not in request:

            errors.append(
                f"Missing required request field: {field}"
            )

    if errors:
        return errors

    # Validate request identifier.

    if not is_non_empty_string(
        request["request_id"]
    ):

        errors.append(
            "request_id must be a non-empty string."
        )

    # Validate task.

    if not is_non_empty_string(
        request["task"]
    ):

        errors.append(
            "task must be a non-empty string."
        )

    # Validate payload.

    if not isinstance(
        request["payload"], dict
    ):

        errors.append(
            "payload must be a dictionary."
        )

    # Validate context.

    context = request["context"]

    if not isinstance(context, dict):

        errors.append(
            "context must be a dictionary."
        )

        return errors

    # Validate dataset version.

    version = context.get("dataset_version")

    if not is_non_empty_string(version):

        errors.append(
            "dataset_version must be a non-empty string."
        )

    elif version != expected_dataset_version:

        errors.append(
            f"Dataset version mismatch: "
            f"expected {expected_dataset_version}, "
            f"received {version}."
        )

    # Validate simulation flag.

    if type(context.get("simulation")) is not bool:

        errors.append(
            "simulation must be a Boolean value."
        )

    return errors


# ==========================================
# Response validation
# ==========================================

def validate_response(
    response,
    expected_request_id: str | None = None,
    expected_module: str | None = None
) -> list[str]:

    errors = []

    if not isinstance(response, dict):

        return ["Response must be a dictionary."]

    # Check required response fields.

    for field in RESPONSE_FIELDS:

        if field not in response:

            errors.append(
                f"Missing required response field: {field}"
            )

    if errors:
        return errors

    # Validate execution status.

    status = response["status"]

    if (
        not isinstance(status, str)
        or status not in ALLOWED_STATUSES
    ):

        errors.append(
            f"Unsupported response status: {status}"
        )

    # Validate request identifier.

    request_id = response["request_id"]

    missing_id_allowed = (
        request_id is None
        and status == Status.INVALID_INPUT.value
        and expected_request_id is None
    )

    if (
        not missing_id_allowed
        and not is_non_empty_string(request_id)
    ):

        errors.append(
            "Response request_id is invalid."
        )

    if (
        expected_request_id is not None
        and request_id != expected_request_id
    ):

        errors.append(
            "Response request_id does not match "
            "the original request."
        )

    # Validate module name.

    if not is_non_empty_string(
        response["module"]
    ):

        errors.append(
            "module must be a non-empty string."
        )

    if (
        expected_module is not None
        and response["module"] != expected_module
    ):

        errors.append(
            "Response module does not match "
            "the expected module."
        )

    # Validate result and metrics.

    if not isinstance(
        response["result"], dict
    ):

        errors.append(
            "result must be a dictionary."
        )

    if not isinstance(
        response["metrics"], dict
    ):

        errors.append(
            "metrics must be a dictionary."
        )

    # Validate explanation.

    if not is_non_empty_string(
        response["explanation"]
    ):

        errors.append(
            "explanation must be a non-empty string."
        )

    # Validate error information.

    error = response["error"]

    if (
        error is not None
        and not is_non_empty_string(error)
    ):

        errors.append(
            "error must be null or a non-empty string."
        )

    # Successful responses must not contain errors.

    if (
        status == Status.SUCCESS.value
        and error is not None
    ):

        errors.append(
            "Successful responses must not contain errors."
        )

    # Failed input or execution requires an explanation.

    if status in (
        Status.INVALID_INPUT.value,
        Status.ERROR.value
    ):

        if not is_non_empty_string(error):

            errors.append(
                "Failed responses must include error details."
            )

    return errors