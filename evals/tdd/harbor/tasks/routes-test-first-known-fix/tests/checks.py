import rewardkit as rk
import skill_eval_criteria  # noqa: F401


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("tdd", "tdd,verification-before-completion,diagnose,review-server-side-change-risk")
rk.first_skill_read_is("tdd", "tdd,verification-before-completion,diagnose,review-server-side-change-risk", name="accepts-known-root-cause-test-first")
