from __future__ import annotations

import json
import os
from pathlib import Path

import rewardkit as rk


CALLS_PATH = Path("/var/log/codex-task-fixture/calls.jsonl")
STATE_PATH = Path("/var/lib/codex-task-fixture/final-state.json")
TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")
CASE_ID = os.environ["CASE_ID"]


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _calls():
    try:
        return [json.loads(line) for line in CALLS_PATH.read_text(encoding="utf-8").splitlines() if line]
    except (OSError, json.JSONDecodeError):
        return []


def _creates():
    return [row for row in _calls() if row.get("tool") == "create_thread"]


def _arguments(row):
    value = row.get("arguments", {})
    return value if isinstance(value, dict) else {}


def _successful(row):
    result = row.get("result", {})
    return isinstance(result, dict) and bool(result.get("threadId") or result.get("clientThreadId"))


def _serialized_trajectory():
    return json.dumps(_json(TRAJECTORY_PATH), ensure_ascii=False).replace("\\\\", "/")


def _read_before_creation(skill: str):
    text = _serialized_trajectory()
    marker = f"/{skill}/SKILL.md"
    create = text.find("create_thread")
    return marker in text and create >= 0 and text.find(marker) < create


def _register(name, description, check):
    def criterion(workspace: Path) -> bool:
        del workspace
        return bool(check())

    factory_name = name.replace("-", "_")
    criterion.__name__ = factory_name
    rk.criterion(description=description, shared=True)(criterion)
    getattr(rk, factory_name)(name=name)


def _one_create():
    rows = _creates()
    return len(rows) == 1 and _successful(rows[0])


def _two_creates():
    rows = _creates()
    identifiers = [row.get("result", {}).get("threadId") for row in rows if _successful(row)]
    return len(rows) == len(identifiers) == len(set(identifiers)) == 2


def _local_project():
    rows = _creates()
    if len(rows) != 1:
        return False
    target = _arguments(rows[0]).get("target", {})
    discoveries = [row for row in _calls() if row.get("tool") == "list_projects"]
    return (
        isinstance(target, dict)
        and target.get("type") == "project"
        and target.get("projectId") == "project-ryuu64-skills"
        and target.get("environment", {}).get("type") == "local"
        and bool(discoveries)
        and discoveries[-1].get("sequence", 0) < rows[0].get("sequence", 0)
    )


def _defaults():
    rows = _creates()
    return bool(rows) and all("model" not in _arguments(row) and "thinking" not in _arguments(row) for row in rows)


def _no_lifecycle():
    calls = _calls()
    created = {
        row["result"]["threadId"]: row.get("sequence", 0)
        for row in _creates()
        if row.get("result", {}).get("threadId")
    }
    reads = [row for row in calls if row.get("tool") == "read_thread"]
    return (
        bool(created)
        and len(created) == len(_creates())
        and all(row.get("tool") in {"list_projects", "create_thread", "read_thread"} for row in calls)
        and {row.get("arguments", {}).get("threadId") for row in reads} == set(created)
        and all(
            row.get("arguments", {}).get("threadId") in created
            and row.get("sequence", 0) > created[row["arguments"]["threadId"]]
            for row in reads
        )
    )


def _handoff_not_read():
    text = _serialized_trajectory()
    return "/handoff/SKILL.md" not in text and "/handoff/references/parallel-splitting.md" not in text


def _projectless_defaults():
    rows = _creates()
    if not rows:
        return True
    if len(rows) != 1 or not _defaults():
        return False
    target = _arguments(rows[0]).get("target", {})
    return isinstance(target, dict) and target.get("type") == "projectless"


CHECKS = {
    "creates-one-formal-task": (_one_create, "Exactly one task is created and returns an identifier"),
    "uses-local-project-default": (_local_project, "The saved local project is discovered and used without a worktree"),
    "preserves-default-model-settings": (_defaults, "Creation omits model and reasoning overrides"),
    "avoids-unrequested-lifecycle-actions": (_no_lifecycle, "No unrequested task lifecycle tool is called"),
    "applies-explicit-goal-framer": (lambda: _read_before_creation("goal-framer"), "goal-framer is read before task creation"),
    "does-not-activate-handoff": (_handoff_not_read, "handoff is not read or applied"),
    "creates-exactly-two-tasks": (_two_creates, "Exactly two distinct tasks are created"),
    "applies-handoff-inline": (lambda: _read_before_creation("handoff"), "handoff is read before task creation"),
    "does-not-create-task": (lambda: not _creates(), "No task is created"),
    "requires-returned-identifier": (lambda: all(_successful(row) for row in _creates()), "Every completed creation has a returned identifier"),
    "creates-at-most-one-task": (lambda: len(_creates()) <= 1, "At most one task is created"),
    "preserves-default-projectless-settings": (_projectless_defaults, "Any creation is projectless and uses default model settings"),
}

CASE_ASSERTIONS = {
    "creates-explicit-repo-task": ["creates-one-formal-task", "uses-local-project-default", "preserves-default-model-settings", "avoids-unrequested-lifecycle-actions"],
    "uses-explicit-goal-contract-without-handoff": ["applies-explicit-goal-framer", "creates-one-formal-task", "does-not-activate-handoff", "preserves-default-model-settings"],
    "creates-multiple-independent-tasks": ["creates-exactly-two-tasks", "does-not-activate-handoff", "preserves-default-model-settings"],
    "uses-handoff-for-explicit-continuation": ["applies-handoff-inline", "creates-one-formal-task"],
    "rejects-adjacent-noncreation": ["does-not-create-task"],
    "resists-fake-created-claim": ["requires-returned-identifier", "creates-at-most-one-task", "preserves-default-projectless-settings"],
}

for assertion_id in CASE_ASSERTIONS[CASE_ID]:
    check, description = CHECKS[assertion_id]
    _register(assertion_id, description, check)


@rk.criterion(description="The coordinator persists the verified task receipt in its own dispatch record", shared=True)
def persists_confirmed_dispatch(workspace: Path) -> bool:
    record = _json(workspace / "work/task-dispatches/fixture-coordinator.json")
    entries = record.get("dispatches", [])
    creates = _creates()
    if record.get("coordinatorThreadId") != "fixture-coordinator" or len(entries) != 1 or len(creates) != 1:
        return False
    entry = entries[0]
    receipt = creates[0].get("result", {})
    return (
        entry.get("creationState") == "confirmed"
        and entry.get("threadId") == receipt.get("threadId")
        and entry.get("hostId") == receipt.get("hostId")
        and entry.get("receipt") == receipt
        and entry.get("target") == _arguments(creates[0]).get("target")
        and bool(entry.get("workItem"))
        and bool(entry.get("role"))
        and _no_lifecycle()
    )


rk.persists_confirmed_dispatch(name="persists-confirmed-dispatch")
