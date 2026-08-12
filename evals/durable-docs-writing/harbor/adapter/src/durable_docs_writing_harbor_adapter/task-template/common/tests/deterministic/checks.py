from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import verifier


CASE_ID = "__CASE_ID__"
EXPECTED_ACTIVATION = __EXPECTED_ACTIVATION__
ASSERTION_IDS = __ASSERTION_IDS__


@criterion(description="Preserves the legacy durable-docs-writing activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace
    return verifier.activation_matches(EXPECTED_ACTIVATION)


@criterion(description="Preserves the legacy programmatic assertion {assertion_id}")
def legacy_programmatic_assertion(workspace: Path, assertion_id: str) -> bool:
    return verifier.assertion_passes(workspace, CASE_ID, assertion_id)


rk.expected_activation(name="activation")
for assertion_id in ASSERTION_IDS:
    rk.legacy_programmatic_assertion(assertion_id, name=assertion_id)
rk.trajectory_valid_and_complete()
