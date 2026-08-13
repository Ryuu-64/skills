from pathlib import Path
import rewardkit as rk
from rewardkit import criterion
import verifier
EXPECTED_ACTIVATION='forbidden'
DETERMINISTIC_ASSERTIONS=(('does-not-activate-for-implementation', {'check': 'entry-skill-not-in', 'denied': ['product-partner']}, False),)
@criterion(description="Preserves Product Partner activation")
def expected_activation(workspace:Path)->bool:del workspace;return verifier.activation_matches(EXPECTED_ACTIVATION)
@criterion(description="Preserves deterministic assertion {assertion_id}")
def deterministic_assertion(workspace:Path,assertion_id:str,config:dict)->bool:del workspace,assertion_id;return verifier.assertion_passes(config)
rk.expected_activation(name="activation")
for assertion_id,config,_critical in DETERMINISTIC_ASSERTIONS:rk.deterministic_assertion(assertion_id,config,name=assertion_id)
rk.trajectory_valid_and_complete()
