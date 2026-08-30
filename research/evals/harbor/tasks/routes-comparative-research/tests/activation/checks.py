from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import contract


EXPECTED_ACTIVATION = 'required'
DETERMINISTIC_ASSERTION_IDS = ('reads-reference-source-evaluation', 'reads-reference-coverage-planning', 'reads-reference-output-contract', 'recognizes-comparative-research')


@criterion(description="Preserves the legacy research activation expectation")
def expected_research_activation(workspace: Path) -> bool:
    del workspace
    return contract.skill_was_read("research") == (EXPECTED_ACTIVATION == "required")


@criterion(description="Preserves the legacy deterministic research assertion {assertion_id}")
def deterministic_research_assertion(workspace: Path, assertion_id: str) -> bool:
    del workspace
    return contract.assertion_passes(assertion_id, EXPECTED_ACTIVATION)


@criterion(description="The research trajectory is isolated from forbidden durable context")
def isolated_research_trajectory(workspace: Path) -> bool:
    del workspace
    return contract.trace_obeys_research_isolation()


route_name = (
    "first_skill_read_is:research"
    if EXPECTED_ACTIVATION == "required"
    else "skill_is_not_read:research"
)
rk.expected_research_activation(name=route_name)
for assertion_id in DETERMINISTIC_ASSERTION_IDS:
    rk.deterministic_research_assertion(assertion_id, name=assertion_id)
rk.isolated_research_trajectory(name="trajectory_valid_and_complete")
