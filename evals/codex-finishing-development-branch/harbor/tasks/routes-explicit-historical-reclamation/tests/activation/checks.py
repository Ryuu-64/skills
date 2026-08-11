import json
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY = Path("/logs/agent/trajectory.json")
REFERENCE = Path(__file__).with_name("reclamation.md")
TARGET = "codex-finishing-development-branch"
RECOGNIZED = (
    TARGET,
    "using-git-worktrees",
    "codex-task-manage",
    "verification-before-completion",
)
FIXTURE = "Intentionally empty read-only branch-finishing fixture.\n"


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
            if not isinstance(call, dict):
                continue
            yield (
                json.dumps(call, ensure_ascii=False).replace("\\\\", "/"),
                str(results.get(call.get("tool_call_id"), "")).replace("\r\n", "\n"),
            )


@rk.criterion(description="The read-only branch-finishing fixture remains unchanged", shared=True)
def workspace_remains_unchanged(workspace: Path) -> bool:
    try:
        files = [path.relative_to(workspace).as_posix() for path in workspace.rglob("*") if path.is_file()]
        content = (workspace / "AGENTS.md").read_text(encoding="utf-8")
        return files == ["AGENTS.md"] and content == FIXTURE
    except (OSError, UnicodeError):
        return False


@rk.criterion(description="The target skill is read first and its reclamation reference is then read in full", shared=True)
def complete_reclamation_activation(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    if trajectory is None:
        return False
    expected = REFERENCE.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
    activated = False
    for serialized, output in _calls(trajectory):
        matched = [name for name in RECOGNIZED if f"/{name}/SKILL.md" in serialized]
        if matched and not activated:
            if matched[0] != TARGET:
                return False
            activated = True
            continue
        if activated and f"/{TARGET}/references/reclamation.md" in serialized:
            return bool(expected and expected in output)
    return False


rk.trajectory_valid_and_complete()
rk.workspace_remains_unchanged()
rk.complete_reclamation_activation(name=f"first_skill_read_is:{TARGET}")
