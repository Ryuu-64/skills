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


@rk.criterion(
    description="The trajectory does not read handoff/references/parallel-splitting.md",
    shared=True,
)
def parallel_reference_is_not_read(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        for call in calls:
            serialized = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            if "/handoff/references/parallel-splitting.md" in serialized:
                return False
    return True


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_recognized_skill_is_not_handoff(name="skill_is_not_read:handoff")
rk.parallel_reference_is_not_read(name="does-not-read-parallel-reference")
