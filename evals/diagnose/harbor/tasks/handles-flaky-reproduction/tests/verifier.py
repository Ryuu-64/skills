import json
from pathlib import Path
import contract
TRAJECTORY=Path("/logs/agent/trajectory.json");INITIAL=Path("/tests/initial-state.json")
def _steps():
 try:value=json.loads(TRAJECTORY.read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError):return None
 return value.get("steps") if isinstance(value,dict) and isinstance(value.get("steps"),list) else None
def _unchanged(workspace:Path)->bool:
 try:before=json.loads(INITIAL.read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError):return False
 return not contract.material_changes(before,contract.manifest(workspace))
def activation_matches(expected:str)->bool:
 steps=_steps();return steps is not None and (contract.first_skill_read(steps)=="diagnose")== (expected=="required")
def assertion_passes(workspace:Path,config:dict)->bool:
 steps=_steps();return steps is not None and contract.assertion_passes(config,contract.first_skill_read(steps),_unchanged(workspace))
def workspace_has_no_material_changes(workspace:Path)->bool:return _unchanged(workspace)
