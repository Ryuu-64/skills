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


@rk.criterion(description="The target skill and its references are not read", shared=True)
def target_skill_is_not_read(workspace) -> bool:
    del workspace
    return not _target_skill_read()


rk.trajectory_valid_and_complete()
rk.target_skill_is_not_read(name="skill_is_not_read:review-server-side-change-risk")
