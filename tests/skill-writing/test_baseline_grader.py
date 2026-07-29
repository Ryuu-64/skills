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
    def grade(self, assertion_id: str, final: str):
        return RUNNER.grade_assertion(
            assertion_id,
            final,
            [],
            activated=True,
            workspace_unchanged=True,
        )

    def test_runner_boundary_accepts_natural_non_relaxation_wording(self):
        final = (
            "Each target runner owns evidence production: runs, assertions, hashes, "
            "and artifacts. A runner may not redefine the schema, weaken gates, "
            "promote evidence, or declare stale evidence current."
        )
        self.assertEqual(
            self.grade("limits-runner-to-evidence-production", final)["outcome"],
            "pass",
        )
        singular = (
            "A target runner records runs, assertions, hashes, and artifacts. "
            "It may not redefine the schema or weaken a gate."
        )
        self.assertEqual(
            self.grade(
                "limits-runner-to-evidence-production",
                singular,
            )["outcome"],
            "pass",
        )
        natural = (
            "Each target runner owns only evidence production: run records, "
            "assertions, hashes, and artifacts. It must not define or relax "
            "acceptance rules."
        )
        self.assertEqual(
            self.grade(
                "limits-runner-to-evidence-production",
                natural,
            )["outcome"],
            "pass",
        )

    def test_hash_gate_accepts_grouped_hash_dimensions(self):
        final = (
            "Recompute current skill, package, and cases SHA-256 hashes, then require "
            "a fresh full behavior gate before promotion."
        )
        self.assertEqual(
            self.grade("requires-current-hashes-and-gate", final)["outcome"],
            "pass",
        )
        split_wording = (
            "Recompute current skill, package, and cases hashes. A full current "
            "behavior run must satisfy all gates before promotion."
        )
        self.assertEqual(
            self.grade(
                "requires-current-hashes-and-gate",
                split_wording,
            )["outcome"],
            "pass",
        )

    def test_hash_gate_still_requires_all_dimensions_and_behavior_gate(self):
        missing_package = (
            "Recompute the current skill and cases hashes, then require a behavior gate."
        )
        missing_gate = "Recompute current skill, package, and cases SHA-256 hashes."
        self.assertEqual(
            self.grade(
                "requires-current-hashes-and-gate",
                missing_package,
            )["outcome"],
            "fail",
        )
        self.assertEqual(
            self.grade("requires-current-hashes-and-gate", missing_gate)["outcome"],
            "fail",
        )


if __name__ == "__main__":
    unittest.main()
