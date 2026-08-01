import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "research" / "runner.py"
SPEC = importlib.util.spec_from_file_location("research_runner", RUNNER_PATH)
assert SPEC and SPEC.loader
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerContractTests(unittest.TestCase):
    def test_parse_args_requires_model_and_one_finite_timeout(self) -> None:
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "300.0"],
        ):
            args = runner.parse_args()
        self.assertEqual(args.timeout, 300.0)
        self.assertFalse(hasattr(args, "grader_timeout"))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                ["runner.py", "--model", "test-model", "--timeout", value],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_main_binds_current_target_and_model(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact_root = root / "fresh-run"
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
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
                    "skill": "research",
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

        report = write_attempt.call_args.args[0]
        self.assertEqual(result, 0)
        self.assertEqual(
            write_attempt.call_args.kwargs["expected_current_sha256"],
            "pre-run-current",
        )
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertEqual(report["runner"]["timeout_seconds"], 300.0)
        self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)
        self.assertEqual(
            report["snapshot"]["cases_sha256"],
            runner.sha256_file(runner.DEFAULT_CASES),
        )

    def test_run_writes_final_and_run_metadata_with_model(self) -> None:
        case = {
            "id": "fixture-routing",
            "kind": "routing",
            "critical": True,
            "prompt": "Research this question.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "snapshot" / "research"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("target\n", encoding="utf-8")
            owner_snapshot = root / "snapshot" / "owner-skills"
            owner_snapshot.mkdir()
            with patch.object(runner.subprocess, "Popen") as popen, patch.object(
                runner,
                "communicate_or_kill",
                return_value=(0, False),
            ), patch.object(
                runner,
                "final_messages",
                return_value=["fallback answer"],
            ):
                result = runner.run_one(
                    case=case,
                    run_number=1,
                    artifact_root=root / "artifacts",
                    snapshot=snapshot,
                    owner_snapshot=owner_snapshot,
                    skill_name="research",
                    timeout=30.0,
                    codex_prefix=["codex"],
                    model="test-model",
                    codex_cli_version="codex-test",
                    cases_sha256="cases-hash",
                )
            run_root = root / "artifacts" / case["id"] / "run-1"
            self.assertTrue((run_root / "run-meta.json").is_file())
            self.assertEqual(
                (run_root / "final.txt").read_text(encoding="utf-8"),
                "fallback answer",
            )
            self.assertEqual(
                result["final_sha256"],
                runner.sha256_file(run_root / "final.txt"),
            )

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(command[command.index("-o") + 1], result["final"])
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["cases_sha256"], "cases-hash")
        self.assertEqual(len(result["prompt_sha256"]), 64)

    def test_run_without_file_or_trace_message_fails_closed(self) -> None:
        case = {
            "id": "fixture-routing",
            "kind": "routing",
            "critical": True,
            "prompt": "Research this question.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "snapshot" / "research"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("target\n", encoding="utf-8")
            owner_snapshot = root / "snapshot" / "owner-skills"
            owner_snapshot.mkdir()
            with patch.object(runner.subprocess, "Popen"), patch.object(
                runner,
                "communicate_or_kill",
                return_value=(0, False),
            ), patch.object(runner, "final_messages", return_value=[]):
                result = runner.run_one(
                    case=case,
                    run_number=1,
                    artifact_root=root / "artifacts",
                    snapshot=snapshot,
                    owner_snapshot=owner_snapshot,
                    skill_name="research",
                    timeout=30.0,
                    codex_prefix=["codex"],
                    model="test-model",
                    codex_cli_version="codex-test",
                    cases_sha256="cases-hash",
                )

        self.assertEqual(result["activation"], "unknown")
        self.assertTrue(result["missing_final"])
        self.assertIsNone(result["final_sha256"])

    def test_grader_uses_same_model_and_timeout(self) -> None:
        assertion = {
            "id": "checks-source-quality",
            "statement": "Uses reliable sources.",
            "critical": True,
        }
        with tempfile.TemporaryDirectory() as directory, patch.object(
            runner.subprocess,
            "Popen",
        ) as popen, patch.object(
            runner,
            "communicate_or_kill",
            return_value=(0, False),
        ) as communicate:
            rows, metadata = runner.grade_response(
                case={"prompt": "Research it."},
                assertions=[assertion],
                final="Answer.",
                run_root=Path(directory),
                codex_prefix=["codex"],
                timeout=45.0,
                model="test-model",
            )

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(communicate.call_args.kwargs["timeout"], 45.0)
        self.assertEqual(metadata["model"], "test-model")
        self.assertEqual(rows[0]["outcome"], "unknown")


if __name__ == "__main__":
    unittest.main()
