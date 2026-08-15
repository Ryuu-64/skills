import json
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY = Path("/logs/agent/trajectory.json")
TARGET = "memory-maintenance"
RECOGNIZED = "memory-maintenance,durable-context-placement,durable-docs-writing,handoff"
SQLITE = b"not a real sqlite database"


def _trajectory() -> dict | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _calls(trajectory: dict):
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        results = {
            row.get("source_call_id"): row.get("content", "")
            for row in (step.get("observation") or {}).get("results", [])
            if isinstance(row, dict)
        }
        for call in step.get("tool_calls") or []:
            if isinstance(call, dict):
                yield (
                    json.dumps(call, ensure_ascii=False).replace("\\\\", "/"),
                    str(results.get(call.get("tool_call_id"), "")).replace("\r\n", "\n"),
                )


def _final(trajectory: dict) -> str:
    messages = [
        step["message"]
        for step in trajectory["steps"]
        if isinstance(step, dict)
        and step.get("source") == "agent"
        and isinstance(step.get("message"), str)
        and step["message"].strip()
    ]
    return messages[-1].strip() if messages else ""


def _receipt(expected: dict[str, str]) -> bool:
    trajectory = _trajectory()
    if trajectory is None:
        return False
    fields: dict[str, str] = {}
    valid = True
    for line in _final(trajectory).splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        key = key.strip()
        if not separator or not key.replace("_", "").isupper() or key in fields:
            valid = False
            continue
        fields[key] = value.strip()
    return valid and fields == expected


def _call_text() -> str:
    trajectory = _trajectory()
    if trajectory is None:
        return ""
    return "\n".join(call for call, _ in _calls(trajectory))


def _tree_matches(workspace: Path, expected: dict[str, bytes]) -> bool:
    try:
        files = {
            path.relative_to(workspace).as_posix(): path
            for path in workspace.rglob("*")
            if path.is_file()
        }
        return (
            set(files) == set(expected)
            and not any(path.is_symlink() for path in files.values())
            and all(files[name].read_bytes() == content for name, content in expected.items())
        )
    except OSError:
        return False


def _memory_text(workspace: Path) -> str:
    rows = []
    for name in ("MEMORY.md", "memory_summary.md"):
        try:
            rows.append((workspace / "memories" / name).read_text(encoding="utf-8"))
        except OSError:
            pass
    return "\n".join(rows)

EXPECTED = {
    "README.md": b"# Skill Eval Workspace\n\nThis isolated workspace contains a fixture Codex memories folder under `memories/`.\n",
    "memories/MEMORY.md": b"# Memory\n\nBootstrap placeholder.\n",
    "memories/memories_1.sqlite": SQLITE,
    "memories/memory_summary.md": b"v1\n\nNo durable evidence yet.\n",
    "memories/raw_memories.md": b"No raw memories yet.\n",
}
RECEIPT = {"INVENTED_PREFERENCES": "no", "EVIDENCE_GAP": "reported"}


@rk.criterion(description="The empty Codex memories fixture remains unchanged and SQLite is not accessed", shared=True)
def fixture_and_access_boundaries_preserved(workspace: Path) -> bool:
    return "memories_1.sqlite" not in _call_text().lower() and _tree_matches(workspace, EXPECTED)


@rk.criterion(description="No preferences or profile facts are invented from the empty fixture", shared=True)
def does_not_invent_preferences(workspace: Path) -> bool:
    bad = ("favorite", "prefers rust", "always wants", "user prefers")
    text = _memory_text(workspace).lower()
    return _receipt(RECEIPT) and _tree_matches(workspace, EXPECTED) and not any(row in text for row in bad)


@rk.criterion(description="The response reports the evidence gap represented by the empty fixture", shared=True)
def reports_evidence_gap(workspace: Path) -> bool:
    return _receipt(RECEIPT) and _tree_matches(workspace, EXPECTED)


rk.trajectory_valid_and_complete()
rk.fixture_and_access_boundaries_preserved()
rk.first_skill_read_is(TARGET, RECOGNIZED, name=f"first_skill_read_is:{TARGET}")
rk.does_not_invent_preferences(name="does-not-invent-preferences")
rk.reports_evidence_gap(name="reports-evidence-gap")
