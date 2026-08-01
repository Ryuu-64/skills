import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "review-server-side-change-risk" / "runner.py"
SPEC = importlib.util.spec_from_file_location("server_risk_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerContractTests(unittest.TestCase):
    def test_parse_args_requires_explicit_model(self) -> None:
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()

    def test_parse_args_accepts_float_and_rejects_nonfinite_timeout(self) -> None:
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "900.0"],
        ):
            args = runner.parse_args()
        self.assertEqual(args.timeout, 900.0)
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                ["runner.py", "--model", "test-model", "--timeout", value],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_main_binds_target_identity_and_current_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom_target = root / "renamed-candidate"
            custom_target.mkdir()
            (custom_target / "SKILL.md").write_text("target\n", encoding="utf-8")
            adjacent = root / "adjacent"
            adjacent.mkdir()
            (adjacent / "SKILL.md").write_text("adjacent\n", encoding="utf-8")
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
                    "--runs",
                    "1",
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
                artifact_root.resolve()
                / "snapshot"
                / "skills"
                / runner.SKILL_NAME
            )
            self.assertEqual(result, 0)
            self.assertEqual(
                write_attempt.call_args.kwargs["expected_current_sha256"],
                "pre-run-current",
            )
            self.assertEqual(report["snapshot"]["path"], str(target_snapshot))
            self.assertEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(target_snapshot),
            )
            self.assertNotEqual(
                report["snapshot"]["sha256"],
                runner.sha256_tree(artifact_root.resolve() / "snapshot"),
            )
            self.assertEqual(report["runner"]["model"], "test-model")
            self.assertEqual(report["runner"]["runs_per_case"], 1)
            self.assertIn("passed 1/1", report["gate"]["reason"])
            self.assertNotIn("platform", report)
            self.assertNotIn("model", report)
            self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)

    def test_run_records_explicit_model_and_target_hashes(self) -> None:
        case = {
            "id": "behavior-covers-secondary-server-risks",
            "kind": "behavior",
            "critical": False,
            "prompt": "Review the server change.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot"
            target = snapshot_root / "skills" / runner.SKILL_NAME
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("target\n", encoding="utf-8")
            target_hash = runner.sha256_tree(target)
            target_skill_hash = runner.sha256_file(target / "SKILL.md")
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
        self.assertEqual(result["snapshot_sha256"], target_hash)
        self.assertEqual(result["skill_md_sha256"], target_skill_hash)
        self.assertEqual(result["cases_sha256"], "cases-hash")
        self.assertEqual(len(result["prompt_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
