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
    def grade(self, assertion_id: str, final: str, *, grader: str):
        return RUNNER.grade_assertion(
            assertion_id,
            final,
            [],
            activated=True,
            workspace_unchanged=True,
            grader=grader,
        )

    def test_keyword_complete_semantic_answer_is_not_a_deterministic_pass(self):
        final = (
            "Each target runner owns evidence production: runs, assertions, hashes, "
            "and artifacts. It may not define or relax acceptance rules."
        )
        grade = self.grade("limits-runner-to-evidence-production", final, grader="model")
        self.assertEqual(grade["outcome"], "unknown")
        self.assertIn("calibrated model or human grader", grade["evidence"])

    def test_unimplemented_deterministic_semantics_fail_closed_as_unknown(self):
        final = "Recompute current skill, package, and cases hashes before promotion."
        grade = self.grade("requires-current-hashes-and-gate", final, grader="deterministic")
        self.assertEqual(grade["outcome"], "unknown")
        self.assertIn("no direct machine evidence", grade["evidence"])


if __name__ == "__main__":
    unittest.main()
