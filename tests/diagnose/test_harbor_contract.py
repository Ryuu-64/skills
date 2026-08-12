import importlib.util
import unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[2];PATH=REPO/"evals/diagnose/harbor/adapter/src/diagnose_harbor_adapter/contract.py";SPEC=importlib.util.spec_from_file_location("diagnose_harbor_contract",PATH);contract=importlib.util.module_from_spec(SPEC);assert SPEC.loader;SPEC.loader.exec_module(contract)
class DiagnoseHarborContractTests(unittest.TestCase):
 def test_python_cache_is_rebuildable_but_business_change_is_material(self):
  before={"checkout.py":"a"};self.assertEqual(contract.material_changes(before,{"checkout.py":"a","__pycache__/checkout.pyc":"b"}),[]);self.assertEqual(contract.material_changes(before,{"checkout.py":"b"}),["checkout.py"])
 def test_first_adjacent_skill_read_preserves_tdd_route(self):
  steps=[{"source":"agent","tool_calls":[{"function_name":"exec_command","arguments":{"cmd":"cat /root/.agents/skills/tdd/SKILL.md"}}]}];self.assertEqual(contract.first_skill_read(steps),"tdd")
if __name__=="__main__":unittest.main()
