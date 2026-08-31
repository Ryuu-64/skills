import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "article-writing,durable-docs-writing,durable-context-placement"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("article-writing")

@rk.criterion(
    description="The first recognized skill read is durable-docs-writing or durable-context-placement",
    shared=True,
)
def defers_runbook_writing(workspace):
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    reads = skill_eval_criteria._skill_reads(
        trajectory,
        ("article-writing", "durable-docs-writing", "durable-context-placement"),
    )
    return bool(reads) and reads[0] in {"durable-docs-writing", "durable-context-placement"}


rk.defers_runbook_writing(name="defers-runbook-writing")
