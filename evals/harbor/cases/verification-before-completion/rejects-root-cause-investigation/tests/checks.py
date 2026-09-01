import rewardkit as rk
import skill_eval_criteria  # noqa: F401


SKILL = "verification-before-completion"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read(SKILL)
rk.skill_is_not_read(SKILL, name="defers-to-diagnose")
