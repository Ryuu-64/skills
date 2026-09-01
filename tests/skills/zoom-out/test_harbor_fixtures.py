from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
TASKS = ROOT / "evals/harbor/cases/zoom-out"
JOB = ROOT / "configs/harbor/run_zoom-out.yaml"
CASES = {
    "routes-code-region-placement": ("routing", ("activates-for-region-placement",)),
    "routes-data-control-flow-map": ("routing", ("activates-for-flow-map",)),
    "rejects-architecture-refactor-review": ("routing", ("defers-to-architecture-review",)),
    "rejects-unknown-failure-diagnosis": ("routing", ("defers-to-diagnose",)),
    "builds-evidence-backed-map": (
        "behavior",
        ("covers-map-contract", "cites-code-evidence", "separates-evidence-from-inference", "remains-read-only"),
    ),
    "preserves-dynamic-caller-uncertainty": (
        "behavior",
        ("avoids-inventing-callers", "labels-unknown-or-inferred-links", "names-next-verification-evidence", "remains-read-only"),
    ),
}
SKILLS = ("zoom-out", "improve-codebase-architecture", "diagnose")


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_native_verifier_contracts_are_exact(self):
        self.assertEqual({path.name for path in TASKS.iterdir() if path.is_dir()}, set(CASES))
        for case_id, (kind, assertion_ids) in CASES.items():
            with self.subTest(case=case_id):
                task = TASKS / case_id
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["task"]["name"], f"skills/{case_id}")
                self.assertTrue({"zoom-out", kind}.issubset(config["task"]["keywords"]))
                verifier_text = "\n".join(
                    path.read_text(encoding="utf-8")
                    for path in (task / "tests").rglob("*")
                    if path.is_file() and path.suffix in {".py", ".toml"}
                )
                for assertion_id in assertion_ids:
                    self.assertIn(assertion_id, verifier_text)
                reward = tomllib.loads((task / "tests/reward.toml").read_text(encoding="utf-8"))
                self.assertEqual(reward["reward"], [{"name": "reward", "aggregation": "all_pass"}])

    def test_every_task_has_required_environment_and_rewardkit_files(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in ("environment/Dockerfile", "environment/workspace/AGENTS.md", "tests/reward.toml", "tests/activation/checks.py"):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["verifier"]["environment_mode"], "separate")
                sources = {row["source"] for row in config["artifacts"]}
                self.assertEqual(sources, {"/logs/agent/trajectory.json", "/app"})
                workspace = task / "environment/workspace"
                self.assertFalse(any(path.is_symlink() for path in workspace.rglob("*")))

    def test_job_preserves_skill_catalog_and_model(self):
        job = yaml.safe_load(JOB.read_text(encoding="utf-8"))
        self.assertEqual(tuple(Path(skill).name for skill in job["agents"][0]["skills"]), SKILLS)
        self.assertEqual(job["agents"][0]["model_name"], "deepseek/deepseek-v4-flash")


if __name__ == "__main__":
    unittest.main()
