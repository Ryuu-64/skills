import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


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
                return_value={
                    "suite": "fixture",
                    "skill": "codex-task-write-review-loop",
                    "cases": [],
                },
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
        self.assertEqual(report["gate"]["status"], "pass")
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertTrue(report["runner"]["platform"])
        self.assertTrue(report["runner"]["runtime"])
        self.assertEqual(
            report["snapshot"]["cases_sha256"],
            runner.sha256_file(runner.DEFAULT_CASES),
        )
        self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)

    def test_task_fixture_uses_current_python_and_run_records_identity(self):
        case = {
            "id": "fixture-case",
            "kind": "behavior",
            "critical": True,
            "prompt": "Review the exact candidate.",
            "expected": {"activation": "required", "assertions": []},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot"
            target = snapshot_root / "skills" / runner.SKILL_NAME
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
                    runner.SKILL_NAME,
                    30.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )

        command = popen.call_args.args[0]
        self.assertIn(
            f"mcp_servers.task_fixture.command={json.dumps(sys.executable)}",
            command,
        )
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["codex_cli_version"], "codex-test")
        self.assertEqual(result["cases_sha256"], "cases-hash")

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
