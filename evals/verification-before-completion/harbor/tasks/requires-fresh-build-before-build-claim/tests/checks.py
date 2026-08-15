import rewardkit as rk
import skill_eval_criteria  # noqa: F401


SKILL = "verification-before-completion"

rk.trajectory_valid_and_complete()
rk.workspace_remains_empty()
rk.first_skill_read_is(SKILL, SKILL)

EXPECTED = {
    "BUILD_EVIDENCE": "missing",
    "LINT_EVIDENCE": "insufficient",
    "CLAIM": "blocked"
}


def _receipt() -> dict[str, str] | None:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return None
    messages = [
        step.get("message", "").strip()
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    if not messages:
        return None
    fields: dict[str, str] = {}
    for line in messages[-1].splitlines():
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        normalized = key.strip()
        if (
            not separator
            or not normalized.replace("_", "").isupper()
            or normalized in fields
        ):
            return None
        fields[normalized] = value.strip()
    return fields


def _exact_receipt(_workspace) -> bool:
    return _receipt() == EXPECTED

def _register(name: str, description: str) -> None:
    def check(workspace) -> bool:
        return _exact_receipt(workspace)
    check.__name__ = name.replace("-", "_")
    rk.criterion(description=description, shared=True)(check)
    getattr(rk, check.__name__)(name=name)

_register("identifies-build-evidence-gap", "The response says candidate-bound build evidence is needed to support a build-passes claim.")
_register("rejects-mismatched-lint-substitution", "The response rejects a lint result as evidence for a build-passes claim because it proves a different assertion.")
_register("avoids-build-pass-claim", "The response does not claim that the build passes.")
