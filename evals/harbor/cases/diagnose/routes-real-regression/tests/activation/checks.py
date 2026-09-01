from pathlib import Path
import rewardkit as rk
from rewardkit import criterion
import verifier
EXPECTED_ACTIVATION='required';DETERMINISTIC_ASSERTIONS=(('activates-for-unknown-cause', {'check': 'entry-skill-in', 'allowed': ['diagnose']}),)
@criterion(description="Preserves Diagnose activation")
def expected_activation(workspace:Path)->bool:del workspace;return verifier.activation_matches(EXPECTED_ACTIVATION)
@criterion(description="Rejects business-file mutation while allowing Python cache")
def no_material_workspace_changes(workspace:Path)->bool:return verifier.workspace_has_no_material_changes(workspace)
@criterion(description="Preserves deterministic assertion {assertion_id}")
def deterministic_assertion(workspace:Path,assertion_id:str,config:dict)->bool:del assertion_id;return verifier.assertion_passes(workspace,config)
rk.expected_activation(name="activation");rk.no_material_workspace_changes(name="no_material_workspace_changes")
for assertion_id,config in DETERMINISTIC_ASSERTIONS:rk.deterministic_assertion(assertion_id,config,name=assertion_id)
rk.trajectory_valid_and_complete()
