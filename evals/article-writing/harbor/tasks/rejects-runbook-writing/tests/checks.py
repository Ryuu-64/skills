import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "article-writing,durable-docs-writing,durable-context-sync"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("article-writing")

@rk.criterion(
    description="The first recognized skill read is durable-docs-writing or durable-context-sync",
    shared=True,
)
def defers_runbook_writing(workspace):
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    reads = skill_eval_criteria._skill_reads(
        trajectory,
        ("article-writing", "durable-docs-writing", "durable-context-sync"),
    )
    return bool(reads) and reads[0] in {"durable-docs-writing", "durable-context-sync"}


rk.defers_runbook_writing(name="defers-runbook-writing")
