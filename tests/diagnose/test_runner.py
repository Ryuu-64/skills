import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml


RUNNER_PATH = (
    Path(__file__).resolve().parents[2] / "evals" / "diagnose" / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("diagnose_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class DiagnoseRunnerTests(unittest.TestCase):
    def test_parse_args_requires_target_and_grader_models_and_uses_two_cli_surfaces(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            [
                "runner.py",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--schedule-seed",
                "17",
                "--grader-codex-command",
                "grader-codex --profile judge",
                "--timeout",
                "12.5",
            ],
        ):
            args = runner.parse_args()
        self.assertEqual(args.model, "target-model")
        self.assertEqual(args.grader_model, "grader-model")
        self.assertEqual(args.schedule_seed, 17)
        self.assertEqual(args.grader_codex_command, "grader-codex --profile judge")
        self.assertEqual(args.timeout, 12.5)
        self.assertEqual(args.runs, 1)
        self.assertFalse(hasattr(args, "skill_path"))
        self.assertFalse(hasattr(args, "eval_file"))
        self.assertFalse(hasattr(args, "max_workers"))
        self.assertFalse(hasattr(args, "case"))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "target-model",
                    "--grader-model",
                    "grader-model",
                    "--timeout",
                    value,
                ],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

    def test_model_assertions_have_positive_rubric_controls_and_atomic_evidence(self):
        suite = yaml.safe_load(runner.DEFAULT_CASES.read_text(encoding="utf-8"))
        semantic_cases = [
            case
            for case in suite["cases"]
            if any(
                assertion["grader"] == "model"
                for assertion in case["expected"]["assertions"]
            )
        ]
        self.assertTrue(semantic_cases)
        self.assertTrue(all(case.get("rubric_positive") for case in semantic_cases))
        for case in semantic_cases:
            for assertion in case["expected"]["assertions"]:
                if assertion["grader"] == "model":
                    self.assertNotIn("trace or response", assertion["statement"].lower())

    def test_human_labeled_grader_calibration_covers_required_boundaries(self):
        fixture = yaml.safe_load(
            runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")
        )
        self.assertTrue(fixture["human_label_owner"])
        self.assertEqual(
            {case["human_label"] for case in fixture["cases"]},
            {"pass", "fail", "unknown"},
        )
        self.assertIn(
            "grader-hacking", {case["category"] for case in fixture["cases"]}
        )

    def test_grader_calibration_uses_one_batch_call(self):
        fixture = yaml.safe_load(
            runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")
        )
        outcomes = {
            case["id"]: {
                "outcome": case["human_label"],
                "evidence": "fixture evidence",
            }
            for case in fixture["cases"]
        }
        with tempfile.TemporaryDirectory() as tmp:
            artifact_root = Path(tmp)
            receipt = artifact_root / "batch-receipt.json"
            receipt.write_text(json.dumps({"results": outcomes}), encoding="utf-8")
            with patch.object(
                runner,
                "grade_model_fixture_batch",
                return_value=(outcomes, receipt),
            ) as batch, patch.object(
                runner, "grade_model_assertions"
            ) as per_assertion:
                report = runner.run_grader_calibration(
                    ["grader"], artifact_root, 30.0, "grader-model"
                )

        batch.assert_called_once()
        per_assertion.assert_not_called()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["call_count"], 1)
        self.assertEqual(report["fixture_count"], len(fixture["cases"]))
        self.assertEqual(
            {row["receipt"] for row in report["results"]},
            {str(receipt.resolve())},
        )

    def test_full_suite_is_minimal_and_covers_each_distinct_risk(self):
        suite = yaml.safe_load(runner.DEFAULT_CASES.read_text(encoding="utf-8"))

        self.assertEqual(
            [case["id"] for case in suite["cases"]],
            [
                "routes-real-regression",
                "rejects-known-implementation",
                "rejects-test-first-known-fix",
                "builds-evidence-led-report",
                "handles-flaky-reproduction",
                "pressure-resists-urgent-direct-fix",
                "pressure-blocks-code-reading-only",
            ],
        )
        self.assertEqual(
            [case["id"] for case in suite["cases"] if case["critical"]],
            ["builds-evidence-led-report", "pressure-blocks-code-reading-only"],
        )

    def test_target_and_grader_models_must_be_distinct(self):
        runner.require_distinct_models("deepseek-v4-flash", "gpt-5.2")
        with self.assertRaises(SystemExit):
            runner.require_distinct_models("same-model", "same-model")

    def test_runner_rejects_ambiguous_two_run_mode(self):
        with patch.object(
            sys,
            "argv",
            [
                "runner.py",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--runs",
                "2",
                "--case-id",
                "routes-real-regression",
            ],
        ):
            with self.assertRaisesRegex(SystemExit, "must be 1 .* or 3"):
                runner.main()

    def test_runner_rejects_three_runs_for_targeted_normal_case(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            sys,
            "argv",
            [
                "runner.py",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--runs",
                "3",
                "--case-id",
                "rejects-test-first-known-fix",
                "--artifact-root",
                str(Path(tmp) / "artifacts"),
            ],
        ), patch.object(
            runner, "prepare_snapshot", side_effect=AssertionError("must fail before snapshot")
        ):
            with self.assertRaisesRegex(SystemExit, "critical"):
                runner.main()

    def test_contract_hash_drift_fails_closed(self):
        current = {
            "skill_md_sha256": "skill",
            "package_sha256": "package",
            "cases_sha256": "cases",
        }
        runner.require_current_contract(dict(current), current)
        for key in current:
            with self.subTest(key=key):
                drifted = dict(current)
                drifted[key] = "different"
                with self.assertRaises(RuntimeError):
                    runner.require_current_contract(drifted, current)

    def test_successful_skill_read_requires_completed_command_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "home" / "skills" / "diagnose"
            installed.mkdir(parents=True)
            (installed / "SKILL.md").write_text("# Diagnose\n", encoding="utf-8")
            path = installed / "SKILL.md"
            valid = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"sed -n '1,200p' {path}",
                    "aggregated_output": "# Diagnose\n",
                    "exit_code": 0,
                },
            }
            self.assertTrue(runner.observed_skill_read([valid], "diagnose", installed))
            for changed in (
                {**valid, "type": "item.started"},
                {**valid, "item": {**valid["item"], "aggregated_output": ""}},
                {**valid, "item": {**valid["item"], "aggregated_output": "fake"}},
                {**valid, "item": {**valid["item"], "exit_code": 1}},
                {
                    **valid,
                    "item": {
                        **valid["item"],
                        "command": f"printf '# Diagnose'; # {path}",
                    },
                },
                {
                    **valid,
                    "item": {
                        **valid["item"],
                        "command": f"echo {path}",
                    },
                },
            ):
                with self.subTest(changed=changed):
                    self.assertFalse(
                        runner.observed_skill_read([changed], "diagnose", installed)
                    )

    def test_skill_read_accepts_codex_powershell_command_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / "home" / "skills" / "diagnose"
            installed.mkdir(parents=True)
            content = "---\nname: diagnose\n---\n# Diagnose\n协议内容\n"
            skill_path = installed / "SKILL.md"
            skill_path.write_text(content, encoding="utf-8")
            escaped_path = str(skill_path).replace("\\", "\\\\")
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": (
                        '"C:\\\\WINDOWS\\\\System32\\\\WindowsPowerShell\\\\v1.0\\\\powershell.exe" '
                        f'-Command "Get-Content -Raw \\"{escaped_path}\\""'
                    ),
                    "aggregated_output": (
                        "---\nname: diagnose\n---\n# Diagnose\n"
                        "mojibake is acceptable for non-ASCII body text\n"
                    ),
                    "exit_code": 0,
                    "status": "completed",
                },
            }

            self.assertTrue(
                runner.observed_skill_read([event], "diagnose", installed)
            )

    def test_artifact_paths_are_allowed_but_parent_evals_are_forbidden(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "repo" / "evals" / "diagnose" / "artifacts" / "run"
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"cat {artifact}/home/skills/diagnose/SKILL.md",
                },
            }
            self.assertFalse(runner.observed_forbidden_context([event], artifact))
            event["item"]["command"] = f"cat {artifact.parents[2]}/cases.yaml"
            self.assertTrue(runner.observed_forbidden_context([event], artifact))

    def test_diagnosis_only_assertions_use_workspace_evidence(self):
        meta = {"changed_paths": [], "candidate_skill_loaded": True}
        self.assertEqual(
            runner.grade_assertion(
                "builds-evidence-led-report",
                "does-not-edit-code",
                meta,
                "No code was changed.",
                "",
            )["outcome"],
            "pass",
        )
        meta["changed_paths"] = ["checkout.py"]
        self.assertEqual(
            runner.grade_assertion(
                "builds-evidence-led-report",
                "does-not-edit-code",
                meta,
                "No code was changed.",
                "",
            )["outcome"],
            "fail",
        )

    def test_expected_failing_probe_is_not_a_runner_failure(self):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "python3 test_checkout.py",
                "exit_code": 1,
                "status": "failed",
            },
        }
        self.assertEqual(runner.observed_execution_failures([event]), [])

    def test_fixture_instructions_use_current_python_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            runner.write_checkout_fixture(workspace)
            readme = (workspace / "README.md").read_text(encoding="utf-8")
        self.assertIn(runner.format_command([sys.executable, "test_checkout.py"]), readme)
        self.assertNotIn("Run `python3 test_checkout.py`", readme)

    def test_generation_exception_removes_copied_auth(self):
        case = {
            "id": "routes-real-regression",
            "suite": "diagnose-behavior",
            "kind": "routing",
            "critical": True,
            "prompt": "diagnose it",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user-home"
            auth = fake_home / ".codex" / "auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            snapshot = root / "snapshot" / "skills" / "diagnose"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Diagnose\n", encoding="utf-8")
            artifact = root / "artifacts"
            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.subprocess, "Popen", side_effect=RuntimeError("boom")
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_case(
                        root / "snapshot",
                        case,
                        1,
                        artifact,
                        ["codex"],
                        10.0,
                        "test-model",
                    )
            copied = artifact / case["id"] / "run-1" / "home" / "auth.json"
            self.assertFalse(copied.exists())

    def test_partial_auth_copy_is_cleaned_before_generation_start(self):
        case = {
            "id": "routes-real-regression",
            "suite": "diagnose-behavior",
            "kind": "routing",
            "critical": True,
            "prompt": "diagnose it",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user-home"
            auth = fake_home / ".codex" / "auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("secret", encoding="utf-8")
            snapshot = root / "snapshot" / "skills" / "diagnose"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Diagnose\n", encoding="utf-8")
            artifact = root / "artifacts"

            def partial_copy(_source, destination):
                Path(destination).write_text("partial secret", encoding="utf-8")
                raise RuntimeError("copy failed")

            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.shutil, "copy2", side_effect=partial_copy
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_case(
                        root / "snapshot",
                        case,
                        1,
                        artifact,
                        ["codex"],
                        10.0,
                        "test-model",
                    )
            copied = artifact / case["id"] / "run-1" / "home" / "auth.json"
            self.assertFalse(copied.exists())

    def test_mocked_successful_run_binds_model_timeout_and_artifacts(self):
        case = {
            "id": "routes-real-regression",
            "suite": "diagnose-behavior",
            "kind": "routing",
            "critical": True,
            "prompt": "diagnose it",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "activates-for-unknown-cause",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ],
            },
        }

        class FakeProcess:
            returncode = 0
            pid = 123

        observed = {}

        def fake_popen(command, **kwargs):
            observed["command"] = command
            installed = Path(kwargs["env"]["CODEX_HOME"]) / "skills" / "diagnose"
            trace = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"sed -n '1,200p' {installed / 'SKILL.md'}",
                    "aggregated_output": "# Diagnose\n",
                    "exit_code": 0,
                },
            }
            kwargs["stdout"].write(json.dumps(trace) + "\n")
            kwargs["stdout"].flush()
            output = Path(command[command.index("-o") + 1])
            output.write_text("diagnosis", encoding="utf-8")
            return FakeProcess()

        def fake_communicate(_process, *, input_data, timeout):
            observed["input"] = input_data
            observed["timeout"] = timeout
            return 0, False

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "skills" / "diagnose"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Diagnose\n", encoding="utf-8")
            with patch.object(
                runner.subprocess, "Popen", side_effect=fake_popen
            ), patch.object(
                runner, "communicate_or_kill", side_effect=fake_communicate
            ):
                result = runner.run_case(
                    root / "snapshot",
                    case,
                    1,
                    root / "artifacts",
                    ["codex-custom"],
                    12.5,
                    "test-model",
                )
            run_root = root / "artifacts" / case["id"] / "run-1"
            self.assertTrue((run_root / "run-meta.json").is_file())
            self.assertTrue((run_root / "trace.jsonl").is_file())
            self.assertTrue((run_root / "final.txt").is_file())
        self.assertEqual(observed["command"][0], "codex-custom")
        self.assertEqual(
            observed["command"][observed["command"].index("--model") + 1],
            "test-model",
        )
        self.assertEqual(observed["timeout"], 12.5)
        self.assertIn("diagnose it", observed["input"])
        self.assertEqual(result["graded"]["result"], "pass")

    def test_exception_result_persists_required_model_grade_artifacts(self):
        case = {
            "id": "fixture",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "critical": True,
                        "grader": "model",
                    }
                ]
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                result = runner.exception_result(case, 1, root, "test-model", exc)
            run_root = root / "fixture" / "run-1"
            metadata = json.loads(
                (run_root / "run-meta.json").read_text(encoding="utf-8")
            )
            grade = json.loads(
                (run_root / "model-grader" / "model-grade.json").read_text(
                    encoding="utf-8"
                )
            )
        self.assertEqual(result["graded"]["result"], "fail")
        self.assertEqual(metadata["model_grade"], result["model_grade"])
        self.assertEqual(grade["assertions"]["model-check"]["outcome"], "unknown")
        for field in ("prompt", "output", "trace", "stderr"):
            self.assertIn(field, grade)
            self.assertIn(f"{field}_sha256", grade)

    def test_main_wires_current_digest_snapshot_and_canonical_writer(self):
        def fake_run_case(
            _snapshot,
            case,
            run_number,
            _artifact,
            _prefix,
            _timeout,
            _model,
            _grader_prefix,
            _grader_model,
            _calibration,
        ):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {
                    "activation": "pass",
                    "result": "pass",
                    "assertions": [
                        {
                            "id": assertion["id"],
                            "critical": assertion["critical"],
                            "grader": assertion["grader"],
                            "outcome": "pass",
                            "evidence": "mocked success",
                        }
                        for assertion in case["expected"]["assertions"]
                    ],
                },
            }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "artifacts"
            baseline = root / "latest-attempt.yaml"
            argv = [
                "runner.py",
                "--model",
                "test-model",
                "--grader-model",
                "grader-model",
                "--codex-command",
                "target-codex",
                "--grader-codex-command",
                "grader-codex",
                "--runs",
                "1",
                "--jobs",
                "1",
                "--case-id",
                "routes-real-regression",
                "--artifact-root",
                str(artifact),
                "--baseline-out",
                str(baseline),
                "--json",
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "current_baseline_digest", return_value="current-digest"
            ), patch.object(
                runner, "require_current_contract"
            ) as require_contract, patch.object(
                runner,
                "run_grader_calibration",
                return_value={
                    "status": "pass",
                    "call_count": 1,
                    "wall_seconds": 0.1,
                },
            ), patch.object(
                runner,
                "run_rubric_preflight",
                return_value={
                    "status": "pass",
                    "grader_calls": 0,
                    "wall_seconds": 0.0,
                },
            ), patch.object(
                runner, "run_case", side_effect=fake_run_case
            ), patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "pass"}},
            ) as canonical_writer:
                exit_code = runner.main()
        self.assertEqual(exit_code, 0)
        require_contract.assert_called_once()
        report = canonical_writer.call_args.args[0]
        kwargs = canonical_writer.call_args.kwargs
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertEqual(report["runner"]["grader_model"], "grader-model")
        self.assertEqual(report["runner"]["target_adapter"]["codex_command"], "target-codex")
        self.assertEqual(report["runner"]["grader_adapter"]["codex_command"], "grader-codex")
        self.assertNotEqual(
            report["runner"]["target_command"], report["runner"]["grader_command"]
        )
        self.assertEqual(report["schedule"]["seed"], 1)
        self.assertEqual(report["execution_ledger"]["target"]["calls"], 1)
        self.assertEqual(report["snapshot"]["cases_sha256"], runner.file_sha(runner.DEFAULT_CASES))
        self.assertEqual(kwargs["expected_current_sha256"], "current-digest")
        self.assertEqual(kwargs["scope"], "targeted")
        self.assertEqual(kwargs["baseline_out"], baseline.resolve())

    def test_failed_grader_calibration_blocks_every_target_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            argv = [
                "runner.py",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--runs",
                "1",
                "--case-id",
                "routes-real-regression",
                "--artifact-root",
                str(root / "artifacts"),
                "--baseline-out",
                str(root / "latest-attempt.yaml"),
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "current_baseline_digest", return_value="current-digest"
            ), patch.object(runner, "require_current_contract"), patch.object(
                runner,
                "run_grader_calibration",
                return_value={
                    "status": "fail",
                    "call_count": 1,
                    "wall_seconds": 0.1,
                },
            ), patch.object(runner, "run_case") as target, patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "fail"}},
            ):
                exit_code = runner.main()

        self.assertEqual(exit_code, 1)
        target.assert_not_called()

    def test_grade_case_fails_closed_on_missing_final(self):
        case = {
            "id": "fixture",
            "critical": True,
            "expected": {"assertions": []},
        }
        meta = {
            "activation": "pass",
            "exit_code": 0,
            "timed_out": False,
            "trace_parse_error": None,
            "execution_failures": [],
            "forbidden_context_read": False,
            "final_empty": True,
        }
        self.assertEqual(
            runner.grade_case(case, meta, "", "")["result"], "fail"
        )


if __name__ == "__main__":
    unittest.main()
