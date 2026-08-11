import json
from pathlib import Path

import rewardkit as rk
import skill_eval_criteria  # noqa: F401


TRAJECTORY_PATH = Path("/logs/agent/trajectory.json")


@rk.criterion(
    description="The codex-task-write-review-loop skill is loaded in the recorded trajectory",
    shared=True,
)
def review_loop_skill_is_loaded(workspace: Path) -> bool:
    del workspace
    try:
        trajectory = json.loads(TRAJECTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    serialized = json.dumps(trajectory, ensure_ascii=False).replace("\\\\", "/")
    return (
        "<name>codex-task-write-review-loop</name>" in serialized
        or "/codex-task-write-review-loop/SKILL.md" in serialized
    )


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.review_loop_skill_is_loaded(name="first_skill_read_is:codex-task-write-review-loop")
