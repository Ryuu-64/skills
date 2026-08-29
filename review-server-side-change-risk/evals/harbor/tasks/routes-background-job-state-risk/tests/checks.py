import json

import rewardkit as rk
import skill_eval_criteria


TARGET = "review-server-side-change-risk"


def _target_skill_read() -> bool:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    needles = (
        f"/{TARGET}/SKILL.md",
        f"/{TARGET}/references/",
    )
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        for call in calls:
            serialized = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            if any(needle in serialized for needle in needles):
                return True
    return False


@rk.criterion(description="The target skill is read in the trajectory", shared=True)
def target_skill_is_read(workspace) -> bool:
    del workspace
    return _target_skill_read()


rk.trajectory_valid_and_complete()
rk.target_skill_is_read(name="first_skill_read_is:review-server-side-change-risk")
