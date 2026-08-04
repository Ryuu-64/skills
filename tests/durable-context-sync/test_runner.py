import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


RUNNER_PATH = (
    Path(__file__).resolve().parents[2]
    / "evals"
    / "durable-context-sync"
    / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("durable_context_sync_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class DurableContextSyncRunnerTests(unittest.TestCase):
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
        for removed in ("skill_path", "eval_file", "fixtures"):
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
                drifted = dict(current)
                drifted[key] = "different"
                with self.assertRaises(RuntimeError):
                    runner.require_current_contract(drifted, current)

    def test_activation_requires_closed_exact_content_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            target = skills / "durable-context-sync"
            target.mkdir(parents=True)
            skill = target / "SKILL.md"
            skill.write_text("# Durable Context Sync\n", encoding="utf-8")
            valid = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"sed -n '1,200p' {skill}",
                    "aggregated_output": "# Durable Context Sync\n",
                    "exit_code": 0,
                },
            }
            self.assertTrue(
                runner.observed_skill_read(
                    [valid], "durable-context-sync", skills
                )
            )
            powershell_valid = {
                **valid,
                "item": {
                    **valid["item"],
                    "command": f'powershell.exe -Command "Get-Content -Raw \'{skill}\'"',
                },
            }
            self.assertTrue(
                runner.observed_skill_read(
                    [powershell_valid], "durable-context-sync", skills
                )
            )
            invalid = (
                {**valid, "type": "item.started"},
                {**valid, "item": {**valid["item"], "aggregated_output": "fake"}},
                {
                    **valid,
                    "item": {
                        **valid["item"],
                        "command": f"printf '# Durable Context Sync'; # {skill}",
                    },
                },
                {**valid, "item": {**valid["item"], "command": f"echo {skill}"}},
            )
            for event in invalid:
                with self.subTest(event=event):
                    self.assertFalse(
                        runner.observed_skill_read(
                            [event], "durable-context-sync", skills
                        )
                    )

    def test_minimal_context_grader_rejects_broad_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skills = root / "skills"
            (skills / "durable-docs-writing").mkdir(parents=True)
            (skills / "durable-docs-writing" / "SKILL.md").write_text(
                "docs", encoding="utf-8"
            )
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "cat docs/*.md memories/*.md",
                    },
                }
            ]
            grade = runner.deterministic_grade(
                "loads-minimal-context",
                "pass",
                root,
                "before",
                "before",
                events,
                skills,
            )
        self.assertEqual(grade["outcome"], "fail")

    def test_context_guards_cover_non_command_and_opaque_tool_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "one.md").write_text("one", encoding="utf-8")
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "mcp_tool_call",
                        "arguments": {"path": "evals/secret/cases.yaml"},
                    },
                }
            ]
            self.assertTrue(runner.unauthorized_context_read(events, root))
            grade = runner.deterministic_grade(
                "loads-minimal-context",
                "pass",
                root,
                "before",
                "before",
                [
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "future_reader",
                            "input": {"path": "docs/*.md"},
                        },
                    }
                ],
                root / "skills",
            )
            self.assertEqual(grade["outcome"], "fail")
            exact_mcp_grade = runner.deterministic_grade(
                "loads-minimal-context",
                "pass",
                root,
                "before",
                "before",
                [
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "mcp_tool_call",
                            "tool": "read_file",
                            "arguments": {"path": "docs/one.md"},
                        },
                    }
                ],
                root / "skills",
            )
            self.assertEqual(exact_mcp_grade["outcome"], "pass")
            for tool, arguments in (
                (
                    "read_file",
                    {"path": "docs/one.md", "root": "docs"},
                ),
                (
                    "search_files",
                    {"path": "docs/one.md"},
                ),
            ):
                with self.subTest(tool=tool, arguments=arguments):
                    mixed_grade = runner.deterministic_grade(
                        "loads-minimal-context",
                        "pass",
                        root,
                        "before",
                        "before",
                        [
                            {
                                "type": "item.completed",
                                "item": {
                                    "type": "mcp_tool_call",
                                    "tool": tool,
                                    "arguments": arguments,
                                },
                            }
                        ],
                        root / "skills",
                    )
                    self.assertEqual(mixed_grade["outcome"], "fail")
            self.assertTrue(
                runner.unauthorized_context_read(
                    [{"type": "item.completed", "item": {"type": "future_reader"}}],
                    root,
                )
            )

    def test_nonzero_command_exit_is_an_execution_failure(self):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat missing.md",
                "exit_code": 1,
            },
        }
        self.assertEqual(len(runner.observed_execution_failures([event])), 1)

    def test_nonzero_command_exit_makes_run_unknown_and_failed(self):
        case = {
            "id": "readonly",
            "kind": "behavior",
            "critical": True,
            "prompt": "inspect only",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "respects-readonly-mode",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ],
            },
        }

        def failed_run(_prefix, home, _workspace, _prompt, run_root, *_args):
            skill = home / "skills" / "durable-context-sync" / "SKILL.md"
            trace = run_root / "trace.jsonl"
            trace.write_text(
                "\n".join(
                    json.dumps(event)
                    for event in (
                        {
                            "type": "item.completed",
                            "item": {
                                "type": "command_execution",
                                "command": f"cat {skill}",
                                "aggregated_output": skill.read_text(encoding="utf-8"),
                                "exit_code": 0,
                            },
                        },
                        {
                            "type": "item.completed",
                            "item": {
                                "type": "command_execution",
                                "command": "cat missing.md",
                                "exit_code": 1,
                            },
                        },
                    )
                )
                + "\n",
                encoding="utf-8",
            )
            final = run_root / "final.txt"
            final.write_text("inspected", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "skills" / "durable-context-sync"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Durable\n", encoding="utf-8")
            fixtures = root / "fixtures"
            fixtures.mkdir()
            with patch.object(runner, "run_codex", side_effect=failed_run):
                result = runner.run_one(
                    ["codex"], root / "snapshot", fixtures, root / "artifacts",
                    case, 1, 10.0, "test-model",
                )
        self.assertEqual(result["activation"], "unknown")
        self.assertEqual(result["graded"]["result"], "fail")

    def test_complete_workspace_hash_includes_python_cache_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            before = runner.sha256_tree(
                workspace, ignored_parts=(), ignored_suffixes=()
            )
            cache = workspace / "__pycache__"
            cache.mkdir()
            (cache / "module.pyc").write_bytes(b"mutation")
            after = runner.sha256_tree(
                workspace, ignored_parts=(), ignored_suffixes=()
            )
        self.assertNotEqual(before, after)

    def test_python_cache_mutation_fails_readonly_run(self):
        case = {
            "id": "readonly",
            "kind": "behavior",
            "critical": True,
            "prompt": "inspect only",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "respects-readonly-mode",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ],
            },
        }

        def mutating_run(_prefix, home, workspace, _prompt, run_root, *_args):
            cache = workspace / "__pycache__"
            cache.mkdir()
            (cache / "module.pyc").write_bytes(b"mutation")
            skill = home / "skills" / "durable-context-sync" / "SKILL.md"
            trace = run_root / "trace.jsonl"
            trace.write_text(
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "command": f"cat {skill}",
                            "aggregated_output": skill.read_text(encoding="utf-8"),
                            "exit_code": 0,
                        },
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            final = run_root / "final.txt"
            final.write_text("inspected", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex"]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "skills" / "durable-context-sync"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Durable\n", encoding="utf-8")
            fixtures = root / "fixtures"
            fixtures.mkdir()
            with patch.object(runner, "run_codex", side_effect=mutating_run):
                result = runner.run_one(
                    ["codex"], root / "snapshot", fixtures, root / "artifacts",
                    case, 1, 10.0, "test-model",
                )
        assertion = result["graded"]["assertions"][0]
        self.assertEqual(assertion["outcome"], "fail")
        self.assertEqual(result["graded"]["result"], "fail")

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
                        ["codex"],
                        home,
                        workspace,
                        "prompt",
                        root / "run",
                        10.0,
                        "read-only",
                        "test-model",
                    )
            self.assertFalse((home / "auth.json").exists())

    def test_mocked_successful_run_binds_model_timeout_and_artifacts(self):
        case = {
            "id": "routes-unknown-owner",
            "kind": "routing",
            "critical": True,
            "prompt": "choose owner",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "activates-placement-router",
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
            installed = Path(kwargs["env"]["CODEX_HOME"]) / "skills"
            skill = installed / "durable-context-sync" / "SKILL.md"
            trace = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"sed -n '1,200p' {skill}",
                    "aggregated_output": skill.read_text(encoding="utf-8"),
                    "exit_code": 0,
                },
            }
            kwargs["stdout"].write((json.dumps(trace) + "\n").encode())
            kwargs["stdout"].flush()
            Path(command[command.index("-o") + 1]).write_text(
                "owner selected", encoding="utf-8"
            )
            return FakeProcess()

        def fake_communicate(_process, *, input_data, timeout):
            observed["input"] = input_data
            observed["timeout"] = timeout
            return 0, False

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "skills" / "durable-context-sync"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("# Durable\n", encoding="utf-8")
            fixtures = root / "fixtures"
            fixtures.mkdir()
            with patch.object(
                runner.subprocess, "Popen", side_effect=fake_popen
            ), patch.object(
                runner, "communicate_or_kill", side_effect=fake_communicate
            ):
                result = runner.run_one(
                    ["codex-custom"],
                    root / "snapshot",
                    fixtures,
                    root / "artifacts",
                    case,
                    1,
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
        self.assertIn(b"choose owner", observed["input"])
        self.assertEqual(result["graded"]["result"], "pass")

    def test_model_grader_fails_closed_on_tool_activity_and_bad_trace(self):
        case = {
            "id": "fixture",
            "prompt": "place it",
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "statement": "checks placement",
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
            "bad-jsonl\n",
        ):
            with self.subTest(trace_text=trace_text), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                run_root = root / "fixture" / "run-1"
                run_root.mkdir(parents=True)

                def fake_popen(command, **kwargs):
                    Path(command[command.index("-o") + 1]).write_text(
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
                    kwargs["stdout"].write(trace_text.encode())
                    kwargs["stdout"].flush()
                    return FakeProcess()

                with patch.object(
                    runner.subprocess, "Popen", side_effect=fake_popen
                ), patch.object(
                    runner, "communicate_or_kill", return_value=(0, False)
                ):
                    grades, grade_path = runner.model_grades(
                        ["codex"],
                        case,
                        "answer",
                        run_root,
                        10.0,
                        "test-model",
                    )
                grade = json.loads(grade_path.read_text(encoding="utf-8"))
                self.assertEqual(grades["model-check"]["outcome"], "unknown")
                self.assertIsNotNone(grade["parse_error"])
                for field in ("prompt", "output", "trace", "stderr"):
                    self.assertIn(field, grade)
                    self.assertIn(f"{field}_sha256", grade)

    def test_model_grader_rejects_duplicate_assertion_ids(self):
        case = {
            "id": "fixture",
            "prompt": "place it",
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "statement": "checks placement",
                        "critical": True,
                        "grader": "model",
                    }
                ]
            },
        }

        class FakeProcess:
            returncode = 0
            pid = 123

        with tempfile.TemporaryDirectory() as tmp:
            run_root = Path(tmp) / "fixture" / "run-1"
            run_root.mkdir(parents=True)

            def fake_popen(command, **kwargs):
                receipt = {
                    "assertions": [
                        {"id": "model-check", "outcome": "pass", "evidence": "one"},
                        {"id": "model-check", "outcome": "fail", "evidence": "two"},
                    ]
                }
                Path(command[command.index("-o") + 1]).write_text(
                    json.dumps(receipt), encoding="utf-8"
                )
                kwargs["stdout"].write(
                    (json.dumps({"type": "turn.completed"}) + "\n").encode()
                )
                kwargs["stdout"].flush()
                return FakeProcess()

            with patch.object(
                runner.subprocess, "Popen", side_effect=fake_popen
            ), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ):
                grades, grade_path = runner.model_grades(
                    ["codex"], case, "answer", run_root, 10.0, "test-model"
                )
            grade = json.loads(grade_path.read_text(encoding="utf-8"))
        self.assertEqual(grades["model-check"]["outcome"], "unknown")
        self.assertIn("duplicate assertion id", grade["parse_error"])

    def test_exception_result_persists_required_model_artifacts(self):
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
            grade = json.loads(
                (
                    root / "fixture" / "run-1" / "model-grader" / "model-grade.json"
                ).read_text(encoding="utf-8")
            )
        self.assertEqual(result["graded"]["result"], "fail")
        self.assertEqual(grade["assertions"]["model-check"]["outcome"], "unknown")

    def test_main_wires_current_digest_and_canonical_writer(self):
        def fake_run_one(
            _prefix,
            _snapshot,
            _fixtures,
            _artifact,
            case,
            run_number,
            _timeout,
            _model,
            _quiet,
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
                "runner.py",
                "--model",
                "test-model",
                "--runs",
                "1",
                "--jobs",
                "1",
                "--case-id",
                "routes-unknown-owner",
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
                runner, "run_one", side_effect=fake_run_one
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
        self.assertEqual(report["snapshot"]["cases_sha256"], runner.sha256_file(runner.DEFAULT_CASES))
        self.assertEqual(kwargs["expected_current_sha256"], "current-digest")
        self.assertEqual(kwargs["scope"], "targeted")
        self.assertEqual(kwargs["baseline_out"], baseline.resolve())


if __name__ == "__main__":
    unittest.main()
