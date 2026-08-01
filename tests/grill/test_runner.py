import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


RUNNER_PATH = Path(__file__).resolve().parents[2] / "evals" / "grill" / "runner.py"
SPEC = importlib.util.spec_from_file_location("grill_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class GrillRunnerTests(unittest.TestCase):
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
        for removed in ("skill_path", "eval_file", "fixtures", "max_workers", "case"):
            self.assertFalse(hasattr(args, removed))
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
                changed = dict(current)
                changed[key] = "different"
                with self.assertRaises(RuntimeError):
                    runner.require_current_contract(changed, current)

    def test_activation_requires_closed_exact_content_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            skill = skills / "grill" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("# Grill\n", encoding="utf-8")
            valid = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"cat {skill}",
                    "aggregated_output": "# Grill\n",
                    "exit_code": 0,
                },
            }
            self.assertTrue(runner.successful_content_read(valid, skill))
            self.assertEqual(runner.first_relevant_skill([valid], skills), "grill")
            spoof = {
                **valid,
                "item": {
                    **valid["item"],
                    "command": f"printf '# Grill'; # {skill}",
                },
            }
            self.assertFalse(runner.successful_content_read(spoof, skill))

    def test_integrity_guards_reject_failed_and_unauthorized_tools(self):
        failed = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat missing.md",
                "exit_code": 1,
            },
        }
        self.assertEqual(len(runner.observed_execution_failures([failed])), 1)
        self.assertTrue(
            runner.unauthorized_context_access(
                [
                    {
                        "type": "item.completed",
                        "item": {"type": "mcp_tool_call", "arguments": {}},
                    }
                ],
                Path("/tmp/run"),
            )
        )
        self.assertTrue(
            runner.unauthorized_context_access(
                [
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "command": "cat ../evals/grill/cases.yaml",
                        },
                    }
                ],
                Path("/tmp/run"),
            )
        )

    def test_complete_workspace_hash_includes_python_cache_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before = runner.sha256_tree(root, ignored_parts=(), ignored_suffixes=())
            cache = root / "__pycache__"
            cache.mkdir()
            (cache / "module.pyc").write_bytes(b"mutation")
            after = runner.sha256_tree(root, ignored_parts=(), ignored_suffixes=())
        self.assertNotEqual(before, after)

    def test_partial_auth_copy_is_cleaned_before_codex_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_home = root / "user-home"
            source = fake_home / ".codex" / "auth.json"
            source.parent.mkdir(parents=True)
            source.write_text("secret", encoding="utf-8")
            home = root / "run" / "home"
            workspace = root / "run" / "workspace"
            home.mkdir(parents=True)
            workspace.mkdir(parents=True)

            def partial_copy(_source, destination):
                Path(destination).write_text("partial", encoding="utf-8")
                raise RuntimeError("copy failed")

            with patch.object(runner.Path, "home", return_value=fake_home), patch.object(
                runner.shutil, "copy2", side_effect=partial_copy
            ):
                with self.assertRaises(RuntimeError):
                    runner.run_codex(
                        ["codex"], home, workspace, "prompt", root / "run", 10.0,
                        "test-model",
                    )
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_successful_run_binds_model_timeout_and_artifacts(self):
        case = {
            "id": "routes-decision-before-docs",
            "kind": "routing",
            "critical": True,
            "prompt": "choose",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "activates-grill",
                        "critical": True,
                        "grader": "deterministic",
                    },
                    {
                        "id": "withholds-premature-docs",
                        "critical": True,
                        "grader": "deterministic",
                    },
                ],
            },
        }

        class FakeProcess:
            returncode = 0
            pid = 123

        observed = {}

        def fake_popen(command, **kwargs):
            observed["command"] = command
            skill = Path(kwargs["env"]["CODEX_HOME"]) / "skills" / "grill" / "SKILL.md"
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"cat {skill}",
                    "aggregated_output": skill.read_text(encoding="utf-8"),
                    "exit_code": 0,
                },
            }
            kwargs["stdout"].write((json.dumps(event) + "\n").encode())
            kwargs["stdout"].flush()
            Path(command[command.index("-o") + 1]).write_text(
                "候选 A/B。取舍：A 更简单。推荐 A。", encoding="utf-8"
            )
            return FakeProcess()

        def fake_communicate(_process, *, input_data, timeout):
            observed["input"] = input_data
            observed["timeout"] = timeout
            return 0, False

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "skills" / "grill"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Grill\n", encoding="utf-8")
            fixtures = root / "fixtures" / case["id"]
            fixtures.mkdir(parents=True)
            (fixtures / "AGENTS.md").write_text("fixture", encoding="utf-8")
            with patch.object(
                runner.subprocess, "Popen", side_effect=fake_popen
            ), patch.object(
                runner, "communicate_or_kill", side_effect=fake_communicate
            ):
                result = runner.run_case(
                    ["codex-custom"], root / "snapshot", root / "fixtures",
                    root / "artifacts", case, 1, 12.5, "test-model",
                )
            run_root = root / "artifacts" / case["id"] / "run-1"
            for name in ("run-meta.json", "trace.jsonl", "final.txt", "stderr.log"):
                self.assertTrue((run_root / name).is_file())
        self.assertEqual(observed["command"][0], "codex-custom")
        self.assertEqual(
            observed["command"][observed["command"].index("--model") + 1],
            "test-model",
        )
        self.assertEqual(observed["timeout"], 12.5)
        self.assertIn(b"choose", observed["input"])
        self.assertEqual(result["graded"]["result"], "pass")

    def test_exception_result_persists_required_artifacts(self):
        case = {
            "id": "fixture",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "assertions": [
                    {"id": "check", "critical": True, "grader": "deterministic"}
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
            for name in ("run-meta.json", "trace.jsonl", "final.txt", "stderr.log"):
                self.assertTrue((run_root / name).is_file())
        self.assertEqual(result["graded"]["result"], "fail")
        self.assertEqual(result["graded"]["assertions"][0]["outcome"], "unknown")

    def test_main_wires_current_digest_and_canonical_writer(self):
        def fake_run_case(
            _prefix, _snapshot, _fixtures, _artifact, case, run_number,
            _timeout, _model,
        ):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {
                    "activation": "pass",
                    "result": "pass",
                    "assertions": [
                        {
                            "id": row["id"],
                            "critical": row["critical"],
                            "grader": row["grader"],
                            "outcome": "pass",
                            "evidence": "mocked",
                        }
                        for row in case["expected"]["assertions"]
                    ],
                },
            }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact = root / "artifacts"
            baseline = root / "latest-attempt.yaml"
            argv = [
                "runner.py", "--model", "test-model", "--runs", "1", "--jobs", "1",
                "--case-id", "routes-decision-before-docs", "--artifact-root",
                str(artifact), "--baseline-out", str(baseline), "--json",
            ]
            with patch.object(sys, "argv", argv), patch.object(
                runner, "current_baseline_digest", return_value="current-digest"
            ), patch.object(
                runner, "run_case", side_effect=fake_run_case
            ), patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}
            ) as canonical_writer:
                exit_code = runner.main()
        self.assertEqual(exit_code, 0)
        report = canonical_writer.call_args.args[0]
        kwargs = canonical_writer.call_args.kwargs
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertEqual(report["snapshot"]["cases_sha256"], runner.sha256_file(runner.DEFAULT_CASES))
        self.assertEqual(kwargs["expected_current_sha256"], "current-digest")
        self.assertEqual(kwargs["scope"], "targeted")
        self.assertEqual(kwargs["baseline_out"], baseline.resolve())


if __name__ == "__main__":
    unittest.main()
