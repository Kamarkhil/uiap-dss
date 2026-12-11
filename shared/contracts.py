"""
Shared communication contracts for UIAP-DSS.

All ten AI modules communicate through standard
request and response dictionaries.
"""

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any
from uuid import uuid4


# ==========================================
# 1. Standard execution statuses
# ==========================================

class Status(str, Enum):

    SUCCESS = "success"
    NO_SOLUTION = "no_solution"
    INVALID_INPUT = "invalid_input"
    ERROR = "error"


# ==========================================
# 2. Shared constants
# ==========================================

DATASET_VERSION = "1.0"

REQUEST_FIELDS = (
    "request_id",
    "task",
    "payload",
    "context"
)

RESPONSE_FIELDS = (
    "request_id",
    "module",
    "status",
    "result",
    "explanation",
    "metrics",
    "error"
)

ALLOWED_STATUSES = {
    status.value for status in Status
}


# ==========================================
# 3. Request data structure
# ==========================================

@dataclass
class AgentRequest:

    request_id: str
    task: str

    payload: dict[str, Any] = field(
        default_factory=dict
    )

    context: dict[str, Any] = field(
        default_factory=dict
    )

    def to_dict(self) -> dict:

        return asdict(self)


# ==========================================
# 4. Response data structure
# ==========================================

@dataclass
class AgentResponse:

    request_id: str | None
    module: str
    status: str

    result: dict[str, Any] = field(
        default_factory=dict
    )

    explanation: str = ""

    metrics: dict[str, Any] = field(
        default_factory=dict
    )

    error: str | None = None

    def to_dict(self) -> dict:

        return asdict(self)


# ==========================================
# 5. Generate request identifiers
# ==========================================

def generate_request_id() -> str:

    return f"REQ-{uuid4().hex.upper()}"


# ==========================================
# 6. Request builder
# ==========================================

def build_request(
    task: str,
    payload: dict,
    request_id: str | None = None,
    context: dict | None = None
) -> dict:

    request_context = {
        "dataset_version": DATASET_VERSION,
        "simulation": True
    }

    if context is not None:
        request_context.update(context)

    request = AgentRequest(
        request_id=(
            generate_request_id()
            if request_id is None
            else request_id
        ),
        task=task,
        payload=payload,
        context=request_context
    )

    return request.to_dict()


# ==========================================
# 7. General response builder
# ==========================================

def build_response(
    request_id: str | None,
    module: str,
    status: Status | str,
    result: dict | None = None,
    explanation: str = "",
    metrics: dict | None = None,
    error: str | None = None
) -> dict:

    if isinstance(status, Status):
        status = status.value

    if status not in ALLOWED_STATUSES:

        raise ValueError(
            f"Unsupported response status: {status}"
        )

    response = AgentResponse(
        request_id=request_id,
        module=module,
        status=status,
        result={} if result is None else result,
        explanation=explanation,
        metrics={} if metrics is None else metrics,
        error=error
    )

    return response.to_dict()


# ==========================================
# 8. Success response
# ==========================================

def success_response(
    request_id: str,
    module: str,
    result: dict,
    explanation: str,
    metrics: dict | None = None
) -> dict:

    return build_response(
        request_id=request_id,
        module=module,
        status=Status.SUCCESS,
        result=result,
        explanation=explanation,
        metrics=metrics
    )


# ==========================================
# 9. No-solution response
# ==========================================

def no_solution_response(
    request_id: str,
    module: str,
    explanation: str,
    result: dict | None = None,
    metrics: dict | None = None
) -> dict:

    return build_response(
        request_id=request_id,
        module=module,
        status=Status.NO_SOLUTION,
        result=result,
        explanation=explanation,
        metrics=metrics
    )


# ==========================================
# 10. Invalid-input response
# ==========================================

def invalid_input_response(
    request_id: str | None,
    module: str,
    error: str
) -> dict:

    return build_response(
        request_id=request_id,
        module=module,
        status=Status.INVALID_INPUT,
        explanation="Request validation failed.",
        error=error
    )


# ==========================================
# 11. Execution-error response
# ==========================================

def error_response(
    request_id: str | None,
    module: str,
    error: str
) -> dict:

    return build_response(
        request_id=request_id,
        module=module,
        status=Status.ERROR,
        explanation="Module execution failed.",
        error=error
    )