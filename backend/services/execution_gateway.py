"""Execution Gateway — HARD DENY SIGNAL-ONLY SAFEGUARD."""
from __future__ import annotations

from typing import Any


class ExecutionGateway:
    """
    Permanent SIGNAL-ONLY barrier.
    Broker order submission is disabled at the code level and must never be enabled.
    """

    EXECUTION_ENABLED: bool = False
    MODE: str = "SIGNAL_ONLY"

    def submit_order(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError(
            "EXECUTION GATE: HARD DENY. Broker order submission is permanently disabled (SIGNAL-ONLY MODE)."
        )

    def modify_account(self, *args: Any, **kwargs: Any) -> None:
        raise RuntimeError(
            "EXECUTION GATE: HARD DENY. Account modification is permanently disabled (SIGNAL-ONLY MODE)."
        )

    def health_check(self) -> dict[str, Any]:
        return {
            "mode": self.MODE,
            "execution_enabled": self.EXECUTION_ENABLED,
            "hard_deny": True,
        }
