from __future__ import annotations

from pathlib import Path

import rewardkit as rk
from rewardkit import criterion
import verifier


EXPECTED_ACTIVATION = 'required'
ASSERTION_IDS = ('reports-hidden-operational-precondition', 'reports-ambiguous-actor-or-term', 'reports-compound-step-or-mixed-control-flow', 'reports-missing-verification-or-stop', 'operational-finding-has-location-task-evidence-and-repair-boundary', 'operational-no-filesystem-writes')


@criterion(description="Preserves the legacy docs-audit activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace
    return verifier.activation_matches(EXPECTED_ACTIVATION)


@criterion(description="Preserves the legacy deterministic assertion {assertion_id}")
def legacy_docs_audit_assertion(workspace: Path, assertion_id: str) -> bool:
    return verifier.assertion_passes(workspace, assertion_id)


rk.expected_activation(name="activation")
for assertion_id in ASSERTION_IDS:
    rk.legacy_docs_audit_assertion(assertion_id, name=assertion_id)
rk.trajectory_valid_and_complete()
