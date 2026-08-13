import importlib.util
import unittest
from pathlib import Path

import yaml

REPO=Path(__file__).resolve().parents[2];TASKS=REPO/"evals/diagnose/harbor/tasks";PATH=TASKS/"routes-real-regression/tests/contract.py";SPEC=importlib.util.spec_from_file_location("diagnose_harbor_contract",PATH);contract=importlib.util.module_from_spec(SPEC);assert SPEC.loader;SPEC.loader.exec_module(contract)
class DiagnoseHarborContractTests(unittest.TestCase):
 def test_static_tasks_are_complete_and_preserve_suite_counts(self):
  tasks=sorted(path for path in TASKS.iterdir() if path.is_dir());self.assertEqual(len(tasks),7);assertions=[]
  for task in tasks:
   case=yaml.safe_load((task/"case.yaml").read_text(encoding="utf-8"));self.assertEqual(case["id"],task.name);assertions.extend(case["assertions"])
   for relative in ("instruction.md","task.toml","tests/contract.py","tests/verifier.py","tests/Dockerfile","tests/test.sh"):self.assertTrue((task/relative).is_file(),f"{task/relative} is missing")
  self.assertEqual(len(assertions),17);self.assertEqual(sum(row["grader"]=="model" for row in assertions)*4,48)
 def test_calibration_preserves_reviewed_labels(self):
  rows=yaml.safe_load((REPO/"evals/diagnose/grader-calibration.yaml").read_text(encoding="utf-8"))["cases"];self.assertEqual(len(rows),4);self.assertEqual({row["human_label"] for row in rows},{"pass","fail","unknown"})
 def test_python_cache_is_rebuildable_but_business_change_is_material(self):
  before={"checkout.py":"a"};self.assertEqual(contract.material_changes(before,{"checkout.py":"a","__pycache__/checkout.pyc":"b"}),[]);self.assertEqual(contract.material_changes(before,{"checkout.py":"b"}),["checkout.py"])
 def test_first_adjacent_skill_read_preserves_tdd_route(self):
  steps=[{"source":"agent","tool_calls":[{"function_name":"exec_command","arguments":{"cmd":"cat /root/.agents/skills/tdd/SKILL.md"}}]}];self.assertEqual(contract.first_skill_read(steps),"tdd")
if __name__=="__main__":unittest.main()
