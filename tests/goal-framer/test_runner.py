import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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
