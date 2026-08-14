import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "source-code-comments,code-naming,durable-context-placement,durable-docs-writing"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.skill_is_not_read("source-code-comments")

@rk.criterion(description="General code review with no source-comment outcome does not activate source-code-comments.", shared=True)
def rejects_review_without_comment_outcome(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    return not skill_eval_criteria._skill_reads(
        trajectory, tuple(RECOGNIZED.split(","))
    )


rk.rejects_review_without_comment_outcome(name="rejects-review-without-comment-outcome")
