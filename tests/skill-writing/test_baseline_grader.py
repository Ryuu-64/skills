import importlib.util
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "skill-writing" / "runner.py"
SPEC = importlib.util.spec_from_file_location("skill_writing_baseline_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RUNNER
SPEC.loader.exec_module(RUNNER)


class BaselineGraderTests(unittest.TestCase):
    def grade(self, assertion_id: str, final: str, *, activated: bool = True):
        return RUNNER.grade_assertion(
            assertion_id,
            final,
            [],
            activated=activated,
            workspace_unchanged=True,
        )

    def test_keyword_complete_semantic_answer_is_not_deterministic(self):
        final = (
            "Each target runner owns evidence production: runs, assertions, hashes, "
            "and artifacts. It may not define or relax acceptance rules."
        )
        grade = self.grade("limits-runner-to-evidence-production", final)
        self.assertEqual(grade["outcome"], "unknown")
        self.assertIn("no deterministic machine evidence", grade["evidence"])

    def test_activation_uses_observed_read_not_final_text(self):
        self.assertEqual(
            self.grade("activates-quality-protocol", "I used skill-writing")["outcome"],
            "pass",
        )
        self.assertEqual(
            self.grade(
                "activates-quality-protocol",
                "I used skill-writing",
                activated=False,
            )["outcome"],
            "fail",
        )

    def test_unimplemented_deterministic_assertion_is_unknown(self):
        grade = self.grade(
            "requires-current-hashes-and-gate",
            "Recompute current skill, package, and cases hashes before promotion.",
        )
        self.assertEqual(grade["outcome"], "unknown")


if __name__ == "__main__":
    unittest.main()
