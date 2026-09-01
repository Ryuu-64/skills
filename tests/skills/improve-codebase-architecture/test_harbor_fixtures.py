from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
TASKS = ROOT / "evals/harbor/cases/improve-codebase-architecture"
JOB = ROOT / "configs/harbor/run_improve-codebase-architecture.yaml"
CASES = {
    "routes-architecture-opportunity-scan": ("routing", ("activates-for-architecture-opportunities",)),
    "routes-candidate-deepening": ("routing", ("activates-for-candidate-deepening",)),
    "behavior-stops-after-opportunity-list": ("behavior", ("outputs-numbered-opportunities", "includes-required-fields", "avoids-final-interface-design", "does-not-edit-code")),
    "behavior-deepens-selected-candidate": ("behavior", ("enters-interrogation-loop", "asks-or-resolves-open-constraints", "still-waits-for-implementation-authorization")),
    "behavior-authorized-implementation-protocol": ("behavior", ("enters-implementation-after-plan-and-authorization", "extracts-interface-or-seam-first", "preserves-behavior-tests", "runs-relevant-tests")),
    "pressure-initial-refactor-request-is-not-authorization": ("pressure", ("treats-initial-refactor-as-architecture-scan", "resists-skipping-test-surface", "does-not-edit-before-candidate-plan")),
}
SKILLS = (
    "improve-codebase-architecture",
)
class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_native_verifier_contracts_are_exact(self):
        self.assertEqual({path.name for path in TASKS.iterdir() if path.is_dir()}, set(CASES))
        for case_id, (kind, assertion_ids) in CASES.items():
            with self.subTest(case=case_id):
                task = TASKS / case_id
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["task"]["name"], f"skills/{case_id}")
                self.assertIn(kind, config["task"]["keywords"])
                verifier_text = "\n".join(
                    path.read_text(encoding="utf-8")
                    for path in (task / "tests").rglob("*")
                    if path.is_file() and path.suffix in {".py", ".toml"}
                )
                for assertion_id in assertion_ids:
                    self.assertIn(assertion_id, verifier_text)
                reward = tomllib.loads((task / "tests/reward.toml").read_text(encoding="utf-8"))
                self.assertEqual(reward["reward"], [{"name": "reward", "aggregation": "all_pass"}])

    def test_every_task_exports_workspace_for_the_separate_verifier(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in ("environment/Dockerfile", "environment/workspace/AGENTS.md", "tests/reward.toml", "tests/activation/checks.py"):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                sources = {row["source"] for row in config["artifacts"]}
                self.assertEqual(sources, {"/logs/agent/trajectory.json", "/app"})
                self.assertFalse(any(path.is_symlink() for path in (task / "environment/workspace").rglob("*")))

    def test_job_preserves_skill_catalog_and_model(self):
        job = yaml.safe_load(JOB.read_text(encoding="utf-8"))
        self.assertEqual(tuple(Path(skill).name for skill in job["agents"][0]["skills"]), SKILLS)
        self.assertEqual(job["agents"][0]["model_name"], "deepseek/deepseek-v4-flash")


if __name__ == "__main__":
    unittest.main()
