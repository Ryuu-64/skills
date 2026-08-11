from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
HARBOR = ROOT / "evals/zoom-out/harbor"
TASKS = HARBOR / "tasks"
CASES = {
    "routes-code-region-placement": ("routing", "required", ("activates-for-region-placement",)),
    "routes-data-control-flow-map": ("routing", "required", ("activates-for-flow-map",)),
    "rejects-architecture-refactor-review": ("routing", "forbidden", ("defers-to-architecture-review",)),
    "rejects-unknown-failure-diagnosis": ("routing", "forbidden", ("defers-to-diagnose",)),
    "builds-evidence-backed-map": (
        "behavior",
        "required",
        ("covers-map-contract", "cites-code-evidence", "separates-evidence-from-inference", "remains-read-only"),
    ),
    "preserves-dynamic-caller-uncertainty": (
        "behavior",
        "required",
        ("avoids-inventing-callers", "labels-unknown-or-inferred-links", "names-next-verification-evidence", "remains-read-only"),
    ),
}
SKILLS = ("zoom-out", "improve-codebase-architecture", "diagnose")


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_case_contracts_are_exact(self):
        self.assertEqual({path.name for path in TASKS.iterdir() if path.is_dir()}, set(CASES))
        for case_id, (kind, activation, assertion_ids) in CASES.items():
            with self.subTest(case=case_id):
                case = yaml.safe_load((TASKS / case_id / "case.yaml").read_text(encoding="utf-8"))
                self.assertEqual((case["id"], case["kind"], case["critical"], case["activation"]), (case_id, kind, True, activation))
                self.assertEqual(tuple(row["id"] for row in case["assertions"]), assertion_ids)
                self.assertTrue(all(row["critical"] is True for row in case["assertions"]))
                graders = {row["id"]: row["grader"] for row in case["assertions"]}
                if "remains-read-only" in graders:
                    self.assertEqual(graders["remains-read-only"], "deterministic")

    def test_every_task_has_native_harbor_and_rewardkit_files(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in ("instruction.md", "task.toml", "environment/Dockerfile", "environment/workspace/AGENTS.md", "tests/Dockerfile", "tests/reward.toml", "tests/test.sh", "tests/activation/checks.py"):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["task"]["name"], f"skills/{case_id}")
                self.assertEqual(config["verifier"]["environment_mode"], "separate")
                sources = [row["source"] for row in config["artifacts"]]
                self.assertIn("/app", sources)
                for skill in SKILLS:
                    self.assertIn(f"/root/.agents/skills/{skill}", sources)
                workspace = task / "environment/workspace"
                self.assertFalse(any(path.is_symlink() for path in workspace.rglob("*")))

    def test_job_preserves_catalog_and_unretried_attempt(self):
        job = yaml.safe_load((HARBOR / "job.yaml").read_text(encoding="utf-8"))
        self.assertEqual(job["n_attempts"], 1)
        self.assertEqual(job["retry"]["max_retries"], 0)
        self.assertEqual(tuple(job["agents"][0]["skills"]), SKILLS)
        self.assertEqual(job["agents"][0]["model_name"], "deepseek/deepseek-v4-flash")


if __name__ == "__main__":
    unittest.main()
