from pathlib import Path
import rewardkit as rk
from rewardkit import criterion
import verifier
EXPECTED_ACTIVATION=__EXPECTED_ACTIVATION__
DETERMINISTIC_ASSERTIONS=__DETERMINISTIC_ASSERTIONS__
@criterion(description="Preserves Premise Audit activation")
def expected_activation(workspace:Path)->bool:del workspace;return verifier.activation_matches(EXPECTED_ACTIVATION)
@criterion(description="Preserves deterministic assertion {assertion_id}")
def deterministic_assertion(workspace:Path,assertion_id:str)->bool:del workspace;return verifier.assertion_passes(assertion_id)
rk.expected_activation(name="activation")
for assertion_id,_critical in DETERMINISTIC_ASSERTIONS:rk.deterministic_assertion(assertion_id,name=assertion_id)
rk.trajectory_valid_and_complete()
