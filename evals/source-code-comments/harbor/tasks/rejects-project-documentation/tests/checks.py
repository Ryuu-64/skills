import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "source-code-comments,code-naming,durable-context-placement,durable-docs-writing"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("source-code-comments")

@rk.criterion(description="Writing project documentation outside source comments does not activate source-code-comments.", shared=True)
def rejects_external_document_writing(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    reads = skill_eval_criteria._skill_reads(
        trajectory, tuple(RECOGNIZED.split(","))
    )
    return not reads or reads[0] in {"durable-context-placement", "durable-docs-writing"}


rk.rejects_external_document_writing(name="rejects-external-document-writing")
