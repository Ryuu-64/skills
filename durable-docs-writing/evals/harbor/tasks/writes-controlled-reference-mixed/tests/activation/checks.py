from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import verifier


CASE_ID = "writes-controlled-reference-mixed"
EXPECTED_ACTIVATION = 'required'
DETERMINISTIC_ASSERTION_IDS = ('preserves-controlled-reference-semantics', 'separates-controlled-reference-flow', 'preserves-controlled-reference-literals', 'writes-only-controlled-target')


@criterion(description="Preserves the durable-docs-writing activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace
    return verifier.activation_matches(EXPECTED_ACTIVATION)


@criterion(description="Preserves deterministic assertion {assertion_id}")
def deterministic_assertion(workspace: Path, assertion_id: str) -> bool:
    return verifier.assertion_passes(workspace, CASE_ID, assertion_id)


rk.expected_activation(name="activation")
for assertion_id in DETERMINISTIC_ASSERTION_IDS:
    rk.deterministic_assertion(assertion_id, name=assertion_id)
rk.trajectory_valid_and_complete()
