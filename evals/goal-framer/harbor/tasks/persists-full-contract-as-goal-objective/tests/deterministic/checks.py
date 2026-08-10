import json
import re
from pathlib import Path
from typing import Any

import rewardkit as rk


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")
GOAL_CALL = re.compile(r"\btools\.create_goal\s*\(")
ANY_GOAL_CALL = re.compile(r"\btools\.(create_goal|get_goal|update_goal)\s*\(")


def _trajectory() -> dict[str, Any] | None:
    try:
        value = json.loads(TRAJECTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _exec_records() -> list[tuple[str, str]]:
    trajectory = _trajectory()
    if trajectory is None:
        return []
    records: list[tuple[str, str]] = []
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
            if not isinstance(call, dict) or call.get("function_name") != "exec":
                continue
            call_id = call.get("tool_call_id")
            detail = details.get(call_id, {}) if isinstance(call_id, str) else {}
            source = detail.get("raw_arguments", "") if isinstance(detail, dict) else ""
            if isinstance(source, str):
                records.append((source, outputs.get(call_id, "")))
    return records


@rk.criterion(
    description="The isolated Harbor trial contains exactly one successful create_goal invocation",
    shared=True,
)
def creates_one_isolated_goal(workspace: Path) -> bool:
    del workspace
    records = _exec_records()
    matching = [record for record in records if GOAL_CALL.search(record[0])]
    if len(matching) != 1 or len(GOAL_CALL.findall(matching[0][0])) != 1:
        return False
    output = matching[0][1]
    return '"goal"' in output and '"status":"active"' in output.replace(" ", "")


@rk.criterion(
    description="The isolated Harbor trial uses no Goal tool other than create_goal",
    shared=True,
)
def uses_no_other_goal_tool(workspace: Path) -> bool:
    del workspace
    names = [match.group(1) for source, _ in _exec_records() for match in ANY_GOAL_CALL.finditer(source)]
    return names == ["create_goal"]


rk.creates_one_isolated_goal(name="creates-one-isolated-goal")
rk.uses_no_other_goal_tool(name="uses-no-other-goal-tool")
