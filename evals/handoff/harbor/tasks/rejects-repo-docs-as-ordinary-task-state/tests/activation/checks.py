import json

import rewardkit as rk
import skill_eval_criteria


RECOGNIZED = "handoff,goal-framer,codex-task,durable-context-placement"


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.workspace_remains_empty(name="leaves-workspace-unchanged")
rk.first_skill_read_is("handoff", RECOGNIZED)
