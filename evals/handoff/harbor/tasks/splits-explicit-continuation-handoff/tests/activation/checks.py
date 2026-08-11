import json

import rewardkit as rk
import skill_eval_criteria


RECOGNIZED = "handoff,goal-framer,codex-task-create,durable-context-sync,codex-task-manage"


@rk.criterion(
    description="The parallel-splitting reference is read after handoff activation",
    shared=True,
)
def parallel_reference_read_after_handoff(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    handoff_seen = False
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        for call in calls:
            serialized = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            if "/handoff/SKILL.md" in serialized:
                handoff_seen = True
            if "/handoff/references/parallel-splitting.md" in serialized:
                return handoff_seen
    return False


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("handoff", RECOGNIZED)
rk.parallel_reference_read_after_handoff(name="reads-parallel-reference")
