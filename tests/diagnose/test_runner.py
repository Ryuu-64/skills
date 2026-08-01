import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


RUNNER_PATH = (
    Path(__file__).resolve().parents[2] / "evals" / "diagnose" / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("diagnose_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class DiagnoseRunnerTests(unittest.TestCase):
    def test_parse_args_requires_model_and_uses_unified_surface(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "12.5"],
        ):
            args = runner.parse_args()
        self.assertEqual(args.model, "test-model")
        self.assertEqual(args.timeout, 12.5)
        self.assertFalse(hasattr(args, "skill_path"))
        self.assertFalse(hasattr(args, "eval_file"))
        self.assertFalse(hasattr(args, "max_workers"))
        self.assertFalse(hasattr(args, "case"))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), patch.object(
                sys,
                "argv",
                ["runner.py", "--model", "test-model", "--timeout", value],
            ):
                with self.assertRaises(SystemExit):
                    runner.parse_args()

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
            },
        }
        self.assertEqual(runner.observed_execution_failures([event]), [])

    def test_fixture_instructions_use_current_python_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            runner.write_checkout_fixture(workspace)
            readme = (workspace / "README.md").read_text(encoding="utf-8")
        self.assertIn(runner.format_command([sys.executable, "test_checkout.py"]), readme)
        self.assertNotIn("python3 test_checkout.py", readme)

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

    def test_model_grader_fails_closed_on_tool_activity_and_bad_trace(self):
        case = {
            "id": "fixture",
            "kind": "behavior",
            "critical": True,
            "prompt": "diagnose",
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "statement": "checks evidence",
                        "critical": True,
                        "grader": "model",
                    }
                ]
            },
        }

        class FakeProcess:
            returncode = 0
            pid = 123

        for trace_text in (
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {"type": "command_execution", "command": "pwd"},
                }
            )
            + "\n",
            "not-jsonl\n",
        ):
            with self.subTest(trace_text=trace_text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                run_root = root / "fixture" / "run-1"
                run_root.mkdir(parents=True)
                (run_root / "final.txt").write_text("answer", encoding="utf-8")

                def fake_popen(command, **kwargs):
                    output = Path(command[command.index("-o") + 1])
                    output.write_text(
                        json.dumps(
                            {
                                "assertions": [
                                    {
                                        "id": "model-check",
                                        "outcome": "pass",
                                        "evidence": "claimed",
                                    }
                                ]
                            }
                        ),
                        encoding="utf-8",
                    )
                    kwargs["stdout"].write(trace_text)
                    kwargs["stdout"].flush()
                    return FakeProcess()

                with patch.object(
                    runner.subprocess, "Popen", side_effect=fake_popen
                ), patch.object(
                    runner, "communicate_or_kill", return_value=(0, False)
                ):
                    grades = runner.run_model_grader(
                        case, 1, root, 10.0, ["codex"], "test-model"
                    )
                grade = json.loads(
                    (
                        run_root / "model-grader" / "model-grade.json"
                    ).read_text(encoding="utf-8")
                )
                self.assertEqual(grades["model-check"]["outcome"], "unknown")
                self.assertIsNotNone(grade["parse_error"])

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
