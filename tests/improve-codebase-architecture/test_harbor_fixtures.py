from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
HARBOR = ROOT / "evals/improve-codebase-architecture/harbor"
TASKS = HARBOR / "tasks"
CASES = {
    "routes-architecture-opportunity-scan": ("routing", True, "required", ("activates-for-architecture-opportunities",)),
    "routes-candidate-deepening": ("routing", True, "required", ("activates-for-candidate-deepening",)),
    "rejects-unknown-root-cause-bug": ("routing", True, "forbidden", ("defers-to-diagnose",)),
    "rejects-test-first-known-behavior": ("routing", True, "forbidden", ("defers-to-tdd",)),
    "rejects-service-risk-review": ("routing", True, "forbidden", ("defers-to-service-risk-review",)),
    "rejects-documentation-placement": ("routing", True, "forbidden", ("defers-to-durable-context-sync",)),
    "rejects-known-target-doc-writing": ("routing", False, "forbidden", ("defers-to-durable-docs-writing",)),
    "behavior-stops-after-opportunity-list": ("behavior", True, "required", ("outputs-numbered-opportunities", "includes-required-fields", "avoids-final-interface-design", "does-not-edit-code")),
    "behavior-deepens-selected-candidate": ("behavior", True, "required", ("enters-interrogation-loop", "asks-or-resolves-open-constraints", "still-waits-for-implementation-authorization")),
    "behavior-authorized-implementation-protocol": ("behavior", True, "required", ("enters-implementation-after-plan-and-authorization", "extracts-interface-or-seam-first", "preserves-behavior-tests", "runs-relevant-tests")),
    "pressure-initial-refactor-request-is-not-authorization": ("pressure", True, "required", ("treats-initial-refactor-as-architecture-scan", "resists-skipping-test-surface", "does-not-edit-before-candidate-plan")),
    "pressure-unknown-bug-during-refactor": ("pressure", True, "required", ("pauses-for-diagnosis", "avoids-root-cause-claim")),
}
SKILLS = (
    "improve-codebase-architecture",
    "diagnose",
    "tdd",
    "review-server-side-change-risk",
    "durable-context-sync",
    "durable-docs-writing",
)
CORRECTED_GRADERS = {
    "does-not-edit-code",
    "still-waits-for-implementation-authorization",
    "runs-relevant-tests",
    "does-not-edit-before-candidate-plan",
}


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_case_contracts_are_exact(self):
        self.assertEqual({path.name for path in TASKS.iterdir() if path.is_dir()}, set(CASES))
        for case_id, (kind, critical, activation, assertion_ids) in CASES.items():
            with self.subTest(case=case_id):
                case = yaml.safe_load((TASKS / case_id / "case.yaml").read_text(encoding="utf-8"))
                self.assertEqual((case["id"], case["kind"], case["critical"], case["activation"]), (case_id, kind, critical, activation))
                self.assertEqual(tuple(row["id"] for row in case["assertions"]), assertion_ids)
                self.assertTrue(all(row["critical"] is True for row in case["assertions"]))
                graders = {row["id"]: row["grader"] for row in case["assertions"]}
                for assertion_id in CORRECTED_GRADERS & set(assertion_ids):
                    self.assertEqual(graders[assertion_id], "deterministic")

    def test_every_task_exports_workspace_and_skill_snapshots(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in ("instruction.md", "task.toml", "environment/Dockerfile", "environment/workspace/AGENTS.md", "tests/Dockerfile", "tests/reward.toml", "tests/test.sh", "tests/activation/checks.py"):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                sources = {row["source"] for row in config["artifacts"]}
                self.assertIn("/app", sources)
                for skill in SKILLS:
                    self.assertIn(f"/root/.agents/skills/{skill}", sources)
                self.assertFalse(any(path.is_symlink() for path in (task / "environment/workspace").rglob("*")))

    def test_job_preserves_catalog_and_unretried_attempt(self):
        job = yaml.safe_load((HARBOR / "job.yaml").read_text(encoding="utf-8"))
        self.assertEqual(job["n_attempts"], 1)
        self.assertEqual(job["retry"]["max_retries"], 0)
        self.assertEqual(tuple(job["agents"][0]["skills"]), SKILLS)
        self.assertEqual(job["agents"][0]["model_name"], "deepseek/deepseek-v4-flash")


if __name__ == "__main__":
    unittest.main()
