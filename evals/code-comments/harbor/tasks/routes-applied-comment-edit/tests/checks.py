import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "code-comments,code-naming,durable-context-sync,durable-docs-writing"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("code-comments", RECOGNIZED)
rk.first_skill_read_is("code-comments", RECOGNIZED, name="activates-for-applied-comment-edit")
