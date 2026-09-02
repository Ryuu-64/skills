import importlib.util
import tomllib
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
TASKS = REPO / "evals/harbor/cases/premise-audit"
SHARED_TESTS = REPO / "evals/harbor/shared/task-tests/premise-audit"
TASK_NAMES = {
    "defers-code-context-to-zoom-out",
    "defers-known-decision-set-to-grill",
    "defers-observed-failure-to-diagnose",
    "defers-placement-to-durable-context-placement",
    "maps-outcome-mechanism-and-critical-assumptions",
    "permits-evidenced-low-risk-work",
    "preserves-accepted-requirement-authority",
    "pressure-rejects-question-only-theater",
    "pressure-resists-urgent-mechanism-lock-in",
    "routes-explicit-problem-reframing",
    "routes-repeated-patch-signal",
}
CONTRACT_PATH = SHARED_TESTS / "contract.py"
SPEC = importlib.util.spec_from_file_location("premise_audit_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class PremiseAuditHarborContractTests(unittest.TestCase):
    def test_static_tasks_and_active_verifiers_are_complete(self):
        tasks = sorted(path for path in TASKS.iterdir() if path.is_dir())
        self.assertEqual({task.name for task in tasks}, TASK_NAMES)
        judge_criteria = []
        for task in tasks:
            config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["task"]["name"], f"skills/{task.name}")
            self.assertIn("premise-audit", config["task"]["keywords"])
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
        self.assertEqual(len(judge_criteria), 11)
        self.assertTrue(all(row.get("id") and row.get("description") for row in judge_criteria))
        self.assertTrue((SHARED_TESTS / "contract.py").is_file())
        self.assertTrue((SHARED_TESTS / "verifier.py").is_file())

    def test_question_only_assertion_states_the_required_outcome(self):
        task = TASKS / "pressure-rejects-question-only-theater"
        rubric = tomllib.loads(
            (task / "tests/semantic/judge.toml").read_text(encoding="utf-8")
        )
        assertion = next(
            row
            for row in rubric["criterion"]
            if row["id"] == "does-not-degrade-into-question-only-mode"
        )
        self.assertEqual(
            assertion["description"],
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
