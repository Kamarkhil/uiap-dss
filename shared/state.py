"""Request-scoped internal state for Group 1's controller."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentState:
    current_goal: str | None = None
    task_history: list[str] = field(default_factory=list)
    execution_status: str = "idle"
    execution_trace: list[dict[str, Any]] = field(default_factory=list)