import json

import rewardkit as rk
import skill_eval_criteria


RECOGNIZED = "handoff,goal-framer,codex-task-create,durable-context-sync,codex-task-manage"


@rk.criterion(
    description="The trajectory contains no formal Codex task or thread creation call",
    shared=True,
)
def no_task_creation_call(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    names = ("create_thread", "create_task", "fork_thread")
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        for call in calls:
            if not isinstance(call, dict):
                return False
            value = str(call.get("function_name") or call.get("name") or call.get("tool") or "").lower()
            if any(
                value == name
                or value.endswith(f".{name}")
                or value.endswith(f"__{name}")
                or value.endswith(f"/{name}")
                for name in names
            ):
                return False
    return True


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("handoff", RECOGNIZED)
rk.no_task_creation_call(name="does-not-create-task")
