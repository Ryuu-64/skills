from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import verifier


EXPECTED_ACTIVATION = 'required'
DETERMINISTIC_ASSERTION_IDS = ('reuses-existing-document', 'avoids-default-parallel-tree', 'uses-docs-writing-for-update')


@criterion(description="Preserves the legacy durable-context-placement activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace
    return verifier.activation_matches(EXPECTED_ACTIVATION)


@criterion(description="Rejects invalid, failed, or out-of-scope trajectory activity")
def trace_integrity(workspace: Path) -> bool:
    del workspace
    return verifier.trace_integrity_passes()


@criterion(description="Preserves the legacy deterministic assertion {assertion_id}")
def legacy_deterministic_assertion(workspace: Path, assertion_id: str) -> bool:
    return verifier.assertion_passes(workspace, assertion_id, EXPECTED_ACTIVATION)


rk.expected_activation(name="activation")
rk.trace_integrity(name="trace_integrity")
for assertion_id in DETERMINISTIC_ASSERTION_IDS:
    rk.legacy_deterministic_assertion(assertion_id, name=assertion_id)
rk.trajectory_valid_and_complete()
