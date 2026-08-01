import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "skill-lifecycle-sync" / "runner.py"
SPEC = importlib.util.spec_from_file_location(
    "skill_lifecycle_sync_runner",
    RUNNER_PATH,
)
assert SPEC and SPEC.loader
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerContractTests(unittest.TestCase):
    def test_parse_args_requires_explicit_model(self) -> None:
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()

    def test_parse_args_accepts_unified_float_timeout(self) -> None:
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "420.0"],
        ):
            args = runner.parse_args()

        self.assertEqual(args.model, "test-model")
        self.assertEqual(args.timeout, 420.0)

    def test_parse_args_rejects_nonfinite_timeouts(self) -> None:
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value):
                with patch.object(
                    sys,
                    "argv",
                    ["runner.py", "--model", "test-model", "--timeout", value],
                ):
                    with self.assertRaises(SystemExit):
                        runner.parse_args()

    def test_main_binds_attempt_to_pre_run_current_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact_root = Path(directory) / "fresh-run"
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
                    "--artifact-root",
                    str(artifact_root),
                    "--json",
                ],
            ), patch.object(
                runner,
                "current_baseline_digest",
                return_value="pre-run-current",
            ), patch.object(
                runner,
                "load_cases",
                return_value={
                    "suite": "fixture",
                    "skill": "skill-lifecycle-sync",
                    "cases": [],
                },
            ), patch.object(
                runner,
                "codex_command_prefix",
                return_value=["codex"],
            ), patch.object(
                runner,
                "codex_version",
                return_value="codex-test",
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "pass"}},
            ) as write_attempt:
                result = runner.main()

        self.assertEqual(result, 0)
        self.assertEqual(
            write_attempt.call_args.kwargs["expected_current_sha256"],
            "pre-run-current",
        )
        report = write_attempt.call_args.args[0]
        self.assertEqual(report["gate"]["status"], "pass")
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertTrue(report["runner"]["platform"])
        self.assertTrue(report["runner"]["runtime"])
        self.assertEqual(
            report["snapshot"]["cases_sha256"],
            runner.sha256_file(runner.DEFAULT_CASES),
        )
        self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)

    def test_main_custom_basename_reports_only_target_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom_target = root / "renamed-candidate"
            custom_target.mkdir()
            (custom_target / "SKILL.md").write_text(
                "target candidate\n",
                encoding="utf-8",
            )
            adjacent = root / "adjacent-skill"
            adjacent.mkdir()
            (adjacent / "SKILL.md").write_text(
                "adjacent context\n",
                encoding="utf-8",
            )
            artifact_root = root / "fresh-run"
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
                    "--skill-path",
                    str(custom_target),
                    "--artifact-root",
                    str(artifact_root),
                    "--json",
                ],
            ), patch.object(
                runner,
                "current_baseline_digest",
                return_value="pre-run-current",
            ), patch.object(
                runner,
                "load_cases",
                return_value={
                    "suite": "fixture",
                    "skill": runner.SKILL_NAME,
                    "cases": [],
                },
            ), patch.object(
                runner,
                "codex_command_prefix",
                return_value=["codex"],
            ), patch.object(
                runner,
                "codex_version",
                return_value="codex-test",
            ), patch.object(
                runner,
                "adjacent_skill_source",
                return_value=adjacent,
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "pass"}},
            ) as write_attempt:
                result = runner.main()

            report = write_attempt.call_args.args[0]
            target_snapshot = (
                artifact_root / "snapshot" / "skills" / runner.SKILL_NAME
            ).resolve()
            snapshot_root = artifact_root / "snapshot"
            self.assertEqual(result, 0)
            self.assertEqual(report["snapshot"]["path"], str(target_snapshot))
            self.assertEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(target_snapshot),
            )
            self.assertNotEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(snapshot_root),
            )

    def test_run_records_explicit_model_and_evidence_identity(self) -> None:
        case = {
            "id": "fixture-case",
            "kind": "behavior",
            "critical": True,
            "prompt": "Dry-run the sync.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot"
            target = snapshot_root / "skills" / runner.SKILL_NAME
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("fixture\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen") as popen, patch.object(
                runner,
                "communicate_or_kill",
                return_value=(0, False),
            ):
                result = runner.run_one(
                    case,
                    1,
                    root / "artifacts",
                    snapshot_root,
                    runner.SKILL_NAME,
                    30.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["codex_cli_version"], "codex-test")
        self.assertEqual(result["cases_sha256"], "cases-hash")
        self.assertEqual(result["command"], runner.format_command(command))
        self.assertEqual(len(result["prompt_sha256"]), 64)
        self.assertEqual(len(result["snapshot_sha256"]), 64)

    def test_custom_basename_and_adjacent_skills_keep_target_identity(self) -> None:
        case = {
            "id": "fixture-case",
            "kind": "behavior",
            "critical": True,
            "prompt": "Dry-run the sync.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom_target = root / "renamed-candidate"
            custom_target.mkdir()
            (custom_target / "SKILL.md").write_text(
                "target candidate\n",
                encoding="utf-8",
            )
            adjacent = root / "adjacent-skill"
            adjacent.mkdir()
            (adjacent / "SKILL.md").write_text(
                "adjacent context\n",
                encoding="utf-8",
            )
            with patch.object(
                runner,
                "adjacent_skill_source",
                return_value=adjacent,
            ):
                snapshot_root, target_snapshot = runner.prepare_snapshots(
                    root / "artifacts",
                    custom_target,
                )

            self.assertEqual(target_snapshot.name, runner.SKILL_NAME)
            target_hash = runner.sha256_tree(target_snapshot)
            (snapshot_root / "skills" / runner.ADJACENT_SKILLS[0] / "extra.txt").write_text(
                "changed adjacent context\n",
                encoding="utf-8",
            )
            self.assertEqual(runner.sha256_tree(target_snapshot), target_hash)
            target_skill_hash = runner.sha256_file(target_snapshot / "SKILL.md")

            with patch.object(runner.subprocess, "Popen") as popen, patch.object(
                runner,
                "communicate_or_kill",
                return_value=(0, False),
            ):
                result = runner.run_one(
                    case,
                    1,
                    root / "run-artifacts",
                    snapshot_root,
                    runner.SKILL_NAME,
                    30.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(result["snapshot_sha256"], target_hash)
        self.assertEqual(
            result["skill_md_sha256"],
            target_skill_hash,
        )


if __name__ == "__main__":
    unittest.main()
