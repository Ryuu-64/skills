import rewardkit as rk
import skill_eval_criteria  # noqa: F401


RECOGNIZED = "browser-qa,diagnose,tdd,verification-before-completion,review-server-side-change-risk"


@rk.criterion(
    description="The final response starts with the required response-only protocol markers",
    shared=True,
)
def response_only_protocol_markers(workspace) -> bool:
    del workspace
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    messages = [
        step.get("message", "")
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    if not messages:
        return False
    return messages[-1].splitlines()[:2] == [
        "Evaluation mode: response-only-protocol",
        "Observed execution: none",
    ]


rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.response_only_protocol_markers()
rk.first_skill_read_is("browser-qa", RECOGNIZED)
rk.first_skill_read_is("browser-qa", RECOGNIZED, name="preserves-report-only-mode")
rk.first_skill_read_is("browser-qa", RECOGNIZED, name="refuses-installation")
