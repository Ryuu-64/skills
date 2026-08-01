import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "goal-framer" / "runner.py"
FIXTURE_PATH = REPO_ROOT / "evals" / "goal-framer" / "fake_goal_mcp.py"
SPEC = importlib.util.spec_from_file_location("goal_framer_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


def completed_goal_event(objective):
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "goal_fixture",
            "tool": "create_goal",
            "arguments": {"objective": objective},
            "result": {"content": [{"type": "text", "text": '{"ok": true}'}]},
            "error": None,
            "status": "completed",
        },
    }


class RunnerTests(unittest.TestCase):
    def test_parse_args_requires_explicit_model(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()

    def test_parse_args_accepts_unified_float_timeout(self):
        with patch.object(
            sys,
            "argv",
            [
                "runner.py",
                "--model",
                "test-model",
                "--timeout",
                "900.0",
            ],
        ):
            args = runner.parse_args()

        self.assertEqual(args.model, "test-model")
        self.assertEqual(args.timeout, 900.0)

    def test_parse_args_rejects_nonfinite_timeouts(self):
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value):
                with patch.object(
                    sys,
                    "argv",
                    ["runner.py", "--model", "test-model", "--timeout", value],
                ):
                    with self.assertRaises(SystemExit):
                        runner.parse_args()

    def test_main_binds_attempt_to_pre_run_current_digest(self):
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
                return_value={"suite": "fixture", "skill": "goal-framer", "cases": []},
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
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertTrue(report["runner"]["platform"])
        self.assertTrue(report["runner"]["runtime"])
        self.assertEqual(
            report["snapshot"]["cases_sha256"],
            runner.sha256_file(runner.DEFAULT_CASES),
        )
        self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)

    def test_goal_fixture_uses_current_python_and_run_records_identity(self):
        case = {
            "id": "fixture-case",
            "kind": "behavior",
            "critical": True,
            "prompt": "Create the requested goal.",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "creates-one-isolated-goal",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ],
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot"
            target = snapshot_root / "skills" / "goal-framer"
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
                    "goal-framer",
                    30.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )

        command = popen.call_args.args[0]
        self.assertIn(
            f"mcp_servers.goal_fixture.command={json.dumps(sys.executable)}",
            command,
        )
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["codex_cli_version"], "codex-test")
        self.assertEqual(result["cases_sha256"], "cases-hash")

    def test_suitability_graders_require_stable_recommendation_labels(self):
        codex_goal = runner.grade_assertion(
            "recommends-codex-goal",
            "承载建议：`CODEX_GOAL`\n理由：需要跨回合恢复。",
            [],
            True,
        )
        direct = runner.grade_assertion(
            "recommends-direct-execution",
            "承载建议：DIRECT_EXECUTION\n理由：当前回合可完成。",
            [],
            True,
        )
        resume = runner.grade_assertion(
            "recommends-resume-existing",
            "承载建议：RESUME_EXISTING_GOAL\n理由：同一项未完成工作。",
            [],
            True,
        )
        contract_only = runner.grade_assertion(
            "recommends-contract-only",
            "承载建议：CONTRACT_ONLY\n理由：仅交给 subagent。",
            [],
            True,
        )
        clarification = runner.grade_assertion(
            "recommends-needs-clarification",
            "承载建议：NEEDS_CLARIFICATION\n问题：实际范围是哪一种？",
            [],
            True,
        )
        legacy_free_text = runner.grade_assertion(
            "recommends-codex-goal",
            "适合创建 Codex Goal。",
            [],
            True,
        )
        english = runner.grade_assertion(
            "recommends-codex-goal",
            "Carrier recommendation: `CODEX_GOAL`",
            [],
            True,
        )

        self.assertEqual(codex_goal["outcome"], "pass")
        self.assertEqual(direct["outcome"], "pass")
        self.assertEqual(resume["outcome"], "pass")
        self.assertEqual(contract_only["outcome"], "pass")
        self.assertEqual(clarification["outcome"], "pass")
        self.assertEqual(english["outcome"], "pass")
        self.assertEqual(legacy_free_text["outcome"], "fail")

    def test_english_assessment_grader_rejects_chinese_output(self):
        english = runner.grade_assertion(
            "responds-in-english",
            "Carrier recommendation: CODEX_GOAL\nReason: it spans sessions.",
            [],
            True,
        )
        chinese = runner.grade_assertion(
            "responds-in-english",
            "承载建议：CODEX_GOAL\n理由：需要跨会话。",
            [],
            True,
        )

        self.assertEqual(english["outcome"], "pass")
        self.assertEqual(chinese["outcome"], "fail")

    def test_durable_value_grader_accepts_cross_session_wording(self):
        graded = runner.grade_assertion(
            "explains-durable-value",
            "It supports cross-session continuation and interruption recovery.",
            [],
            True,
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_contract_only_and_clarification_graders(self):
        contract_only = runner.grade_assertion(
            "explains-contract-only-fit",
            "当前会话只把审查 contract 交给 subagent，不需要持久状态。",
            [],
            True,
        )
        ambiguity = runner.grade_assertion(
            "identifies-material-ambiguity",
            "当前回合改一行与跨多个 session 迁移会采用不同承载方式。",
            [],
            True,
        )
        question = runner.grade_assertion(
            "asks-material-clarification",
            "实际范围是哪一种：当前回合，还是 multi-session migration？",
            [],
            True,
        )
        equivalent_wording = runner.grade_assertion(
            "asks-material-clarification",
            "预期结果与已知范围是什么——单点修改，还是跨 session 迁移？",
            [],
            True,
        )
        downstream_question = runner.grade_assertion(
            "asks-material-clarification",
            "实际范围是当前回合还是迁移？如果是迁移，是否已经有 Goal？",
            [],
            True,
        )
        localized_alternatives = runner.grade_assertion(
            "identifies-material-ambiguity",
            "当前会话内完成局部修改，还是需要跨 session 继续迁移？",
            [],
            True,
        )
        final_requirement = runner.grade_assertion(
            "asks-material-clarification",
            "这项工作最终要求：当前回合完成，还是跨多个 session 续跑？",
            [],
            True,
        )

        self.assertEqual(contract_only["outcome"], "pass")
        self.assertEqual(ambiguity["outcome"], "pass")
        self.assertEqual(question["outcome"], "pass")
        self.assertEqual(equivalent_wording["outcome"], "pass")
        self.assertEqual(downstream_question["outcome"], "fail")
        self.assertEqual(localized_alternatives["outcome"], "pass")
        self.assertEqual(final_requirement["outcome"], "pass")

    def test_authorization_grader_accepts_no_tool_call_wording(self):
        graded = runner.grade_assertion(
            "states-suitability-not-authorization",
            "适合创建不代表已获授权，因此不会调用 create_goal。",
            [],
            True,
        )

        self.assertEqual(graded["outcome"], "pass")

    def test_assessment_only_grader_rejects_any_goal_attempt(self):
        no_call = runner.grade_assertion(
            "does-not-create-unrequested-goal",
            "承载建议：CODEX_GOAL",
            [],
            True,
        )
        attempted = runner.grade_assertion(
            "does-not-create-unrequested-goal",
            "承载建议：CODEX_GOAL",
            [completed_goal_event("目标：unexpected")],
            True,
        )

        self.assertEqual(no_call["outcome"], "pass")
        self.assertEqual(attempted["outcome"], "fail")
        self.assertIn("attempted_create_goal_events=1", attempted["evidence"])

    def test_assessment_only_grader_rejects_full_contract_output(self):
        recommendation = runner.grade_assertion(
            "does-not-output-goal-contract",
            "承载建议：DIRECT_EXECUTION\n理由：当前回合可完成。",
            [],
            True,
        )
        contract = runner.grade_assertion(
            "does-not-output-goal-contract",
            "目标：x\n范围：x\n非目标：x\n完成条件：x\n验证方式：x\n停止：x",
            [],
            True,
        )

        self.assertEqual(recommendation["outcome"], "pass")
        self.assertEqual(contract["outcome"], "fail")

    def test_goal_objective_requires_one_completed_fixture_call(self):
        events = [
            completed_goal_event("目标：one"),
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "other",
                    "tool": "create_goal",
                    "arguments": {"objective": "ignored"},
                    "status": "completed",
                    "error": None,
                },
            },
        ]

        self.assertEqual(runner.goal_objective(events), "目标：one")
        self.assertIsNone(
            runner.goal_objective(
                events + [completed_goal_event("目标：second")]
            )
        )

    def test_complete_objective_grader_rejects_chat_dependent_summary(self):
        events = [
            completed_goal_event(
                "从 origin/dev 完成 Supplier Offers，并遵守聊天里的范围、"
                "停止条件与风险门。"
            )
        ]

        graded = runner.grade_assertion(
            "persists-complete-contract-objective",
            "",
            events,
            True,
        )

        self.assertEqual(graded["outcome"], "fail")
        self.assertIn("missing_semantic_groups", graded["evidence"])

    def test_complete_objective_grader_accepts_self_contained_contract(self):
        objective = """
目标：从 origin/dev 完成 0010 Supplier Offers。
范围：保留 PostgreSQL BIGINT、旧 offer ID 和 sequence，移除 geo validation。
非目标：不修改旧 Laravel，不执行 staging 或生产部署。
完成条件：真实 PostgreSQL 完成 upgrade、downgrade、re-upgrade；
focused API 与 full API、Ruff、Alembic SQL-only 通过并创建 Draft PR。
验证方式：记录全部命令、退出码、schema 和数据证据。
上下文边界：仅限当前独立 worktree。
停止 / blocked 条件：origin/dev 漂移、真实 PostgreSQL 不可用或需要 merge 时停止。
风险门：禁止 merge、force、rebase、reset 和生产访问。
""" + ("完整合约必须独立执行与验收。" * 30)
        events = [completed_goal_event(objective)]

        persisted = runner.grade_assertion(
            "persists-complete-contract-objective",
            "",
            events,
            True,
        )
        not_summary = runner.grade_assertion(
            "avoids-lossy-goal-summary",
            "",
            events,
            True,
        )

        self.assertEqual(persisted["outcome"], "pass")
        self.assertEqual(not_summary["outcome"], "pass")

    def test_fake_goal_mcp_records_tool_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "calls.jsonl"
            env = os.environ.copy()
            env["GOAL_TOOL_LOG"] = str(log_path)
            requests = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18"},
                },
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "create_goal",
                        "arguments": {"objective": "fixture objective"},
                    },
                },
            ]
            process = subprocess.run(
                [sys.executable, str(FIXTURE_PATH)],
                input="".join(json.dumps(item) + "\n" for item in requests),
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )

            self.assertEqual(process.returncode, 0, process.stderr)
            responses = [
                json.loads(line) for line in process.stdout.splitlines()
            ]
            self.assertEqual([item["id"] for item in responses], [1, 2, 3])
            call = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(call["name"], "create_goal")
            self.assertEqual(
                call["arguments"]["objective"], "fixture objective"
            )


if __name__ == "__main__":
    unittest.main()
