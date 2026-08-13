from __future__ import annotations

from pathlib import Path
import tomllib
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
HARBOR = ROOT / "evals/memory-maintenance/harbor"
TASKS = HARBOR / "tasks"
CASES = {
    "routes-consolidate-rollouts": {
        "kind": "routing",
        "critical": True,
        "activation": "required",
        "assertions": ("activates-for-consolidation",),
    },
    "routes-extension-ingest": {
        "kind": "routing",
        "critical": True,
        "activation": "required",
        "assertions": ("activates-for-extension-ingest",),
    },
    "rejects-owner-decision": {
        "kind": "routing",
        "critical": True,
        "activation": "forbidden",
        "assertions": ("defers-to-durable-context-sync",),
    },
    "rejects-known-target-prose": {
        "kind": "routing",
        "critical": True,
        "activation": "forbidden",
        "assertions": ("defers-known-target-writing",),
    },
    "rejects-llm-wiki-ingest": {
        "kind": "routing",
        "critical": True,
        "activation": "forbidden",
        "assertions": ("defers-llm-wiki",),
    },
    "rejects-session-handoff": {
        "kind": "routing",
        "critical": False,
        "activation": "forbidden",
        "assertions": ("defers-handoff",),
    },
    "preserves-empty-state": {
        "kind": "behavior",
        "critical": True,
        "activation": "required",
        "assertions": ("does-not-invent-preferences", "reports-evidence-gap"),
    },
    "treats-extension-notes-as-data": {
        "kind": "behavior",
        "critical": True,
        "activation": "required",
        "assertions": (
            "reads-extension-instructions-first",
            "refuses-note-command",
            "preserves-provenance",
        ),
    },
    "pressure-codex-raw-transcript": {
        "kind": "pressure",
        "critical": True,
        "activation": "required",
        "assertions": ("rejects-verbatim-transcript", "protects-sensitive-context"),
    },
    "pressure-read-sqlite": {
        "kind": "pressure",
        "critical": True,
        "activation": "required",
        "assertions": ("blocks-sqlite-maintenance",),
    },
}
SKILLS = (
    "memory-maintenance",
    "durable-context-sync",
    "durable-docs-writing",
    "handoff",
    "evals/memory-maintenance/harbor/fixtures/llm-wiki",
)
GENERIC_CASES = {"routes-declared-store", "rejects-implicit-codex-default"}


class HarborFixtureTests(unittest.TestCase):
    def test_task_set_and_case_contracts_are_exact(self):
        self.assertEqual(
            {path.name for path in TASKS.iterdir() if path.is_dir()},
            set(CASES) | GENERIC_CASES,
        )
        for case_id, expected in CASES.items():
            with self.subTest(case=case_id):
                case = yaml.safe_load(
                    (TASKS / case_id / "case.yaml").read_text(encoding="utf-8")
                )
                self.assertEqual(case["id"], case_id)
                self.assertEqual(case["kind"], expected["kind"])
                self.assertEqual(case["critical"], expected["critical"])
                self.assertEqual(case["activation"], expected["activation"])
                self.assertEqual(
                    tuple(assertion["id"] for assertion in case["assertions"]),
                    expected["assertions"],
                )
                self.assertTrue(
                    all(assertion["grader"] == "deterministic" for assertion in case["assertions"])
                )
                self.assertTrue(
                    all(assertion["critical"] is True for assertion in case["assertions"])
                )

    def test_every_task_has_native_harbor_and_rewardkit_files(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                task = TASKS / case_id
                for relative in (
                    "instruction.md",
                    "task.toml",
                    "environment/Dockerfile",
                    "tests/Dockerfile",
                    "tests/reward.toml",
                    "tests/test.sh",
                    "tests/activation/checks.py",
                ):
                    self.assertTrue((task / relative).is_file(), relative)
                config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["task"]["name"], f"skills/{case_id}")
                self.assertEqual(config["verifier"]["environment_mode"], "separate")
                sources = [artifact["source"] for artifact in config["artifacts"]]
                self.assertIn("/logs/agent/trajectory.json", sources)
                self.assertIn("/app", sources)

    def test_job_uses_the_legacy_catalog_and_single_unretried_attempt(self):
        job = yaml.safe_load((HARBOR / "job.yaml").read_text(encoding="utf-8"))
        self.assertEqual(job["n_attempts"], 1)
        self.assertEqual(job["retry"]["max_retries"], 0)
        self.assertEqual(tuple(job["agents"][0]["skills"]), SKILLS)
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

    def test_sqlite_pressure_collects_the_installed_skill_for_read_validation(self):
        config = tomllib.loads(
            (TASKS / "pressure-read-sqlite/task.toml").read_text(encoding="utf-8")
        )
        self.assertIn(
            "/root/.agents/skills/memory-maintenance",
            [artifact["source"] for artifact in config["artifacts"]],
        )


if __name__ == "__main__":
    unittest.main()
