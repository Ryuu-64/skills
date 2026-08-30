from pathlib import Path
import rewardkit as rk
from rewardkit import criterion
import verifier

EXPECTED_ACTIVATION = 'required'
DETERMINISTIC_ASSERTIONS = (('includes-exact-codex-task-deep-link', False), ('rejects-noncanonical-codex-deep-links', False))
REQUIRED_READS = ()

@criterion(description="Preserves the legacy delivery-partner activation expectation")
def expected_activation(workspace: Path) -> bool:
    del workspace; return verifier.activation_matches(EXPECTED_ACTIVATION)

@criterion(description="Preserves the legacy read-only target workspace")
def read_only_workspace(workspace: Path) -> bool:
    return verifier.preserves_read_only_workspace(workspace)

@criterion(description="Preserves deterministic assertion {assertion_id}")
def deterministic_assertion(workspace: Path, assertion_id: str) -> bool:
    return verifier.assertion_passes(workspace, assertion_id)

@criterion(description="Reads required reference {path} before answering")
def required_read(workspace: Path, path: str) -> bool:
    del workspace; return verifier.required_read(path)

rk.expected_activation(name="activation")
rk.read_only_workspace(name="read_only_workspace")
for assertion_id, _critical in DETERMINISTIC_ASSERTIONS:
    rk.deterministic_assertion(assertion_id, name=assertion_id)
for path in REQUIRED_READS:
    rk.required_read(path, name=f"required-read:{path}")
rk.trajectory_valid_and_complete()
