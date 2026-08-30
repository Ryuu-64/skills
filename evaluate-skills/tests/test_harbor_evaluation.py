from __future__ import annotations

import json
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evaluation_results import benchmark_report  # noqa: E402
from harbor_evaluation import (  # noqa: E402
    harbor_command,
    materialize_dataset,
    select_cases,
)


class HarborEvaluationTests(unittest.TestCase):
    def suite(self) -> dict:
        return {
            "skill_name": "demo",
            "evals": [
                {
                    "id": "uses-input",
                    "prompt": "Use evals/files/input.txt.",
                    "expected_output": "A response using the input.",
                    "files": ["evals/files/input.txt"],
                    "assertions": ["The response uses the supplied input."],
                },
                {
                    "id": 2,
                    "prompt": "Answer briefly.",
                    "expected_output": "A brief answer.",
                },
            ],
        }

    def make_skill(self, root: Path) -> Path:
        skill = root / "demo"
        (skill / "evals/files").mkdir(parents=True)
        (skill / "SKILL.md").write_text("demo\n")
        (skill / "evals/files/input.txt").write_text("hello\n")
        return skill

    def test_materializes_official_cases_outside_the_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = self.make_skill(root)
            artifacts = root / "artifacts"
            before = sorted(path.relative_to(skill) for path in skill.rglob("*"))
            dataset, manifest = materialize_dataset(
                self.suite(),
                skill,
                artifacts,
                judge="codex",
                judge_model="gpt-5",
                case_ids=["uses-input"],
            )
            after = sorted(path.relative_to(skill) for path in skill.rglob("*"))

            task = dataset / manifest["cases"][0]["task_name"]
            config = tomllib.loads((task / "task.toml").read_text())
            judge = tomllib.loads((task / "tests/judge.toml").read_text())
            copied = (task / "environment/workspace/evals/files/input.txt").read_text()

            self.assertEqual(before, after)
            self.assertEqual(
                config["task"]["name"], "evaluate-skills/eval-001-uses-input"
            )
            self.assertEqual(config["schema_version"], "1.3")
            self.assertEqual(config["artifacts"], [{"source": "/app"}])
            self.assertEqual(judge["judge"]["judge"], "codex")
            self.assertEqual(judge["judge"]["reference"], "A response using the input.")
            self.assertEqual(
                judge["criterion"][0]["description"],
                "The response uses the supplied input.",
            )
            self.assertEqual(copied, "hello\n")

    def test_command_adds_skill_only_to_the_selected_condition(self) -> None:
        command = harbor_command(
            Path("/tmp/dataset"),
            Path("/tmp/jobs"),
            job_name="with",
            agent="codex",
            model="gpt-5",
            skill=Path("/tmp/demo"),
            environment="daytona",
        )
        baseline = harbor_command(
            Path("/tmp/dataset"),
            Path("/tmp/jobs"),
            job_name="without",
            agent="codex",
            model="gpt-5",
            skill=None,
        )
        self.assertIn("--skill", command)
        self.assertEqual(command[command.index("--env") + 1], "daytona")
        self.assertNotIn("--skill", baseline)
        self.assertEqual(
            command[command.index("-o") + 1], str(Path("/tmp/jobs").resolve())
        )

    def test_selection_rejects_unknown_ids(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown eval IDs"):
            select_cases(self.suite(), ["missing"])

    def test_artifacts_must_be_outside_the_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.make_skill(Path(tmp))
            with self.assertRaisesRegex(ValueError, "must not contain"):
                materialize_dataset(
                    self.suite(),
                    skill,
                    skill / "artifacts",
                    judge="codex",
                    judge_model=None,
                )

    def test_benchmark_preserves_harbor_reward_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = {"cases": [{"id": 1, "task_name": "eval-001-one"}]}
            jobs = []
            for condition, reward in (("with", 1.0), ("without", 0.0)):
                job = root / condition
                trial_name = "trial-eval-001-one"
                evidence = job / trial_name / "verifier"
                evidence.mkdir(parents=True)
                (evidence / "reward.json").write_text(json.dumps({"reward": reward}))
                trial = {
                    "task_name": "evaluate-skills/eval-001-one",
                    "trial_name": trial_name,
                    "verifier_result": {"rewards": {"reward": reward}},
                }
                (job / trial_name / "result.json").write_text(json.dumps(trial))
                (job / "result.json").write_text(json.dumps({"trial_results": [trial]}))
                jobs.append(job)
            report = benchmark_report(
                manifest, jobs[0], jobs[1], comparison_label="without_skill"
            )

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["cases"][0]["delta"], 1.0)
        self.assertTrue(
            report["cases"][0]["with_skill"]["result"].endswith("result.json")
        )

    def test_missing_harbor_result_is_unknown_not_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = benchmark_report(
                {"cases": [{"id": 1, "task_name": "eval-001-one"}]},
                root / "with",
                root / "without",
                comparison_label="without_skill",
            )

        self.assertEqual(report["status"], "unknown")
        self.assertIsNone(report["cases"][0]["with_skill"]["score"])


if __name__ == "__main__":
    unittest.main()
