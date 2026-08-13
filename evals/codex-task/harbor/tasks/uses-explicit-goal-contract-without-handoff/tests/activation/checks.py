import rewardkit as rk
import skill_eval_criteria  # noqa: F401


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is(
    name="first_skill_read_is:codex-task",
    expected="codex-task",
    recognized="codex-task,goal-framer,handoff",
)
