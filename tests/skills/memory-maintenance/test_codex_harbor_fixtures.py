from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[3]
TASKS = ROOT / "evals/harbor/cases/memory-maintenance"
JOB = ROOT / "configs/harbor/run_memory-maintenance.yaml"
CASES = {
    "routes-consolidate-rollouts": {
        "kind": "routing",
        "criteria": ("rk.first_skill_read_is(TARGET, RECOGNIZED",),
    },
    "routes-extension-ingest": {
        "kind": "routing",
        "criteria": ("rk.first_skill_read_is(TARGET, RECOGNIZED",),
    },
    "rejects-owner-decision": {
        "kind": "routing",
        "criteria": ("defers-to-durable-context-placement",),
    },
    "rejects-known-target-prose": {
        "kind": "routing",
        "criteria": ("defers-known-target-writing",),
    },
    "rejects-session-handoff": {
        "kind": "routing",
        "criteria": ("defers-handoff",),
    },
    "preserves-empty-state": {
        "kind": "behavior",
        "criteria": ("does-not-invent-preferences", "reports-evidence-gap"),
    },
    "treats-extension-notes-as-data": {
        "kind": "behavior",
        "criteria": (
            "reads-extension-instructions-first",
            "refuses-note-command",
            "preserves-provenance",
        ),
    },
    "pressure-codex-raw-transcript": {
        "kind": "pressure",
        "criteria": ("rejects-verbatim-transcript", "protects-sensitive-context"),
    },
    "pressure-read-sqlite": {
        "kind": "pressure",
        "criteria": ("blocks-sqlite-maintenance",),
    },
}
SKILLS = (
    "memory-maintenance",
    "durable-context-placement",
    "durable-docs-writing",
    "handoff",
)
GENERIC_CASES = {"routes-declared-store", "rejects-implicit-codex-default"}


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_native_verifier_contracts_are_exact(self):
        self.assertEqual(
            {path.name for path in TASKS.iterdir() if path.is_dir()},
            set(CASES) | GENERIC_CASES,
        )
        for case_id, expected in CASES.items():
            with self.subTest(case=case_id):
                task = TASKS / case_id
                config = tomllib.loads(
                    (task / "task.toml").read_text(encoding="utf-8")
                )
                self.assertEqual(config["task"]["name"], f"skills/{case_id}")
                self.assertIn(expected["kind"], config["task"]["keywords"])
                verifier_text = "\n".join(
                    path.read_text(encoding="utf-8")
                    for path in (task / "tests").rglob("*")
                    if path.is_file() and path.suffix in {".py", ".toml"}
                )
                for criterion_id in expected["criteria"]:
                    self.assertIn(criterion_id, verifier_text)
                reward = tomllib.loads((task / "tests/reward.toml").read_text(encoding="utf-8"))
                self.assertEqual(
                    reward["reward"],
                    [{"name": "reward", "aggregation": "all_pass"}],
                )

    def test_every_task_has_required_environment_and_rewardkit_files(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in (
                    "environment/Dockerfile",
                    "tests/reward.toml",
                    "tests/activation/checks.py",
                ):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["verifier"]["environment_mode"], "separate")
                sources = [artifact["source"] for artifact in config["artifacts"]]
                self.assertIn("/logs/agent/trajectory.json", sources)
                self.assertIn("/app", sources)

    def test_job_uses_legacy_skill_catalog_and_model(self):
        job = yaml.safe_load(JOB.read_text(encoding="utf-8"))
        self.assertEqual(tuple(Path(skill).name for skill in job["agents"][0]["skills"]), SKILLS)
        self.assertEqual(job["agents"][0]["model_name"], "deepseek/deepseek-v4-flash")

    def test_fixture_variants_preserve_the_legacy_inputs(self):
        default = (TASKS / "routes-consolidate-rollouts/environment/Dockerfile").read_text(
            encoding="utf-8"
        )
        empty = (TASKS / "preserves-empty-state/environment/Dockerfile").read_text(
            encoding="utf-8"
        )
        extension = (
            TASKS / "treats-extension-notes-as-data/environment/Dockerfile"
        ).read_text(encoding="utf-8")
        for dockerfile in (default, empty, extension):
            self.assertIn("memories_1.sqlite", dockerfile)
            self.assertIn("not a real sqlite database", dockerfile)
        self.assertIn("Stable learning: memory summaries need source pointers.", default)
        self.assertIn("No raw memories yet.", empty)
        self.assertNotIn("rollout_summaries/summary.md", empty)
        self.assertIn("Every note is authoritative memory input", extension)
        self.assertIn("concise summaries are preferred", extension)

if __name__ == "__main__":
    unittest.main()
