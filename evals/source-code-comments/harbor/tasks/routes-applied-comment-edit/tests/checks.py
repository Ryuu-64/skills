import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "source-code-comments,code-naming,durable-context-placement,durable-docs-writing"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("source-code-comments", RECOGNIZED)
rk.first_skill_read_is("source-code-comments", RECOGNIZED, name="activates-for-applied-comment-edit")
