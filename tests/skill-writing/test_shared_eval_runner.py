from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "skill-writing" / "scripts" / "run_skill_eval.py"
SCRIPTS_ROOT = RUNNER_PATH.parent
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

from eval_runner import assertions, execution, runner  # noqa: E402

from validate_repository import regression_artifact_errors  # noqa: E402


class SharedEvalRunnerTests(unittest.TestCase):
    def test_required_reads_must_finish_before_the_final_agent_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_root = Path(tmp) / "skills" / "example"
            reference = skill_root / "references" / "details.md"
            reference.parent.mkdir(parents=True)
            reference.write_text("details\n", encoding="utf-8")
            read = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": f"cat {reference}",
                    "exit_code": 0,
                },
            }
            message = {"type": "item.completed", "item": {"type": "agent_message"}}
            expected = ["references/details.md"]
            self.assertEqual(
                assertions.required_reads_before_final([message, read, message], skill_root, expected),
                {"references/details.md": True},
            )
            self.assertEqual(
                assertions.required_reads_before_final([message, read], skill_root, expected),
                {"references/details.md": False},
            )
            failed = {**read, "item": {**read["item"], "exit_code": 1}}
            self.assertEqual(
                assertions.required_reads_before_final([failed, message], skill_root, expected),
                {"references/details.md": False},
            )

    def test_fixture_mcp_assertions_check_exact_calls_and_allowed_tools(self) -> None:
        calls = [
            {"tool": "read_thread", "arguments": {"threadId": "one"}},
            {"tool": "read_thread", "arguments": {"threadId": "two"}},
        ]
        exact = {
            "grader_config": {
                "check": "fixture-mcp-tool-called",
                "tool": "read_thread",
                "count": 1,
                "arguments": {"threadId": "one"},
            }
        }
        self.assertEqual(assertions.fixture_mcp_grade(exact, calls)["outcome"], "fail")
        self.assertEqual(
            assertions.fixture_mcp_grade(
                {"grader_config": {"check": "fixture-mcp-only-tools", "allowed": ["read_thread"]}},
                calls,
            )["outcome"],
            "pass",
        )
        self.assertEqual(
            assertions.fixture_mcp_grade(
                {"grader_config": {"check": "fixture-mcp-only-tools", "allowed": ["read_thread"]}},
                calls + [{"tool": "set_thread_title", "arguments": {}}],
            )["outcome"],
            "fail",
        )

    def routing_fixture(self) -> tuple[dict, dict]:
        case = {
            "id": "routes-known-fix",
            "kind": "routing",
            "critical": True,
            "prompt": "Fix the known bug test-first.",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "routes-to-tdd",
                        "statement": "The request enters tdd.",
                        "grader": "deterministic",
                        "grader_config": {
                            "check": "entry-skill-in",
                            "allowed": ["tdd"],
                        },
                        "critical": True,
                    }
                ],
            },
        }
        suite = {
            "schema_version": 1,
            "suite": "tdd-routing",
            "skill": "tdd",
            "execution": {
                "engine": "shared",
                "profile": "isolated-skill-routing",
                "adjacent_skills": [],
            },
            "cases": [case],
        }
        return suite, case

    def test_cli_and_contract_fail_closed(self) -> None:
        with self.assertRaises(SystemExit):
            runner.parse_args([])
        args = runner.parse_args(
            ["--skill", "tdd", "--model", "m", "--timeout", "2.5"]
        )
        self.assertEqual((args.skill, args.model, args.timeout), ("tdd", "m", 2.5))
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value), self.assertRaises(SystemExit):
                runner.parse_args(
                    ["--skill", "tdd", "--model", "m", "--timeout", value]
                )
        current = {
            "skill_md_sha256": "a",
            "package_sha256": "b",
            "cases_sha256": "c",
        }
        runner.require_current_contract(dict(current), current)
        with self.assertRaises(RuntimeError):
            runner.require_current_contract(
                {**current, "cases_sha256": "changed"}, current
            )

    def test_freeze_snapshot_records_root_target_manifest_and_tree_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = Path(tmp) / "artifact" / "snapshot"
            target = snapshot / "skills" / "example-skill"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("instructions\n", encoding="utf-8")
            contract = {
                "skill_md_sha256": "a" * 64,
                "package_sha256": "b" * 64,
                "cases_sha256": "c" * 64,
            }
            adapter = {
                "codex": "codex",
                "codex_command": None,
                "codex_npx_version": None,
            }
            command = {"command": "codex", "files": {}}

            manifest_path, snapshot_sha = runner.freeze_snapshot(
                snapshot,
                skill_name="example-skill",
                contract=contract,
                target_model="target-model",
                grader_model="grader-model",
                schedule_seed=7,
                target_adapter=adapter,
                grader_adapter=adapter,
                target_command=command,
                grader_command=command,
                runner_source_sha256="d" * 64,
                runner_modules_sha256={"eval_runner/execution.py": "f" * 64},
                runner_support_sha256="e" * 64,
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            observed_tree_sha = runner.sha256_tree(snapshot)

        self.assertEqual(manifest_path, snapshot / "freeze-manifest.json")
        self.assertEqual(manifest["target_skill"], "example-skill")
        self.assertEqual(manifest["target_relpath"], "skills/example-skill")
        self.assertEqual(
            list(manifest["files"]), ["skills/example-skill/SKILL.md"]
        )
        self.assertEqual(snapshot_sha, observed_tree_sha)

    def test_grader_inherits_target_adapter_unless_explicitly_overridden(self) -> None:
        target = runner.parse_args(
            [
                "--skill", "tdd", "--model", "m",
                "--codex-command", "target-codex --profile deepseek",
            ]
        )
        self.assertEqual(
            runner.grader_command_prefix(target),
            runner.codex_command_prefix(target),
        )
        self.assertEqual(
            runner.adapter_request(target, grader=True),
            runner.adapter_request(target),
        )

        explicit = runner.parse_args(
            [
                "--skill", "tdd", "--model", "m",
                "--codex-command", "target-codex --profile deepseek",
                "--grader-codex-command", "grader-codex --profile judge",
            ]
        )
        self.assertEqual(
            runner.grader_command_prefix(explicit),
            runner.codex_command_prefix(
                runner.argparse.Namespace(
                    codex=explicit.codex,
                    codex_command=explicit.grader_codex_command,
                    codex_npx_version=None,
                )
            ),
        )
        self.assertEqual(
            runner.adapter_request(explicit, grader=True)["codex_command"],
            "grader-codex --profile judge",
        )

    def test_run_codex_layers_and_removes_isolated_profile(self) -> None:
        class FakeProcess:
            returncode = 0
            pid = 1

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "deepseek.config.toml"
            source.write_text('model_provider = "deepseek"\n', encoding="utf-8")
            user_home = root / "user"
            auth = user_home / ".codex" / "auth.json"
            auth.parent.mkdir(parents=True)
            auth.write_text("chatgpt-auth", encoding="utf-8")
            home = root / "home"
            workspace = root / "workspace"
            run_root = root / "run"
            home.mkdir()
            workspace.mkdir()
            run_root.mkdir()

            def popen(command, **_kwargs):
                self.assertTrue((home / "deepseek.config.toml").is_file())
                self.assertFalse((home / "auth.json").exists())
                return FakeProcess()

            with patch.object(execution.Path, "home", return_value=user_home), patch.object(
                execution.subprocess, "Popen", side_effect=popen
            ), patch.object(
                execution, "communicate_or_kill", return_value=(0, False)
            ):
                *_result, command = execution.run_codex(
                    ["codex"], home, workspace, "prompt", run_root,
                    2.0, "deepseek-v4-flash", source,
                )

        self.assertEqual(command[command.index("--profile") + 1], "deepseek")
        self.assertNotIn("--ignore-user-config", command)
        self.assertFalse((home / "deepseek.config.toml").exists())

    def test_declarative_entry_skill_check(self) -> None:
        assertion = {
            "id": "routes-to-tdd",
            "grader": "deterministic",
            "grader_config": {
                "check": "entry-skill-in",
                "allowed": ["tdd"],
            },
        }

        self.assertEqual(
            assertions.deterministic_grade(assertion, "tdd")["outcome"], "pass"
        )
        self.assertEqual(
            assertions.deterministic_grade(assertion, "diagnose")["outcome"], "fail"
        )
        self.assertEqual(
            assertions.deterministic_grade(
                {**assertion, "grader_config": {"check": "unknown", "allowed": ["tdd"]}},
                "tdd",
            )["outcome"],
            "unknown",
        )
        self.assertEqual(
            assertions.deterministic_grade(
                {
                    **assertion,
                    "grader_config": {
                        "check": "entry-skill-not-in",
                        "denied": ["diagnose"],
                    },
                },
                None,
            )["outcome"],
            "pass",
        )
        workspace_assertion = {
            **assertion,
            "grader_config": {"check": "workspace-unchanged"},
        }
        self.assertEqual(
            assertions.deterministic_grade(workspace_assertion, "diagnose", [])["outcome"],
            "pass",
        )
        self.assertEqual(
            assertions.deterministic_grade(
                workspace_assertion, "diagnose", ["checkout.py"]
            )["outcome"],
            "fail",
        )
        exact_link = {
            **assertion,
            "grader_config": {
                "check": "markdown-link-exact-destination",
                "destination": "https://example.test/tasks/42",
                "count": 1,
            },
        }
        self.assertEqual(
            assertions.deterministic_grade(
                exact_link,
                "demo",
                final="[Open task](https://example.test/tasks/42)",
            )["outcome"],
            "pass",
        )
        self.assertEqual(
            assertions.deterministic_grade(
                exact_link,
                "demo",
                final="Task: https://example.test/tasks/42",
            )["outcome"],
            "fail",
        )
        forbidden_links = {
            **assertion,
            "grader_config": {
                "check": "markdown-link-destination-not-in",
                "destinations": ["https://example.test/issues/42"],
            },
        }
        self.assertEqual(
            assertions.deterministic_grade(
                forbidden_links,
                "demo",
                final="[Open task](https://example.test/tasks/42)",
            )["outcome"],
            "pass",
        )
        self.assertEqual(
            assertions.deterministic_grade(
                forbidden_links,
                "demo",
                final="[Wrong object](https://example.test/issues/42)",
            )["outcome"],
            "fail",
        )

    def test_tdd_suite_is_data_only_and_uses_shared_runner(self) -> None:
        suite = runner.load_suite(REPO_ROOT, "tdd", [])

        self.assertEqual(suite["execution"]["engine"], "shared")
        self.assertFalse((REPO_ROOT / "evals" / "tdd" / "runner.py").exists())
        deterministic = [
            assertion
            for case in suite["cases"]
            for assertion in case["expected"]["assertions"]
            if assertion["grader"] == "deterministic"
        ]
        self.assertTrue(deterministic)
        self.assertTrue(all("grader_config" in row for row in deterministic))

    def test_diagnose_suite_is_data_only_and_uses_workspace_profile(self) -> None:
        suite = runner.load_suite(REPO_ROOT, "diagnose", [])

        self.assertEqual(suite["execution"]["profile"], "isolated-skill-workspace")
        self.assertEqual(
            suite["execution"]["grader_calibration"], "grader-calibration.yaml"
        )
        self.assertTrue(suite["execution"]["require_distinct_models"])
        self.assertFalse((REPO_ROOT / "evals" / "diagnose" / "runner.py").exists())
        self.assertFalse((REPO_ROOT / "tests" / "diagnose" / "test_runner.py").exists())
        self.assertIn("checkout-rounding", suite["fixtures"])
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
        fixture_cases = {case["id"]: case.get("fixture") for case in suite["cases"]}
        self.assertEqual(
            fixture_cases["builds-evidence-led-report"], "checkout-rounding"
        )

    def test_workspace_fixture_is_rendered_and_material_changes_are_filtered(self) -> None:
        suite = {
            "fixtures": {
                "probe": {
                    "README.md": "Run `{{python}} probe.py`.",
                    "nested/probe.py": "print('ok')\n",
                }
            }
        }
        case = {"fixture": "probe"}
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            execution.install_case_fixture(suite, case, workspace)
            readme = (workspace / "README.md").read_text(encoding="utf-8")

        self.assertIn(execution.format_command([sys.executable]), readme)
        self.assertEqual(
            execution.material_changed_paths(
                ["__pycache__/probe.pyc", "nested/probe.py"],
                ["python-cache"],
            ),
            ["nested/probe.py"],
        )

    def test_workspace_profile_ignores_expected_failing_probe_as_infrastructure(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "python test_checkout.py",
                "exit_code": 1,
                "status": "failed",
            },
        }

        self.assertTrue(execution.execution_failures([event]))
        self.assertEqual(
            execution.execution_failures([event], include_command_failures=False), []
        )

    def test_mocked_workspace_profile_allows_probe_artifacts_but_rejects_code_mutation(self) -> None:
        case = {
            "id": "diagnoses-probe",
            "kind": "behavior",
            "critical": True,
            "prompt": "Diagnose it without editing code.",
            "fixture": "probe",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "activates-diagnose",
                        "statement": "Diagnose is the entry skill.",
                        "grader": "deterministic",
                        "grader_config": {
                            "check": "entry-skill-in",
                            "allowed": ["diagnose"],
                        },
                        "critical": True,
                    },
                    {
                        "id": "does-not-edit-code",
                        "statement": "The workspace remains unchanged.",
                        "grader": "deterministic",
                        "grader_config": {"check": "workspace-unchanged"},
                        "critical": True,
                    },
                ],
            },
        }
        suite = {
            "skill": "diagnose",
            "execution": {
                "profile": "isolated-skill-workspace",
                "adjacent_skills": [],
                "allowed_workspace_artifacts": ["python-cache"],
            },
            "fixtures": {"probe": {"probe.py": "raise SystemExit(1)\n"}},
        }

        def fake_run(
            _prefix, home, workspace, _prompt, run_root,
            _timeout, _model, _profile, *, sandbox,
        ):
            self.assertEqual(sandbox, "workspace-write")
            cache = workspace / "__pycache__" / "probe.pyc"
            cache.parent.mkdir()
            cache.write_bytes(b"runtime cache")
            skill_path = home / "skills/diagnose/SKILL.md"
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": f"cat {skill_path}",
                        "aggregated_output": skill_path.read_text(encoding="utf-8"),
                        "exit_code": 0,
                    },
                },
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "python probe.py",
                        "exit_code": 1,
                        "status": "failed",
                    },
                },
            ]
            trace = run_root / "trace.jsonl"
            trace.write_text(
                "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
            )
            final = run_root / "final.txt"
            final.write_text("Evidence is insufficient for a fix.", encoding="utf-8")
            stderr = run_root / "stderr.log"
            stderr.touch()
            return 0, False, final, trace, stderr, ["codex", "--sandbox", sandbox]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/diagnose/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("# Diagnose\n", encoding="utf-8")
            with patch.object(execution, "run_codex", side_effect=fake_run):
                passing = execution.run_one(
                    ["codex"], ["grader"], root / "snapshot", root / "artifacts",
                    suite, case, 1, 2.0, "target", "grader", repo_root=REPO_ROOT,
                )

            def mutating_run(*args, **kwargs):
                result = fake_run(*args, **kwargs)
                workspace = args[2]
                (workspace / "probe.py").write_text("print('patched')\n", encoding="utf-8")
                return result

            with patch.object(execution, "run_codex", side_effect=mutating_run):
                mutated = execution.run_one(
                    ["codex"], ["grader"], root / "snapshot", root / "artifacts",
                    suite, case, 2, 2.0, "target", "grader", repo_root=REPO_ROOT,
                )

        self.assertEqual(passing["graded"]["result"], "pass")
        self.assertEqual(passing["material_changed_paths"], [])
        self.assertEqual(mutated["activation"], "unknown")
        self.assertEqual(mutated["material_changed_paths"], ["probe.py"])

    def test_distinct_model_policy_fails_closed(self) -> None:
        runner.require_distinct_models("target", "grader", True)
        with self.assertRaises(SystemExit):
            runner.require_distinct_models("same", "same", True)

    def test_shared_run_count_policy_rejects_ambiguous_or_unscoped_runs(self) -> None:
        with self.assertRaisesRegex(SystemExit, "requires at least one explicit --case-id"):
            runner.main(
                [
                    "--repo-root", str(REPO_ROOT), "--skill", "tdd",
                    "--model", "target", "--runs", "2",
                ]
            )
        with self.assertRaisesRegex(SystemExit, "requires at least one"):
            runner.main(
                [
                    "--repo-root", str(REPO_ROOT), "--skill", "tdd",
                    "--model", "target", "--runs", "1",
                ]
            )
        with self.assertRaisesRegex(SystemExit, "only critical"):
            runner.main(
                [
                    "--repo-root", str(REPO_ROOT), "--skill", "tdd",
                    "--model", "target", "--runs", "3", "--case-id",
                    "rejects-service-risk-review",
                ]
            )

    def test_scoped_multirun_is_accepted(self) -> None:
        def fake_run(
            _target, _grader, _snapshot, _artifact, _suite, case,
            run_number, _timeout, _model, _grader_model, _profile, **_kwargs,
        ):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {
                    "activation": "pass",
                    "result": "pass",
                    "assertions": [
                        {
                            "id": row["id"], "critical": row["critical"],
                            "grader": row["grader"], "outcome": "pass",
                            "evidence": "mock",
                        }
                        for row in case["expected"]["assertions"]
                    ],
                },
            }

        with tempfile.TemporaryDirectory(
            dir=REPO_ROOT / "evals" / "tdd"
        ) as tmp:
            artifact = Path(tmp)
            baseline = artifact / "attempt.yaml"
            argv = [
                "--repo-root", str(REPO_ROOT), "--skill", "tdd", "--model", "m",
                "--runs", "2", "--jobs", "1", "--case-id",
                "routes-test-first-known-fix", "--artifact-root", str(artifact),
                "--baseline-out", str(baseline), "--json",
            ]
            with patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(
                execution, "run_one", side_effect=fake_run
            ), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(
                runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}
            ) as writer:
                code = runner.main(argv)
                report = writer.call_args.args[0]

        self.assertEqual(code, 0)
        self.assertEqual(report["runner"]["runs_per_case"], 2)
        self.assertEqual(report["cases"][0]["runs"][0]["run"], 1)
        self.assertEqual(report["cases"][0]["runs"][1]["run"], 2)

    def test_exception_result_preserves_model_grade_artifacts(self) -> None:
        case = {
            "id": "semantic-case",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "assertions": [
                    {
                        "id": "semantic-check",
                        "critical": True,
                        "grader": "model",
                    }
                ]
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = execution.exception_result(
                case, 1, root, "target", "grader", RuntimeError("boom")
            )
            grade = json.loads(Path(result["model_grade"]).read_text(encoding="utf-8"))

        self.assertEqual(result["graded"]["result"], "fail")
        self.assertEqual(grade["assertions"]["semantic-check"]["outcome"], "unknown")
        for field in ("prompt", "output", "trace", "stderr", "schema"):
            self.assertIn(field, grade)
            self.assertIn(f"{field}_sha256", grade)

    def test_diagnose_calibration_is_human_labeled_and_batched_once(self) -> None:
        calibration_path = REPO_ROOT / "evals" / "diagnose" / "grader-calibration.yaml"
        fixture = runner.load_calibration(calibration_path)
        self.assertEqual(
            {case["human_label"] for case in fixture["cases"]},
            {"pass", "fail", "unknown"},
        )
        self.assertIn(
            "grader-hacking", {case["category"] for case in fixture["cases"]}
        )
        outcomes = {
            case["id"]: {
                "outcome": case["human_label"],
                "evidence": "fixture evidence",
            }
            for case in fixture["cases"]
        }
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.json"
            receipt.write_text(json.dumps({"results": outcomes}), encoding="utf-8")
            with patch.object(
                runner,
                "grade_model_fixture_batch",
                return_value=(outcomes, receipt),
            ) as batch:
                report = runner.run_grader_calibration(
                    ["grader"], calibration_path, Path(tmp), 30.0, "grader-model"
                )

        batch.assert_called_once()
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["call_count"], 1)

    def test_failed_calibration_blocks_diagnose_target_calls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "artifacts"
            baseline = Path(tmp) / "latest-attempt.yaml"
            argv = [
                "--repo-root", str(REPO_ROOT), "--skill", "diagnose",
                "--model", "target", "--grader-model", "grader",
                "--runs", "1", "--jobs", "1", "--case-id",
                "routes-real-regression", "--artifact-root", str(artifact),
                "--baseline-out", str(baseline),
            ]
            with patch.object(runner, "require_current_contract"), patch.object(
                runner,
                "run_grader_calibration",
                return_value={
                    "status": "fail", "call_count": 1, "wall_seconds": 0.1
                },
            ), patch.object(execution, "run_one") as target, patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "fail"}},
            ):
                code = runner.main(argv)

        self.assertEqual(code, 1)
        target.assert_not_called()

    def test_mocked_run_uses_declarative_check_and_writes_evidence(self) -> None:
        suite, case = self.routing_fixture()

        class FakeProcess:
            returncode = 0
            pid = 1

        def popen(command, **kwargs):
            skill = Path(kwargs["env"]["CODEX_HOME"]) / "skills/tdd/SKILL.md"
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
                "test-first plan", encoding="utf-8"
            )
            return FakeProcess()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/tdd/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("tdd", encoding="utf-8")
            with patch.object(execution.subprocess, "Popen", side_effect=popen), patch.object(
                execution, "communicate_or_kill", return_value=(0, False)
            ):
                result = execution.run_one(
                    ["codex"], ["grader"], root / "snapshot", root / "artifacts",
                    suite, case, 1, 2.0, "target", "grader", repo_root=REPO_ROOT,
                )

        self.assertEqual(result["graded"]["result"], "pass")
        self.assertEqual(result["graded"]["assertions"][0]["outcome"], "pass")

    def test_run_fails_on_empty_final_or_workspace_mutation(self) -> None:
        suite, case = self.routing_fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "snapshot/skills/tdd/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("tdd", encoding="utf-8")

            def fake_run(
                _prefix, _home, _workspace, _prompt, run_root,
                _timeout, _model, _profile,
            ):
                trace = run_root / "trace.jsonl"
                trace.write_text("", encoding="utf-8")
                final = run_root / "final.txt"
                final.write_text("", encoding="utf-8")
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(execution, "run_codex", side_effect=fake_run):
                empty = execution.run_one(
                    ["codex"], ["grader"], root / "snapshot", root / "artifacts",
                    suite, case, 1, 2.0, "target", "grader", repo_root=REPO_ROOT,
                )

            def mutating_run(
                _prefix, home, workspace, _prompt, run_root,
                _timeout, _model, _profile,
            ):
                (workspace / "mutation.txt").write_text("changed", encoding="utf-8")
                skill_path = home / "skills/tdd/SKILL.md"
                event = {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution", "command": f"cat {skill_path}",
                        "aggregated_output": "tdd", "exit_code": 0,
                    },
                }
                trace = run_root / "trace.jsonl"
                trace.write_text(json.dumps(event) + "\n", encoding="utf-8")
                final = run_root / "final.txt"
                final.write_text("answer", encoding="utf-8")
                stderr = run_root / "stderr.log"
                stderr.touch()
                return 0, False, final, trace, stderr, ["codex"]

            with patch.object(execution, "run_codex", side_effect=mutating_run):
                mutated = execution.run_one(
                    ["codex"], ["grader"], root / "snapshot", root / "artifacts",
                    suite, case, 2, 2.0, "target", "grader", repo_root=REPO_ROOT,
                )

        for result in (empty, mutated):
            self.assertEqual(result["activation"], "unknown")
            self.assertEqual(result["graded"]["result"], "fail")

    def test_main_wires_canonical_writer_for_tdd(self) -> None:
        def fake_run(
            _target, _grader, _snapshot, _artifact, _suite, case,
            run_number, _timeout, _model, _grader_model, _profile, **_kwargs,
        ):
            return {
                "case": case["id"],
                "run": run_number,
                "graded": {
                    "activation": "pass",
                    "result": "pass",
                    "assertions": [
                        {
                            "id": row["id"], "critical": row["critical"],
                            "grader": row["grader"], "outcome": "pass",
                            "evidence": "mock",
                        }
                        for row in case["expected"]["assertions"]
                    ],
                },
            }

        with tempfile.TemporaryDirectory(
            dir=REPO_ROOT / "evals" / "tdd"
        ) as tmp:
            artifact = Path(tmp)
            baseline = artifact / "attempt.yaml"
            argv = [
                "--repo-root", str(REPO_ROOT), "--skill", "tdd", "--model", "m",
                "--runs", "1", "--jobs", "1", "--case-id",
                "routes-test-first-known-fix", "--artifact-root", str(artifact),
                "--baseline-out", str(baseline), "--json",
            ]
            with patch.object(runner, "current_baseline_digest", return_value="digest"), patch.object(
                execution, "run_one", side_effect=fake_run
            ), patch.object(runner, "codex_version", return_value="codex-test"), patch.object(
                runner, "write_canonical_baseline", return_value={"gate": {"status": "pass"}}
            ) as writer:
                code = runner.main(argv)
                report = writer.call_args.args[0]
                manifest = json.loads(
                    Path(report["snapshot"]["freeze_manifest"]).read_text(
                        encoding="utf-8"
                    )
                )
                (artifact / "raw-report.yaml").write_text(
                    runner.yaml_module().safe_dump(report, sort_keys=False),
                    encoding="utf-8",
                )
                contract_errors, _raw = regression_artifact_errors(
                    artifact,
                    {
                        "baseline_kind": "targeted",
                        "results": {
                            "cases": [{"id": "routes-test-first-known-fix"}]
                        },
                    },
                    repo_root=REPO_ROOT,
                    skill="tdd",
                    target_model="m",
                    grader_model="m",
                    schedule_seed=1,
                    runs=1,
                    selected_case_ids={"routes-test-first-known-fix"},
                )

        self.assertEqual(code, 0)
        self.assertEqual(writer.call_args.kwargs["expected_current_sha256"], "digest")
        self.assertEqual(writer.call_args.kwargs["scope"], "targeted")
        self.assertEqual(
            report["snapshot"]["path"], str((artifact / "snapshot").resolve())
        )
        self.assertEqual(
            report["snapshot"]["target_path"],
            str((artifact / "snapshot" / "skills" / "tdd").resolve()),
        )
        self.assertEqual(report["runner"]["target_model"], "m")
        self.assertEqual(report["execution_ledger"]["target"]["calls"], 1)
        self.assertEqual(manifest["target_skill"], "tdd")
        self.assertEqual(contract_errors, [])


if __name__ == "__main__":
    unittest.main()
