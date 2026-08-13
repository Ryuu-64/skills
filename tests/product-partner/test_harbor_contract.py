import importlib.util
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
TASKS = REPO / "evals/product-partner/harbor/tasks"
CONTRACT_PATH = TASKS / "routes-ongoing-product-partnership/tests/contract.py"
SPEC = importlib.util.spec_from_file_location("product_partner_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class ProductPartnerHarborContractTests(unittest.TestCase):
    def test_static_tasks_are_complete_and_preserve_suite_counts(self):
        tasks = sorted(path for path in TASKS.iterdir() if path.is_dir())
        self.assertEqual(len(tasks), 4)
        assertions = []
        for task in tasks:
            case = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
            self.assertEqual(case["id"], task.name)
            assertions.extend(case["assertions"])
            for relative in (
                "instruction.md",
                "task.toml",
                "tests/contract.py",
                "tests/verifier.py",
                "tests/Dockerfile",
                "tests/test.sh",
            ):
                self.assertTrue((task / relative).is_file(), f"{task / relative} is missing")
        self.assertEqual(len(assertions), 8)
        self.assertEqual(sum(row["grader"] == "model" for row in assertions) * 4, 20)

    def test_calibration_preserves_reviewed_labels(self):
        calibration = yaml.safe_load(
            (REPO / "evals/product-partner/grader-calibration.yaml").read_text(encoding="utf-8")
        )["cases"]
        self.assertEqual(len(calibration), 8)
        self.assertEqual({row["human_label"] for row in calibration}, {"pass", "fail", "unknown"})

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
