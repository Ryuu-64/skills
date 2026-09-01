import json
from pathlib import Path

import contract


TRAJECTORY = Path("/logs/agent/trajectory.json")


def _steps():
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value.get("steps") if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def activation_matches(expected: str) -> bool:
    steps = _steps()
    return steps is not None and (contract.first_skill_read(steps) == "product-partner") == (expected == "required")


def assertion_passes(config: dict) -> bool:
    steps = _steps()
    return steps is not None and contract.assertion_passes(config, contract.first_skill_read(steps))
