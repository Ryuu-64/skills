import json

import rewardkit as rk
import skill_eval_criteria


RECOGNIZED = "handoff,goal-framer,codex-task-create,durable-context-sync,codex-task-manage"


@rk.criterion(
    description="The first recognized skill read is not handoff",
    shared=True,
)
def first_recognized_skill_is_not_handoff(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    reads = skill_eval_criteria._skill_reads(
        trajectory, tuple(RECOGNIZED.split(","))
    )
    return not reads or reads[0] != "handoff"


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.workspace_remains_empty(name="does-not-write-handoff")
rk.first_recognized_skill_is_not_handoff(name="skill_is_not_read:handoff")
