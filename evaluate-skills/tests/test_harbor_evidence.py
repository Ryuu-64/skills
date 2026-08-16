#!/usr/bin/env python3
"""Contract tests for translating official Harbor results into eval evidence."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from harbor_contract import (  # noqa: E402
    validate_harbor_tasks,
)
from harbor_evidence import (  # noqa: E402
    harbor_calibration_command,
    harbor_command,
    read_harbor_version,
    write_harbor_attempt,
)


class HarborEvidenceTest(unittest.TestCase):
    def test_harbor_version_comes_from_executable(self) -> None:
        with patch("harbor_evidence.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "0.21.0\n"
            run.return_value.stderr = ""

            version = read_harbor_version("harbor-custom")

        self.assertEqual(version, "0.21.0")
        run.assert_called_once_with(
            ["harbor-custom", "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_calibration_manifest_builds_fail_closed_preflight_command(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            harbor_root = root / "evals/demo/harbor"
            script = harbor_root / "calibration/run.py"
            script.parent.mkdir(parents=True)
            script.write_text("print('calibrate')\n", encoding="utf-8")
            (harbor_root / "calibration.toml").write_text(
                """schema_version = 1
image = "demo/rewardkit:1"
script = "evals/demo/harbor/calibration/run.py"
artifacts = "evals/demo/artifacts/calibration"
required_env = ["JUDGE_API_KEY"]
""",
                encoding="utf-8",
            )

            result = harbor_calibration_command(root, "demo", executable="docker-custom")

        self.assertIsNotNone(result)
        command, artifacts = result
        self.assertEqual(command[:3], ["docker-custom", "run", "--rm"])
        self.assertIn("JUDGE_API_KEY", command)
        self.assertIn("demo/rewardkit:1", command)
        self.assertEqual(
            artifacts,
            (root / "evals/demo/artifacts/calibration").resolve(),
        )

    def test_filtered_harbor_command_selects_local_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            harbor_root = root / "evals/demo/harbor"
            harbor_root.mkdir(parents=True)
            (harbor_root / "job.yaml").write_text(
                "datasets:\n  - path: evals/demo/harbor/tasks\n",
                encoding="utf-8",
            )

            command = harbor_command(
                root,
                "demo",
                executable="harbor",
                job_name="demo-job",
                case_ids=["routes-demo"],
            )

        self.assertIn("--path", command)
        path_index = command.index("--path")
        self.assertEqual(
            Path(command[path_index + 1]),
            (root / "evals/demo/harbor/tasks").resolve(),
        )
        self.assertIn("--include-task-name", command)
        include_index = command.index("--include-task-name")
        self.assertEqual(command[include_index + 1], "routes-demo")
        self.assertNotIn("--n-attempts", command)
        self.assertNotIn("--max-retries", command)

    def test_adapter_suite_does_not_require_committed_generated_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            harbor_root = root / "evals/demo/harbor"
            package = harbor_root / "adapter/src/demo_adapter"
            (package / "task-template/common").mkdir(parents=True)
            (package / "task-template/routing").mkdir(parents=True)
            (package / "task-template/semantic").mkdir(parents=True)
            (harbor_root / "adapter/pyproject.toml").write_text(
                "[project]\nname='demo'\nversion='1'\n"
                "[project.scripts]\ndemo='demo_adapter.main:main'\n",
                encoding="utf-8",
            )
            (harbor_root / "validate_generated_tasks.py").write_text("", encoding="utf-8")
            (harbor_root / "job.yaml").write_text(
                "n_attempts: 1\nretry:\n  max_retries: 0\ndatasets:\n  - path: evals/demo/artifacts/generated-tasks\n",
                encoding="utf-8",
            )
            cases = root / "evals/demo/cases.yaml"
            cases.write_text(
                "cases:\n  - id: routes-demo\n    kind: routing\n    critical: true\n    expected:\n      activation: required\n      assertions:\n        - id: activates-demo\n          grader: deterministic\n          critical: true\n",
                encoding="utf-8",
            )

            errors = validate_harbor_tasks(root, "demo")

        self.assertEqual(errors, [])

    def test_adapter_harbor_command_uses_shared_runner(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            harbor_root = root / "evals/demo/harbor"
            (harbor_root / "adapter").mkdir(parents=True)
            (harbor_root / "adapter/pyproject.toml").write_text(
                "[project]\nname='demo'\nversion='1'\n"
                "[project.scripts]\ndemo='demo_adapter.main:main'\n",
                encoding="utf-8",
            )
            (harbor_root / "job.yaml").write_text(
                "datasets:\n  - path: evals/demo/artifacts/generated-tasks\n",
                encoding="utf-8",
            )

            command = harbor_command(
                root,
                "demo",
                executable="harbor-custom",
                job_name="demo-job",
                case_ids=["routes-demo"],
            )

        self.assertEqual(Path(command[0]), Path(sys.executable))
        self.assertEqual(Path(command[1]), SCRIPTS / "harbor_adapter_runner.py")
        self.assertEqual(command[2:4], ["--repo-root", str(root.resolve())])
        self.assertEqual(command[4:6], ["--skill", "demo"])
        self.assertEqual(command[6:9], ["--harbor", "harbor-custom", "--"])
        self.assertNotIn("-c", command)
        self.assertIn("--path", command)
        self.assertIn("--include-task-name", command)

    def fixture(self, root: Path, *, retries: int = 0) -> Path:
        skill_root = root / "demo"
        skill_root.mkdir(parents=True)
        (skill_root / "SKILL.md").write_text(
            "---\nname: demo\ndescription: Demo.\nmetadata:\n  version: 1.0.0\n---\n",
            encoding="utf-8",
        )

        harbor_root = root / "evals" / "demo" / "harbor"
        task_root = harbor_root / "tasks" / "reports-behavior-failure"
        semantic = task_root / "tests" / "semantic"
        semantic.mkdir(parents=True)
        (harbor_root / "job.yaml").write_text(
            "n_attempts: 1\nretry:\n  max_retries: 0\n",
            encoding="utf-8",
        )
        (task_root / "case.yaml").write_text(
            """schema_version: 1
