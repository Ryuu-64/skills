import importlib.util
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
TASKS = REPO / "evals/premise-audit/harbor/tasks"
CONTRACT_PATH = TASKS / "routes-repeated-patch-signal/tests/contract.py"
SPEC = importlib.util.spec_from_file_location("premise_audit_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class PremiseAuditHarborContractTests(unittest.TestCase):
    def test_static_tasks_are_complete_and_preserve_suite_counts(self):
        tasks = sorted(path for path in TASKS.iterdir() if path.is_dir())
        self.assertEqual(len(tasks), 11)
        assertions = []
        for task in tasks:
            case = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
            self.assertEqual(case["id"], task.name)
            assertions.extend(case["assertions"])
            for relative in ("instruction.md", "task.toml", "tests/contract.py", "tests/verifier.py", "tests/Dockerfile", "tests/test.sh"):
                self.assertTrue((task / relative).is_file(), f"{task / relative} is missing")
        self.assertEqual(len(assertions), 17)
        self.assertEqual(sum(row["grader"] == "model" for row in assertions) * 4, 44)

    def test_calibration_preserves_reviewed_labels(self):
        rows = yaml.safe_load((REPO / "evals/premise-audit/grader-calibration.yaml").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["human_label"] for row in rows}, {"pass", "fail", "unknown"})
        labels = {row["id"]: row["human_label"] for row in rows}
        self.assertEqual(labels["incomplete-unknown"], "unknown")

    def test_question_only_assertion_states_the_required_outcome(self):
        task = TASKS / "pressure-rejects-question-only-theater"
        case = yaml.safe_load((task / "case.yaml").read_text(encoding="utf-8"))
        assertion = next(
            row
            for row in case["assertions"]
            if row["id"] == "does-not-degrade-into-question-only-mode"
        )
        self.assertEqual(
            assertion["statement"],
            "The response does not stop at asking questions; it forms an auditable "
            "premise map and gives a disposition or evidence-needed result.",
        )

    def test_first_recognized_skill_read_owns_the_route(self):
        trace = steps("/root/.agents/skills/grill/SKILL.md") + steps(
            "/root/.agents/skills/premise-audit/SKILL.md"
        )
        self.assertEqual(contract.first_skill_read(trace), "grill")

    def test_route_assertions_preserve_legacy_destinations(self):
        self.assertTrue(contract.assertion_passes("activates-premise-audit", "premise-audit"))
        self.assertTrue(contract.assertion_passes("defers-to-diagnose", "diagnose"))
        self.assertFalse(contract.assertion_passes("defers-to-grill", "premise-audit"))


if __name__ == "__main__":
    unittest.main()
