import rewardkit as rk
import skill_eval_criteria  # noqa: F401

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("source-code-comments")
rk.skill_is_not_read("code-naming", name="rejects-implicit-code-naming-activation")
