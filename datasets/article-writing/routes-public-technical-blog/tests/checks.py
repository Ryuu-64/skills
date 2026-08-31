import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "article-writing,durable-docs-writing,durable-context-placement"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is("article-writing", RECOGNIZED)
rk.first_skill_read_is("article-writing", RECOGNIZED, name="activates-public-article-writing")