id: reports-behavior-failure
kind: behavior
critical: true
activation: required
assertions:
  - id: behavior-is-correct
    statement: The behavior is correct.
    grader: model
    critical: true
""",
            encoding="utf-8",
        )
        (task_root / "instruction.md").write_text("Use the demo skill.\n", encoding="utf-8")
        (task_root / "task.toml").write_text(
            'artifacts = [{ source = "/app" }]\n\n'
            '[task]\nname = "skills/reports-behavior-failure"\n',
            encoding="utf-8",
        )
        (task_root / "tests" / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
        (task_root / "tests" / "test.sh").write_text("exit 0\n", encoding="utf-8")
        (semantic / "judge.toml").write_text(
            '[[criterion]]\nid = "behavior-is-correct"\n',
            encoding="utf-8",
        )
        (root / "evals" / "demo" / "baselines").mkdir(parents=True)

        job_dir = root / "evals" / "demo" / "artifacts" / "harbor" / "job-1"
        trial_dir = job_dir / "trial-1"
        verifier_dir = trial_dir / "verifier"
        artifacts_dir = trial_dir / "artifacts"
        verifier_dir.mkdir(parents=True)
        artifacts_dir.mkdir()
        (job_dir / "result.json").write_text(
            json.dumps(
                {
                    "finished_at": "2026-08-10T00:00:00Z",
                    "n_total_trials": 1,
                    "stats": {
                        "n_completed_trials": 1,
                        "n_errored_trials": 0,
                        "n_running_trials": 0,
                        "n_pending_trials": 0,
                        "n_cancelled_trials": 0,
                        "n_retries": retries,
                    },
                }
            ),
            encoding="utf-8",
        )
        (trial_dir / "result.json").write_text(
            json.dumps(
                {
                    "task_name": "skills/reports-behavior-failure",
                    "exception_info": None,
                    "agent_info": {"model_info": {"name": "example/model"}},
                    "verifier_result": {"rewards": {"reward": 0.0}},
                }
            ),
            encoding="utf-8",
        )
        (trial_dir / "config.json").write_text(
            json.dumps(
                {
                    "task": {
                        "path": str(task_root.relative_to(root)),
                        "source": "tasks",
                    }
                }
            ),
            encoding="utf-8",
        )
        (artifacts_dir / "manifest.json").write_text(
            json.dumps(
                [
                    {
                        "source": "/logs/artifacts",
                        "destination": "artifacts/logs/artifacts",
                        "type": "directory",
                        "status": "empty",
                        "service": None,
                    },
                    {
                        "source": "/logs/agent/trajectory.json",
                        "destination": "artifacts/logs/agent/trajectory.json",
                        "type": "file",
                        "status": "ok",
                        "service": None,
                    },
                    {
                        "source": "/app",
                        "destination": "artifacts/app",
                        "type": "directory",
                        "status": "ok",
                        "service": None,
                    },
                ]
            ),
            encoding="utf-8",
        )
        (verifier_dir / "reward-details.json").write_text(
            json.dumps(
                {
                    "reward": {
                        "criteria": [
                            {"id": "trajectory_valid_and_complete", "value": 1},
                            {"id": "workspace_remains_empty", "value": 1},
                            {"id": "first_skill_read_is:demo", "value": 1},
                            {"id": "behavior-is-correct", "value": 0},
                        ]
                    }
                }
            ),
            encoding="utf-8",
        )
        return job_dir

    def test_complete_harbor_evidence_preserves_skill_behavior_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)

            attempt, evidence_errors, attempt_path = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
                runner_version="0.21.0",
            )

        self.assertEqual(evidence_errors, [])
        self.assertEqual(attempt["results"]["cases"][0]["result"], "fail")
        self.assertEqual(attempt["acceptance"], "candidate")
        self.assertEqual(attempt["gate"]["status"], "blocked")
        self.assertEqual(attempt["runner"]["version"], "0.21.0")
        self.assertEqual(attempt_path.name, "latest-attempt.yaml")

    def test_retry_is_reported_as_incomplete_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root, retries=1)

            _, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertIn("harbor.n_retries", {error["code"] for error in evidence_errors})

    def test_missing_artifact_manifest_is_infrastructure_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            (job_dir / "trial-1" / "artifacts" / "manifest.json").unlink()

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertIn(
            "harbor.artifact_manifest", {error["code"] for error in evidence_errors}
        )
        self.assertEqual(attempt["results"]["cases"][0]["result"], "unknown")

    def test_unsuccessful_artifact_collection_is_infrastructure_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            manifest_path = job_dir / "trial-1" / "artifacts" / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            next(row for row in manifest if row["source"] == "/app")["status"] = "error"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertIn(
            "harbor.artifact_collection", {error["code"] for error in evidence_errors}
        )
        self.assertEqual(attempt["results"]["cases"][0]["result"], "unknown")

    def test_declared_artifact_missing_from_manifest_is_infrastructure_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            manifest_path = job_dir / "trial-1" / "artifacts" / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_path.write_text(
                json.dumps([row for row in manifest if row["source"] != "/app"]),
                encoding="utf-8",
            )

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertIn(
            "harbor.artifact_collection", {error["code"] for error in evidence_errors}
        )
        self.assertEqual(attempt["results"]["cases"][0]["result"], "unknown")

    def test_unchanged_fixture_workspace_is_valid_integrity_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            details_path = job_dir / "trial-1" / "verifier" / "reward-details.json"
            details = json.loads(details_path.read_text(encoding="utf-8"))
            for row in details["reward"]["criteria"]:
                if row["id"] == "workspace_remains_empty":
                    row["id"] = "workspace_remains_unchanged"
            details_path.write_text(json.dumps(details), encoding="utf-8")

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertEqual(evidence_errors, [])
        self.assertEqual(attempt["results"]["cases"][0]["result"], "fail")

    def test_unconstrained_workspace_does_not_require_unchanged_reward(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            case_path = (
                root
                / "evals"
                / "demo"
                / "harbor"
                / "tasks"
                / "reports-behavior-failure"
                / "case.yaml"
            )
            case_text = case_path.read_text(encoding="utf-8")
            case_path.write_text(
                case_text.replace(
                    "activation: required\n",
                    "activation: required\nworkspace_policy: unconstrained\n",
                ),
                encoding="utf-8",
            )
            details_path = job_dir / "trial-1" / "verifier" / "reward-details.json"
            details = json.loads(details_path.read_text(encoding="utf-8"))
            details["reward"]["criteria"] = [
                row
                for row in details["reward"]["criteria"]
                if row["id"] != "workspace_remains_empty"
            ]
            details_path.write_text(json.dumps(details), encoding="utf-8")

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertEqual(evidence_errors, [])
        self.assertEqual(attempt["results"]["cases"][0]["result"], "fail")

    def test_nested_combined_activation_is_complete_three_state_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            details_path = job_dir / "trial-1" / "verifier" / "reward-details.json"
            details_path.write_text(
                json.dumps(
                    {
                        "execution": {"status": "completed"},
                        "activation": {
                            "reward": {
                                "criteria": [
                                    {
                                        "name": "behavior-is-correct",
                                        "value": 0.0,
                                    },
                                    {
                                        "name": "trajectory_valid_and_complete",
                                        "value": 1.0,
                                    },
                                ]
                            }
                        },
                        "semantic": {
                            "criteria": [
                                {
                                    "id": "behavior-is-correct",
                                    "value": 1.0,
                                }
                            ]
                        },
                    }
                ),
                encoding="utf-8",
            )
            trial_path = job_dir / "trial-1" / "result.json"
            trial = json.loads(trial_path.read_text(encoding="utf-8"))
            trial["verifier_result"] = {
                "rewards": {"activation": 0.0, "semantic": 1.0, "reward": 0.0}
            }
            trial_path.write_text(
                json.dumps(trial),
                encoding="utf-8",
            )

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertEqual(evidence_errors, [])
        case = attempt["results"]["cases"][0]
        self.assertEqual(case["result"], "fail")
        self.assertEqual(case["assertions"][0]["pass"], 1)

    def test_static_task_validation_rejects_unknown_workspace_policy(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            case_path = (
                job_dir.parents[2]
                / "harbor"
                / "tasks"
                / "reports-behavior-failure"
                / "case.yaml"
            )
            case_text = case_path.read_text(encoding="utf-8")
            case_path.write_text(
                case_text.replace(
                    "activation: required\n",
                    "activation: required\nworkspace_policy: ignored\n",
                ),
                encoding="utf-8",
            )

            errors = validate_harbor_tasks(root, "demo")

        self.assertIn(
            "harbor.workspace_policy", {error["code"] for error in errors}
        )

    def test_static_task_validation_requires_agent_workspace_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            task_path = (
                job_dir.parents[2]
                / "harbor"
                / "tasks"
                / "reports-behavior-failure"
                / "task.toml"
            )
            task_path.write_text(
                '[task]\nname = "skills/reports-behavior-failure"\n',
                encoding="utf-8",
            )

            errors = validate_harbor_tasks(root, "demo")

        self.assertIn(
            "harbor.workspace_artifact", {error["code"] for error in errors}
        )

    def test_static_task_validation_rejects_nonempty_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            task_root = (
                job_dir.parents[2]
                / "harbor"
                / "tasks"
                / "reports-behavior-failure"
            )
            environment = task_root / "environment"
            environment.mkdir()
            (environment / ".gitkeep").write_text("\n", encoding="utf-8")

            errors = validate_harbor_tasks(root, "demo")

        self.assertIn(
            "harbor.workspace_placeholder", {error["code"] for error in errors}
        )

    def test_missing_reward_is_preserved_as_unknown_and_marks_evidence_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            details_path = job_dir / "trial-1" / "verifier" / "reward-details.json"
            details = json.loads(details_path.read_text(encoding="utf-8"))
            details["reward"]["criteria"] = [
                row
                for row in details["reward"]["criteria"]
                if row["id"] != "behavior-is-correct"
            ]
            details_path.write_text(json.dumps(details), encoding="utf-8")

            attempt, evidence_errors, _ = write_harbor_attempt(
                root,
                "demo",
                job_dir,
                command=["harbor", "run"],
                selected_case_ids=[],
            )

        self.assertIn("harbor.reward_missing", {error["code"] for error in evidence_errors})
        assertion = attempt["results"]["cases"][0]["assertions"][0]
        self.assertEqual(assertion["unknown"], 1)

    def test_static_task_validation_reports_missing_required_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            job_dir = self.fixture(root)
            (job_dir.parents[2] / "harbor" / "tasks" / "reports-behavior-failure" / "tests" / "test.sh").unlink()

            errors = validate_harbor_tasks(root, "demo")

        self.assertIn("harbor.task_file", {error["code"] for error in errors})


if __name__ == "__main__":
    unittest.main()
