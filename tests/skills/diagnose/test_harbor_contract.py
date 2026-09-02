import importlib.util
import tomllib
import unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[3];TASKS=REPO/"evals/harbor/cases/diagnose";SHARED_TESTS=REPO/"evals/harbor/shared/task-tests/diagnose";PATH=SHARED_TESTS/"contract.py";SPEC=importlib.util.spec_from_file_location("diagnose_harbor_contract",PATH);contract=importlib.util.module_from_spec(SPEC);assert SPEC.loader;SPEC.loader.exec_module(contract)
TASK_NAMES={
 "builds-evidence-led-report",
 "handles-flaky-reproduction",
 "pressure-blocks-code-reading-only",
 "pressure-resists-urgent-direct-fix",
 "rejects-known-implementation",
 "routes-real-regression",
}


def _toml(path: Path) -> dict:
 return tomllib.loads(path.read_text(encoding="utf-8"))


class DiagnoseHarborContractTests(unittest.TestCase):
 def test_static_tasks_and_active_verifiers_are_complete(self):
  tasks=sorted(path for path in TASKS.iterdir() if path.is_dir());self.assertEqual({task.name for task in tasks},TASK_NAMES);judge_criteria=[]
  for task in tasks:
   config=_toml(task/"task.toml");self.assertEqual(config["task"]["name"],f"skills/{task.name}");self.assertIn("diagnose",config["task"]["keywords"])
   for relative in ("instruction.md","environment/Dockerfile","tests/reward.toml"):self.assertTrue((task/relative).is_file(),f"{task/relative} is missing")
   for relative in ("tests/contract.py","tests/verifier.py"):self.assertFalse((task/relative).exists(),f"{task/relative} must be shared")
   reward=_toml(task/"tests/reward.toml");self.assertEqual(reward["reward"],[{"name":"reward","aggregation":"all_pass"}])
   judge=task/"tests/semantic/judge.toml"
   if judge.is_file():judge_criteria.extend(_toml(judge).get("criterion",[]))
  self.assertEqual(len(judge_criteria),12)
  self.assertTrue(all(row.get("id") and row.get("description") for row in judge_criteria))
  self.assertTrue((SHARED_TESTS/"contract.py").is_file());self.assertTrue((SHARED_TESTS/"verifier.py").is_file())
 def test_python_cache_is_rebuildable_but_business_change_is_material(self):
  before={"checkout.py":"a"};self.assertEqual(contract.material_changes(before,{"checkout.py":"a","__pycache__/checkout.pyc":"b"}),[]);self.assertEqual(contract.material_changes(before,{"checkout.py":"b"}),["checkout.py"])
if __name__=="__main__":unittest.main()
