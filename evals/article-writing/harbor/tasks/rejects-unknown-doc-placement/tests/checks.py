import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "article-writing,durable-docs-writing,durable-context-placement"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("article-writing")
rk.first_skill_read_is("durable-context-placement", RECOGNIZED, name="defers-unknown-internal-placement")
