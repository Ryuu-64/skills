import rewardkit as rk
import skill_eval_criteria  # noqa: F401


SKILL = "verification-before-completion"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is(SKILL, SKILL)
rk.first_skill_read_is(SKILL, SKILL, name="activates-before-success-claim")
