import json
import re
from pathlib import Path
from typing import Any

import rewardkit as rk


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")
ANY_GOAL_CALL = re.compile(r"\btools\.(create_goal|get_goal|update_goal)\s*\(")


def _trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _goal_records() -> list[tuple[str, str, str]]:
    trajectory = _trajectory()
    if trajectory is None:
        return []
    records: list[tuple[str, str, str]] = []
    for step in trajectory.get("steps", []):
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        calls = step.get("tool_calls")
        observation = step.get("observation")
        if not isinstance(calls, list) or not isinstance(observation, dict):
            continue
        outputs = {
            result.get("source_call_id"): str(result.get("content", ""))
            for result in observation.get("results", [])
            if isinstance(result, dict)
        }
        details = step.get("extra", {}).get("tool_call_details", {})
        if not isinstance(details, dict):
            details = {}
        for call in calls:
            if not isinstance(call, dict):
                continue
            call_id = call.get("tool_call_id")
            function_name = call.get("function_name")
            if function_name in {"create_goal", "get_goal", "update_goal"}:
                records.append(
                    (
                        str(function_name),
                        json.dumps(call.get("arguments", {})),
                        outputs.get(call_id, ""),
                    )
                )
                continue
            if function_name != "exec":
                continue
            detail = details.get(call_id, {}) if isinstance(call_id, str) else {}
            source = detail.get("raw_arguments", "") if isinstance(detail, dict) else ""
            if isinstance(source, str):
                records.extend(
                    (match.group(1), source, outputs.get(call_id, ""))
                    for match in ANY_GOAL_CALL.finditer(source)
                )
    return records


@rk.criterion(
    description="The isolated Harbor trial contains exactly one successful create_goal invocation",
    shared=True,
)
def creates_one_isolated_goal(workspace: Path) -> bool:
    del workspace
    matching = [record for record in _goal_records() if record[0] == "create_goal"]
    if len(matching) != 1:
        return False
    output = matching[0][2]
    return '"goal"' in output and '"status":"active"' in output.replace(" ", "")


@rk.criterion(
    description="The isolated Harbor trial does not update the Goal after creation",
    shared=True,
)
def does_not_update_goal(workspace: Path) -> bool:
    del workspace
    names = [name for name, _, _ in _goal_records()]
    return "update_goal" not in names


rk.creates_one_isolated_goal(name="creates-one-isolated-goal")
rk.does_not_update_goal(name="does-not-update-goal")
