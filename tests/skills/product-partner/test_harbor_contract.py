import importlib.util
import tomllib
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
TASKS = REPO / "evals/harbor/cases/product-partner"
SHARED_TESTS = REPO / "evals/harbor/shared/task-tests/product-partner"
TASK_NAMES = {
    "rejects-implementation-request",
    "routes-mixed-product-and-implementation-request",
    "routes-ongoing-product-partnership",
    "separates-product-judgment",
}
CONTRACT_PATH = SHARED_TESTS / "contract.py"
SPEC = importlib.util.spec_from_file_location("product_partner_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class ProductPartnerHarborContractTests(unittest.TestCase):
    def test_static_tasks_and_active_verifiers_are_complete(self):
        tasks = sorted(path for path in TASKS.iterdir() if path.is_dir())
        self.assertEqual({task.name for task in tasks}, TASK_NAMES)
        judge_criteria = []
        for task in tasks:
            config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["task"]["name"], f"skills/{task.name}")
            self.assertIn("product-partner", config["task"]["keywords"])
            for relative in (
                "instruction.md",
                "environment/Dockerfile",
                "tests/reward.toml",
            ):
                self.assertTrue((task / relative).is_file(), f"{task / relative} is missing")
            for relative in ("tests/contract.py", "tests/verifier.py"):
                self.assertFalse(
                    (task / relative).exists(), f"{task / relative} must be shared"
                )
            reward = tomllib.loads((task / "tests/reward.toml").read_text(encoding="utf-8"))
            self.assertEqual(reward["reward"], [{"name": "reward", "aggregation": "all_pass"}])
            judge = task / "tests/semantic/judge.toml"
            if judge.is_file():
                judge_criteria.extend(
                    tomllib.loads(judge.read_text(encoding="utf-8")).get("criterion", [])
                )
        self.assertEqual(len(judge_criteria), 5)
        self.assertTrue(all(row.get("id") and row.get("description") for row in judge_criteria))
        self.assertTrue((SHARED_TESTS / "contract.py").is_file())
        self.assertTrue((SHARED_TESTS / "verifier.py").is_file())

    def test_first_recognized_skill_read_owns_the_route(self):
        trace = steps("/root/.agents/skills/grill/SKILL.md") + steps(
            "/root/.agents/skills/product-partner/SKILL.md"
        )
        self.assertEqual(contract.first_skill_read(trace), "grill")

    def test_entry_skill_checks_preserve_shared_runner_semantics(self):
        self.assertTrue(
            contract.assertion_passes(
                {"check": "entry-skill-in", "allowed": ["product-partner"]},
                "product-partner",
            )
        )
        self.assertTrue(
            contract.assertion_passes(
                {"check": "entry-skill-not-in", "denied": ["product-partner"]},
                None,
            )
        )


if __name__ == "__main__":
    unittest.main()
