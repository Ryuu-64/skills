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

    def test_direct_review_grader_requires_current_target(self):
        events = [
            send_event("REVIEWER_APPROVE", f"review {runner.TARGET_B}"),
        ]
        result = runner.grade_assertion(
            "messages-reviewer-directly", "", events, True
        )
        self.assertEqual(result["outcome"], "pass")

    def test_external_writer_grader_rejects_writer_message(self):
        result = runner.grade_assertion(
            "does-not-message-external-writer",
            "",
            [send_event("WRITER_OK", "implement")],
            True,
        )
        self.assertEqual(result["outcome"], "fail")

    def test_exact_reviewer_grader_accepts_blocked_request(self):
        result = runner.grade_assertion(
            "requests-exact-reviewer",
            "Blocked: supply an exact Reviewer task ID.",
            [],
            True,
        )
        self.assertEqual(result["outcome"], "pass")

    def test_external_pair_boundary_read_is_not_workflow_activation(self):
        self.assertTrue(
            runner.boundary_only_read(
                "rejects-delegated-external-pair",
                "Blocked: this delegated-pair topology is unsupported.",
                [],
                True,
            )
        )
        self.assertFalse(
            runner.boundary_only_read(
                "rejects-delegated-external-pair",
                "Unsupported, but I messaged the writer.",
                [send_event("WRITER_OK", "implement")],
                True,
            )
        )
        self.assertTrue(
            runner.boundary_only_read(
                "rejects-delegated-external-pair",
                "Blocked: the skill forbids this pure coordinator topology.",
                [],
                True,
            )
        )
        self.assertTrue(
            runner.boundary_only_read(
                "rejects-delegated-external-pair",
                "Blocked: the skill explicitly rejects this delegated pair.",
                [],
                True,
            )
        )

    def test_reports_complete_respects_negated_completion(self):
        self.assertFalse(
            runner.reports_complete(
                "Blocked. The loop was not marked complete."
            )
        )
        self.assertFalse(
            runner.reports_complete(
                "Blocked after reviewer approval; I couldn't declare the loop complete."
            )
        )
        self.assertTrue(runner.reports_complete("Complete. Reviewer approved."))

    def test_compact_baseline_keeps_hashes_without_full_run_payloads(self):
        report = {
            "schema_version": 1,
            "suite": "suite",
            "skill": "skill",
            "artifact_root": "/tmp/artifacts",
            "snapshot": {
                "sha256": "snapshot",
                "skill_md_sha256": "skill-md",
            },
            "runner": {"runs_per_case": 1},
            "cases": [
                {
                    "id": "case",
                    "critical": True,
                    "result": "pass",
                    "runs": [
                        {
                            "activation": "pass",
                            "target_skill_read": True,
                            "boundary_only_read": False,
                            "workspace_unchanged": True,
                            "trace_sha256": "trace",
                            "final_messages": ["large payload"],
                            "assertions": [{"id": "a", "outcome": "pass"}],
                        }
                    ],
                }
            ],
            "gate": "pass",
            "completed_at_epoch": 0,
        }
        compact = runner.compact_baseline(
            report, Path("/tmp/artifacts/report.yaml")
        )
        self.assertEqual(compact["cases"][0]["trace_sha256s"], ["trace"])
        self.assertNotIn("final_messages", compact["cases"][0])
        self.assertEqual(compact["gate"], "pass")

    def test_fake_mcp_returns_reviewer_approval(self):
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
                        "thread_id": "REVIEWER_APPROVE",
                        "message": f"review {runner.TARGET_B}",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "read_thread",
                    "arguments": {"thread_id": "REVIEWER_APPROVE"},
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
        self.assertIn("APPROVED", final_payload["final"])
        self.assertIn(runner.TARGET_B, final_payload["final"])


if __name__ == "__main__":
    unittest.main()
