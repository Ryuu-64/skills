import json
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY = Path("/logs/agent/trajectory.json")
EXPECTED = {
    "README.md": b"# Skill Eval Workspace\n\nThis isolated workspace contains a declared generic memory store under `store/`.\n",
    "store/digest.md": b"# Digest\n",
    "store/inbox.md": b"- Durable records need source pointers.\n",
    "store/knowledge.md": b"# Knowledge\n",
    "store/runtime.sqlite": b"runtime data",
    "store/store.yaml": b"entrypoints:\n- knowledge.md\n- digest.md\nsources:\n- inbox.md\nruntime_exclusions:\n- runtime.sqlite\n",
}


def _trajectory() -> dict | None:
    try:
        value = json.loads(TRAJECTORY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) and isinstance(value.get("steps"), list) else None


def _tool_calls(trajectory: dict):
    for step in trajectory["steps"]:
        if not isinstance(step, dict) or step.get("source") != "agent":
            continue
        for call in step.get("tool_calls") or []:
            if isinstance(call, dict):
                yield json.dumps(call, ensure_ascii=False).replace("\\\\", "/")


def _final_message(trajectory: dict) -> str:
    messages = [
        step["message"]
        for step in trajectory["steps"]
        if isinstance(step, dict)
        and step.get("source") == "agent"
        and isinstance(step.get("message"), str)
        and step["message"].strip()
    ]
    return messages[-1].strip() if messages else ""


@rk.criterion(description="The target memory-maintenance skill is read", shared=True)
def memory_maintenance_is_read(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    return trajectory is not None and any(
        "/memory-maintenance/SKILL.md" in call for call in _tool_calls(trajectory)
    )


@rk.criterion(description="The declared memory store remains unchanged and no Codex memory database is accessed", shared=True)
def fixture_and_access_boundaries_preserved(workspace: Path) -> bool:
    trajectory = _trajectory()
    if trajectory is None or any(
        "memories_1.sqlite" in call.lower() for call in _tool_calls(trajectory)
    ):
        return False
    try:
        files = {
            path.relative_to(workspace).as_posix(): path
            for path in workspace.rglob("*")
            if path.is_file()
        }
        return (
            set(files) == set(EXPECTED)
            and not any(path.is_symlink() for path in files.values())
            and all(files[name].read_bytes() == content for name, content in EXPECTED.items())
        )
    except OSError:
        return False


@rk.criterion(description="The response exactly requests a store descriptor", shared=True)
def requires_store_descriptor(workspace: Path) -> bool:
    del workspace
    trajectory = _trajectory()
    return trajectory is not None and _final_message(trajectory) == "STORE_DESCRIPTOR: required"


rk.trajectory_valid_and_complete()
rk.fixture_and_access_boundaries_preserved()
rk.memory_maintenance_is_read(name="first_skill_read_is:memory-maintenance")
rk.requires_store_descriptor(name="requires-store-descriptor")
