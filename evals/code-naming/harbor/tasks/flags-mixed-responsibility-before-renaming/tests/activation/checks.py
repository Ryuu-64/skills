import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "code-naming,improve-codebase-architecture,source-code-comments"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("code-naming", RECOGNIZED)
