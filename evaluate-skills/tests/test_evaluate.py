from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evaluate import parse_args, run_report  # noqa: E402


def write_skill(root: Path, name: str = "demo") -> Path:
    skill = root / name
    (skill / "evals").mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Use when testing {name}.\n---\n\n# Demo\n"
    )
    (skill / "evals/evals.json").write_text(
        json.dumps(
            {
                "skill_name": name,
                "evals": [
                    {
                        "id": "case-one",
                        "prompt": "Answer the request.",
                        "expected_output": "A correct answer.",
                        "assertions": ["The answer is correct."],
                    }
                ],
            }
        )
    )
    return skill


class EvaluateTests(unittest.TestCase):
    def run_args(self, skill: Path, artifacts: Path, *extra: str):
        return parse_args(
            [
                "run",
                "--skill-path",
                str(skill),
                "--artifact-dir",
                str(artifacts),
                "--agent",
                "codex",
                "--model",
                "gpt-5",
                "--judge",
                "codex",
                *extra,
            ]
        )

    def test_cli_exposes_only_portable_validate_and_run_modes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "evaluate.py"), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = " ".join(result.stdout.split())
        self.assertIn("validate", help_text)
        self.assertIn("run", help_text)
        for removed in ("check-and-run", "accept-baseline", "status"):
            self.assertNotIn(removed, help_text)

    def test_run_without_authorization_returns_a_plan_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            artifacts = root / "artifacts"
            report = run_report(self.run_args(skill, artifacts))

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["authorization"], "required")
        self.assertEqual(report["behavior"]["status"], "not_run")
        self.assertFalse(artifacts.exists())
        self.assertIn("--skill", report["commands"][0])
        self.assertNotIn("--skill", report["commands"][1])

    def test_run_requires_official_evals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            (skill / "evals/evals.json").unlink()
            report = run_report(self.run_args(skill, root / "artifacts"))

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "evals.missing")

    def test_run_never_overwrites_existing_evaluator_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            artifacts = root / "artifacts"
            artifacts.mkdir()
            benchmark = artifacts / "benchmark.json"
            benchmark.write_text("keep\n")

            report = run_report(self.run_args(skill, artifacts))

            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["errors"][0]["code"], "run.input")
            self.assertEqual(benchmark.read_text(), "keep\n")

    def test_authorized_run_uses_two_harbor_jobs_and_writes_benchmark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            artifacts = root / "artifacts"

            def fake_condition(dataset, jobs_dir, *, condition, skill, **_kwargs):
                manifest = json.loads(
                    (dataset / "evaluation-manifest.json").read_text()
                )
                job_dir = jobs_dir / condition
                trials = []
                for case in manifest["cases"]:
                    trial_name = f"trial-{case['task_name']}"
                    trial_dir = job_dir / trial_name
                    verifier = trial_dir / "verifier"
                    verifier.mkdir(parents=True)
                    reward = 1.0 if condition == "with-skill" else 0.0
                    (verifier / "reward.json").write_text(
                        json.dumps({"reward": reward})
                    )
                    trial = {
                        "task_name": f"evaluate-skills/{case['task_name']}",
                        "trial_name": trial_name,
                        "verifier_result": {"rewards": {"reward": reward}},
                    }
                    (trial_dir / "result.json").write_text(json.dumps(trial))
                    trials.append(trial)
                (job_dir / "result.json").write_text(
                    json.dumps({"trial_results": trials})
                )
                return {
                    "condition": condition,
                    "job_name": condition,
                    "job_dir": str(job_dir),
                    "skill": str(skill) if skill else None,
                    "execution": {
                        "status": "pass",
                        "exit_code": 0,
                        "command": ["harbor"],
                    },
                }

            args = self.run_args(
                skill,
                artifacts,
                "--verifier-env",
                "JUDGE_API_KEY",
                "--allow-agent-calls",
            )
            with (
                patch.dict("os.environ", {"JUDGE_API_KEY": "secret"}),
                patch("evaluate.run_condition", side_effect=fake_condition) as runner,
            ):
                report = run_report(args)

            self.assertTrue((artifacts / "benchmark.json").is_file())
            self.assertFalse((skill / "benchmark.json").exists())

        self.assertEqual(runner.call_count, 2)
        self.assertEqual(report["status"], "pass", report["errors"])
        self.assertEqual(report["behavior"]["status"], "pass")

    def test_authorized_run_rejects_missing_verifier_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            args = self.run_args(
                skill,
                root / "artifacts",
                "--verifier-env",
                "DEFINITELY_MISSING_EVAL_KEY",
                "--allow-agent-calls",
            )
            with patch.dict("os.environ", {}, clear=True):
                report = run_report(args)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "credentials.missing")

    def test_failed_with_skill_job_stops_before_comparison(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)
            failed = {
                "condition": "with-skill",
                "job_name": "failed",
                "job_dir": str(root / "jobs/failed"),
                "skill": str(skill),
                "execution": {
                    "status": "fail",
                    "exit_code": 1,
                    "command": ["harbor"],
                    "stderr": "failed",
                },
            }
            with patch("evaluate.run_condition", return_value=failed) as runner:
                report = run_report(
                    self.run_args(skill, root / "artifacts", "--allow-agent-calls")
                )

        self.assertEqual(runner.call_count, 1)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["behavior"]["status"], "not_run")

    def test_failure_path_still_detects_target_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = write_skill(root)

            def destructive_materialization(_suite, target, *_args, **_kwargs):
                (target / "SKILL.md").write_text("changed\n")
                raise ValueError("broken dataset")

            with patch(
                "evaluate.materialize_dataset",
                side_effect=destructive_materialization,
            ):
                report = run_report(
                    self.run_args(skill, root / "artifacts", "--allow-agent-calls")
                )

        codes = {error["code"] for error in report["errors"]}
        self.assertEqual(report["status"], "fail")
        self.assertIn("harbor.materialization", codes)
        self.assertIn("target.modified", codes)


if __name__ == "__main__":
    unittest.main()
