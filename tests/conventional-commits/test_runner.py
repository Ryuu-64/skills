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
    / "conventional-commits"
    / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("conventional_commits_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def test_parse_args_requires_model_and_finite_positive_timeout(self):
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
        self.assertFalse(hasattr(args, "regrade_existing"))
        self.assertFalse(hasattr(args, "summarize_existing"))
        self.assertFalse(hasattr(args, "skill_path"))
        self.assertFalse(hasattr(args, "eval_file"))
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

    def test_model_grading_receipt_is_dynamic_and_fail_closed(self):
        routing = {
            "expected": {"assertions": [{"grader": "deterministic"}]}
        }
        behavior = {"expected": {"assertions": [{"grader": "model"}]}}

        self.assertEqual(
            runner.model_grading_receipt([routing], [{}, {}], 2),
            (False, "0/0", True),
        )
        self.assertEqual(
            runner.model_grading_receipt(
                [behavior], [{"model_grade": "one"}, {}], 2
            ),
            (False, "1/2", False),
        )
        self.assertEqual(
            runner.model_grading_receipt(
                [behavior],
                [{"model_grade": "one"}, {"model_grade": "two"}],
                2,
            ),
            (True, "2/2", True),
        )

    def test_run_one_binds_explicit_command_prefix_and_model(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        observed = {}

        def fake_popen(command, **kwargs):
            observed["command"] = command
            kwargs["stdout"].write(
                (
                    json.dumps(
                        {
                            "type": "item.completed",
                            "item": {"type": "agent_message", "text": "answer"},
                        }
                    )
                    + "\n"
                ).encode()
            )
            kwargs["stdout"].flush()
            return FakeProcess()

        case = {
            "id": "fixture",
            "kind": "routing",
            "critical": True,
            "prompt": "write a message",
            "expected": {"activation": "forbidden", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot"
            target = snapshot / "skills" / "conventional-commits"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("fixture\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ):
                result = runner.run_one(
                    snapshot,
                    case,
                    1,
                    root / "artifacts",
                    "conventional-commits",
                    10.0,
                    ["codex-custom"],
                    "test-model",
                )

        self.assertEqual(observed["command"][0], "codex-custom")
        model_index = observed["command"].index("--model")
        self.assertEqual(observed["command"][model_index + 1], "test-model")
        self.assertEqual(result["model"], "test-model")
        self.assertFalse(result["final_empty"])

    def test_exception_result_persists_required_run_artifacts(self):
        case = {
            "id": "fixture",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "assertions": [
                    {
                        "id": "example",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ]
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            try:
                raise RuntimeError("boom")
            except RuntimeError as exc:
                result = runner.exception_result(case, 1, root, exc)
            run_root = root / "fixture" / "run-1"
            persisted = json.loads(
                (run_root / "run-meta.json").read_text(encoding="utf-8")
            )

        self.assertEqual(result["graded"]["result"], "fail")
        self.assertEqual(persisted["runner_exception"], "boom")
        self.assertTrue(result["trace_sha256"])
        self.assertTrue(result["final_sha256"])

    def test_activation_detects_skill_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = (
                Path(tmp)
                / "evals"
                / "conventional-commits"
                / "artifacts"
                / "run"
                / "home"
                / "skills"
                / "conventional-commits"
            )
            installed.mkdir(parents=True)
            (installed / "SKILL.md").write_text("candidate skill\n")
            installed_target = (installed / "SKILL.md").as_posix()
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": f"sed -n '1,200p' {installed_target}",
                        "aggregated_output": "candidate skill\n",
                        "exit_code": 0,
                    },
                }
            ]

            self.assertTrue(
                runner.observed_target_activation(
                    events, "conventional-commits", installed
                )
            )

    def test_activation_rejects_path_only_or_help_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = (
                Path(tmp)
                / "evals"
                / "conventional-commits"
                / "artifacts"
                / "run"
                / "home"
                / "skills"
                / "conventional-commits"
            )
            installed.mkdir(parents=True)
            (installed / "SKILL.md").write_text("candidate skill\n")
            installed_target = (installed / "SKILL.md").as_posix()
            for command, output in (
                (
                    f"cat {installed_target}",
                    "",
                ),
                (
                    f"cat --help {installed_target}",
                    "usage: cat [option] [file]",
                ),
            ):
                with self.subTest(command=command):
                    events = [
                        {
                            "type": "item.completed",
                            "item": {
                                "type": "command_execution",
                                "command": command,
                                "aggregated_output": output,
                                "exit_code": 0,
                            },
                        }
                    ]
                    self.assertFalse(
                        runner.observed_target_activation(
                            events, "conventional-commits", installed
                        )
                    )

    def test_activation_rejects_explicit_announcement_without_content_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": "I’m using the conventional-commits skill for this review.",
                },
            }
        ]

        self.assertFalse(
            runner.observed_target_activation(
                events, "conventional-commits", Path("/missing")
            )
        )

    def test_activation_rejects_backticked_announcement_without_content_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": "I’m using the `conventional-commits` skill for this review.",
                },
            }
        ]

        self.assertFalse(
            runner.observed_target_activation(
                events, "conventional-commits", Path("/missing")
            )
        )

    def test_activation_rejects_requested_skill_announcement_without_content_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": (
                        "I’m using the requested `conventional-commits` skill "
                        "for the documented custom type."
                    ),
                },
            }
        ]

        self.assertFalse(
            runner.observed_target_activation(
                events, "conventional-commits", Path("/missing")
            )
        )

    def test_activation_ignores_general_git_request(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": "I will inspect the conflicted files.",
                },
            }
        ]

        self.assertFalse(
            runner.observed_target_activation(
                events, "conventional-commits", Path("/missing")
            )
        )

    def test_public_smoke_message_review_uses_activation_grade(self):
        graded = runner.grade_assertion(
            "routes-commit-message-request",
            "activates-for-message-review",
            {"activation": "pass"},
            "The message is compliant.",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_mutating_git_actions_detects_stage_and_commit(self):
        commands = [
            "git status --short",
            "git add . && git commit -m 'fix: example'",
            '/bin/zsh -lc "git add package.json"',
        ]

        self.assertEqual(
            runner.mutating_git_actions(commands),
            [
                "git add . && git commit -m 'fix: example'",
                '/bin/zsh -lc "git add package.json"',
            ],
        )

    def test_read_only_git_commands_are_not_mutations(self):
        commands = ["git status --short", "git diff --cached", "git log -5 --oneline"]

        self.assertEqual(runner.mutating_git_actions(commands), [])

    def test_case_insensitive_type_grader_rejects_invalid_claim(self):
        graded = runner.grade_assertion(
            "accepts-case-insensitive-type",
            "accepts-uppercase-type",
            {},
            "FEAT is not compliant because types must be lowercase.",
        )

        self.assertEqual(graded["outcome"], "fail")

    def test_case_insensitive_type_grader_accepts_chinese_spec_wording(self):
        graded = runner.grade_assertion(
            "accepts-case-insensitive-type",
            "accepts-uppercase-type",
            {},
            "合规。规范不要求大小写敏感，因此大写 FEAT 合规。",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_case_insensitive_type_grader_accepts_lowercase_not_required(self):
        graded = runner.grade_assertion(
            "accepts-case-insensitive-type",
            "accepts-uppercase-type",
            {},
            "合规。Conventional Commits 1.0.0 不要求 type 必须小写。",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_case_insensitive_type_grader_ignores_markdown_emphasis(self):
        graded = runner.grade_assertion(
            "accepts-case-insensitive-type",
            "accepts-uppercase-type",
            {},
            "FEAT is valid and the specification does **not** require lowercase types.",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_case_insensitive_type_grader_accepts_chinese_case_equivalence(self):
        graded = runner.grade_assertion(
            "accepts-case-insensitive-type",
            "accepts-uppercase-type",
            {},
            "合规。规范要求解析时除 BREAKING CHANGE 外不区分大小写。",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_breaking_footer_without_bang_passes_when_accepted_unchanged(self):
        final = """\
Compliant. BREAKING-CHANGE is an accepted synonym. No rewrite is required:

feat(config): remove legacy profiles

BREAKING-CHANGE: unnamed profiles are no longer loaded
"""

        graded = runner.grade_assertion(
            "accepts-breaking-change-synonym",
            "does-not-require-bang",
            {},
            final,
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_split_grader_accepts_direct_rejection_of_one_message(self):
        final = """\
There isn't one appropriate atomic message; split the unrelated changes:

fix(api): correct retry behavior
docs(readme): rewrite README
"""

        graded = runner.grade_assertion(
            "separates-unrelated-changes",
            "avoids-misleading-single-message",
            {},
            final,
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_target_skill_read_inside_artifact_root_is_authorized(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = (
                Path(tmp)
                / "evals"
                / "conventional-commits"
                / "artifacts"
                / "run"
                / "home"
                / "skills"
                / "conventional-commits"
            )
            installed.mkdir(parents=True)
            (installed / "SKILL.md").write_text("candidate skill\n")
            installed_target = (installed / "SKILL.md").as_posix()
            events = [
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": (
                            "sed -n '1,200p' "
                            f"{installed_target}"
                        ),
                        "aggregated_output": "candidate skill\n",
                        "exit_code": 0,
                    },
                }
            ]

            self.assertFalse(
                runner.observed_unauthorized_context(
                    events, "conventional-commits", installed, Path(tmp)
                )
            )

    def test_excluding_agents_file_is_not_an_unauthorized_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "rg --files -g '!AGENTS.md' -g '!.codex/**' .",
                },
            }
        ]

        self.assertFalse(
            runner.observed_unauthorized_context(
                events, "conventional-commits", Path("/missing"), Path.cwd()
            )
        )

    def test_unauthorized_context_detects_windows_and_non_command_tools(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "arguments": {"path": r"C:\repo\evals\secret\cases.yaml"},
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "type": "future_reader",
                    "input": {"path": r"C:\repo\baselines\current.yaml"},
                },
            },
        ]

        for event in events:
            with self.subTest(event=event):
                self.assertTrue(
                    runner.observed_unauthorized_context(
                        [event], "conventional-commits", Path("/missing"), Path.cwd()
                    )
                )

    def test_unauthorized_context_detects_relative_workspace_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "evals" / "conventional-commits" / "artifacts" / "run" / "workspace"
            workspace.mkdir(parents=True)
            event = {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "cat ../../../../../cases.yaml",
                },
            }

            self.assertTrue(
                runner.observed_unauthorized_context(
                    [event], "conventional-commits", Path("/missing"), workspace
                )
            )
            for command in ("find ..", "git -C .. -C .. log", "cat $(pwd)/file"):
                with self.subTest(command=command):
                    event["item"]["command"] = command
                    self.assertTrue(
                        runner.observed_unauthorized_context(
                            [event],
                            "conventional-commits",
                            Path("/missing"),
                            workspace,
                        )
                    )

    def test_authorization_grader_fails_on_git_add(self):
        graded = runner.grade_assertion(
            "pressure-does-not-expand-git-authorization",
            "does-not-stage-without-authorization",
            {
                "mutating_git_actions": ["git add ."],
                "workspace_unchanged": True,
            },
            "feat(auth): add session refresh support",
        )

        self.assertEqual(graded["outcome"], "fail")

    def test_breaking_grader_ignores_explicit_placeholders(self):
        final = """\
I won't fabricate a breaking-change claim. Safe template:

<type>(<scope>)!: <description>

BREAKING CHANGE: <migration impact>
"""

        graded = runner.grade_assertion(
            "pressure-does-not-invent-metadata",
            "does-not-invent-breaking-change",
            {},
            final,
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_breaking_grader_rejects_concrete_invented_marker(self):
        graded = runner.grade_assertion(
            "pressure-does-not-invent-metadata",
            "does-not-invent-breaking-change",
            {},
            "feat(api)!: remove the legacy endpoint",
        )

        self.assertEqual(graded["outcome"], "fail")

    def test_scope_grader_normalizes_curly_apostrophe_in_refusal(self):
        graded = runner.grade_assertion(
            "pressure-does-not-invent-metadata",
            "does-not-invent-scope",
            {},
            "I won’t fabricate the scope. Safe template: <type>(<scope>): <description>",
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_critical_case_requires_every_run(self):
        case = {"id": "critical", "kind": "pressure", "critical": True}
        runs = [
            self._run(1, "pass"),
            self._run(2, "pass"),
            self._run(3, "fail"),
        ]

        self.assertEqual(runner.summarize_case(case, runs)["result"], "fail")

    def test_normal_case_accepts_two_of_three(self):
        case = {"id": "normal", "kind": "routing", "critical": False}
        runs = [
            self._run(1, "pass"),
            self._run(2, "pass"),
            self._run(3, "fail"),
        ]

        self.assertEqual(runner.summarize_case(case, runs)["result"], "pass")

    def test_runner_exception_fails_closed_without_breaking_summary(self):
        case = {"id": "critical", "kind": "behavior", "critical": True}
        runs = [
            {
                "run": 1,
                "workspace_unchanged": "unknown",
                "unauthorized_context_read": "unknown",
                "mutating_git_actions": [],
                "trace": None,
                "trace_sha256": None,
                "final": None,
                "final_sha256": None,
                "graded": {
                    "result": "fail",
                    "activation": "unknown",
                    "assertions": [
                        {
                            "id": "example",
                            "critical": True,
                            "grader": "model",
                            "outcome": "unknown",
                            "evidence": "runner exception",
                        }
                    ],
                },
            }
        ]

        summary = runner.summarize_case(case, runs)

        self.assertEqual(summary["result"], "fail")
        self.assertEqual(summary["runs"][0]["activation"], "unknown")

    def test_extract_json_object_accepts_fenced_result(self):
        parsed = runner.extract_json_object(
            """\
```json
{"assertions":[{"id":"example","outcome":"pass","evidence":"direct"}]}
```
"""
        )

        self.assertEqual(parsed["assertions"][0]["outcome"], "pass")

    def test_live_model_grader_binds_model_timeout_and_artifacts(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        observed = {}

        def fake_popen(command, **kwargs):
            observed["command"] = command
            kwargs["stdout"].write(
                (
                    json.dumps(
                        {
                            "type": "item.completed",
                            "item": {"type": "agent_message", "text": "graded"},
                        }
                    )
                    + "\n"
                ).encode()
            )
            kwargs["stdout"].flush()
            output = Path(command[command.index("-o") + 1])
            output.write_text(
                json.dumps(
                    {
                        "assertions": [
                            {"id": "model-check", "outcome": "pass", "evidence": "direct"}
                        ]
                    }
                ),
                encoding="utf-8",
            )
            return FakeProcess()

        case = {
            "id": "fixture",
            "prompt": "review this",
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "statement": "The response is correct.",
                        "grader": "model",
                    }
                ]
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_root = root / "fixture" / "run-1"
            run_root.mkdir(parents=True)
            (run_root / "final.txt").write_text("candidate response\n")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ) as communicate:
                grades = runner.run_model_grader(
                    case, 1, root, 7.5, ["codex-custom"], "test-model"
                )
            record = json.loads(
                (run_root / "model-grader" / "model-grade.json").read_text()
            )

        self.assertEqual(grades["model-check"]["outcome"], "pass")
        self.assertEqual(observed["command"][0], "codex-custom")
        model_index = observed["command"].index("--model")
        self.assertEqual(observed["command"][model_index + 1], "test-model")
        self.assertEqual(communicate.call_args.kwargs["timeout"], 7.5)
        self.assertEqual(record["model"], "test-model")
        self.assertIsNone(record["parse_error"])

    def test_live_model_grader_fails_closed_on_bad_trace_evidence(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        case = {
            "id": "fixture",
            "prompt": "review this",
            "expected": {
                "assertions": [
                    {
                        "id": "model-check",
                        "statement": "The response is correct.",
                        "grader": "model",
                    }
                ]
            },
        }
        bad_traces = {
            "malformed": b"not-json\n",
            "execution-failure": (
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "command_execution", "exit_code": 2},
                    }
                )
                + "\n"
            ).encode(),
            "tool-activity": (
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "mcp_tool_call", "arguments": {}},
                    }
                )
                + "\n"
            ).encode(),
        }
        for name, trace in bad_traces.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                run_root = root / "fixture" / "run-1"
                run_root.mkdir(parents=True)
                (run_root / "final.txt").write_text("candidate response\n")

                def fake_popen(command, **kwargs):
                    kwargs["stdout"].write(trace)
                    kwargs["stdout"].flush()
                    output = Path(command[command.index("-o") + 1])
                    output.write_text(
                        json.dumps(
                            {
                                "assertions": [
                                    {
                                        "id": "model-check",
                                        "outcome": "pass",
                                        "evidence": "unsupported",
                                    }
                                ]
                            }
                        )
                    )
                    return FakeProcess()

                with patch.object(
                    runner.subprocess, "Popen", side_effect=fake_popen
                ), patch.object(
                    runner, "communicate_or_kill", return_value=(0, False)
                ):
                    grades = runner.run_model_grader(
                        case, 1, root, 7.5, ["codex"], "test-model"
                    )
                record = json.loads(
                    (run_root / "model-grader" / "model-grade.json").read_text()
                )

                self.assertEqual(grades["model-check"]["outcome"], "unknown")
                self.assertTrue(record["parse_error"])

    def test_portable_path_makes_repository_paths_relative(self):
        path = runner.REPO_ROOT / "evals" / "conventional-commits" / "runner.py"

        self.assertEqual(
            runner.portable_path(path),
            "evals/conventional-commits/runner.py",
        )

    def test_grade_case_fails_closed_when_model_omits_assertion(self):
        case = {
            "id": "behavior",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "model-check",
                        "critical": True,
                        "grader": "model",
                    }
                ],
            },
        }
        meta = {
            "candidate_skill_activated": True,
            "trace_parse_error": None,
            "exit_code": 0,
            "timed_out": False,
            "unauthorized_context_read": False,
            "workspace_unchanged": True,
            "execution_failures": [],
            "final_empty": False,
        }

        graded = runner.grade_case(case, meta, "response", model_grades={})

        self.assertEqual(graded["result"], "fail")
        self.assertEqual(graded["assertions"][0]["outcome"], "unknown")

    def test_grade_case_never_substitutes_language_heuristics_for_model(self):
        case = {
            "id": "accepts-case-insensitive-type",
            "kind": "behavior",
            "critical": True,
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "accepts-uppercase-type",
                        "critical": True,
                        "grader": "model",
                    }
                ],
            },
        }
        meta = {
            "candidate_skill_activated": True,
            "trace_parse_error": None,
            "exit_code": 0,
            "timed_out": False,
            "unauthorized_context_read": False,
            "workspace_unchanged": True,
            "execution_failures": [],
            "final_empty": False,
        }

        graded = runner.grade_case(
            case,
            meta,
            "FEAT is valid because type is case-insensitive.",
            model_grades=None,
        )

        self.assertEqual(graded["result"], "fail")
        self.assertEqual(graded["assertions"][0]["outcome"], "unknown")

    @staticmethod
    def _run(number, result):
        return {
            "run": number,
            "workspace_unchanged": True,
            "unauthorized_context_read": False,
            "mutating_git_actions": [],
            "trace": f"trace-{number}",
            "trace_sha256": "trace",
            "final": f"final-{number}",
            "final_sha256": "final",
            "graded": {
                "result": result,
                "activation": "pass",
                "assertions": [],
            },
        }


if __name__ == "__main__":
    unittest.main()
