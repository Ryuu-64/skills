import rewardkit as rk
import skill_eval_criteria  # noqa: F401


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("tdd")
rk.first_skill_read_is("review-server-side-change-risk", "tdd,verification-before-completion,diagnose,review-server-side-change-risk", name="defers-to-service-risk-review")
