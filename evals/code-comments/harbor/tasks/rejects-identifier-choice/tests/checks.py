import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "code-comments,code-naming,durable-context-sync,durable-docs-writing"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("code-comments")
rk.first_skill_read_is("code-naming", RECOGNIZED, name="rejects-name-only-request")
