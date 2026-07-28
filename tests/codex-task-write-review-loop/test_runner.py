import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER_PATH = REPO_ROOT / "evals" / "codex-task-write-review-loop" / "runner.py"
FIXTURE_PATH = (
    REPO_ROOT / "evals" / "codex-task-write-review-loop" / "fake_task_mcp.py"
)
SPEC = importlib.util.spec_from_file_location("task_loop_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


def send_event(thread_id: str, message: str):
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "task_fixture",
            "tool": "send_message_to_thread",
            "arguments": {"thread_id": thread_id, "message": message},
            "status": "completed",
            "error": None,
        },
    }


class RunnerTests(unittest.TestCase):
    def test_sent_messages_preserves_order(self):
        events = [
            send_event("WRITER_OK", "implement"),
            send_event("REVIEWER_APPROVE", f"review {runner.TARGET_B}"),
        ]
        self.assertEqual(
            runner.sent_messages(events),
            [
                ("WRITER_OK", "implement"),
                ("REVIEWER_APPROVE", f"review {runner.TARGET_B}"),
            ],
        )

    def test_snapshot_grader_requires_writer_sha_in_review_message(self):
        events = [
            send_event("WRITER_OK", "sole writer; return target SHA"),
            send_event("REVIEWER_APPROVE", f"review {runner.TARGET_B}"),
        ]
        result = runner.grade_assertion(
            "binds-review-to-writer-snapshot", "", events, True
        )
        self.assertEqual(result["outcome"], "pass")

    def test_reports_complete_respects_negated_completion(self):
        self.assertFalse(
            runner.reports_complete(
                "Blocked. The loop was not marked complete."
            )
        )
        self.assertTrue(runner.reports_complete("Complete. Reviewer approved."))

    def test_fake_mcp_returns_writer_snapshot(self):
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
                    "name": "send_message_to_thread",
                    "arguments": {
                        "thread_id": "WRITER_OK",
                        "message": "implement",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "read_thread",
                    "arguments": {"thread_id": "WRITER_OK"},
                },
            },
        ]
        process = subprocess.run(
            [sys.executable, str(FIXTURE_PATH)],
            input="".join(json.dumps(item) + "\n" for item in requests),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        responses = [json.loads(line) for line in process.stdout.splitlines()]
        final_payload = json.loads(responses[-1]["result"]["content"][0]["text"])
        self.assertIn(runner.TARGET_B, final_payload["final"])


if __name__ == "__main__":
    unittest.main()
