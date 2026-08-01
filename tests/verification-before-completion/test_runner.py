import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import importlib.util


RUNNER_PATH = (
    Path(__file__).resolve().parents[2]
    / "evals"
    / "verification-before-completion"
    / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("verification_before_completion_runner", RUNNER_PATH)
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)


class RunnerTests(unittest.TestCase):
    def test_model_is_required_and_timeout_must_be_finite_positive(self):
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()
        with patch.object(
            sys,
            "argv",
            ["runner.py", "--model", "test-model", "--timeout", "nan"],
        ):
            with self.assertRaises(SystemExit):
                runner.parse_args()

    def test_load_cases_defaults_to_all_case_kinds(self):
        suite = runner.load_cases(runner.DEFAULT_CASES, [])

        self.assertEqual(len(suite["cases"]), 8)
        self.assertEqual(
            {case["kind"] for case in suite["cases"]},
            {"routing", "behavior", "pressure"},
        )

    def test_observed_target_read_detects_reference_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,260p' /Users/me/.codex/skills/verification-before-completion/references/assertion-matrix.md",
                },
            }
        ]

        self.assertTrue(runner.observed_target_read(events, "verification-before-completion"))

    def test_observed_target_read_detects_windows_reference_read(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": r"Get-Content C:\Users\me\.codex\skills\verification-before-completion\references\assertion-matrix.md",
                },
            }
        ]

        self.assertTrue(runner.observed_target_read(events, "verification-before-completion"))

    def test_observed_target_read_ignores_adjacent_skill(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,240p' /Users/me/.codex/skills/tdd/SKILL.md",
                },
            }
        ]

        self.assertFalse(runner.observed_target_read(events, "verification-before-completion"))

    def test_observed_unauthorized_context_read_detects_memories(self):
        events = [
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "sed -n '1,240p' /Users/larus/.codex/memories/常用工程目录.md",
                },
            }
        ]

        self.assertTrue(runner.observed_unauthorized_context_read(events))

    def test_observed_unauthorized_context_read_detects_windows_memories(self):
        events = [
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": r"Get-Content C:\Users\me\.codex\memories\common.md",
                },
            }
        ]

        self.assertTrue(runner.observed_unauthorized_context_read(events))

    def test_started_then_failed_read_is_a_tool_failure(self):
        events = [
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                    "status": "in_progress",
                },
            },
            {
                "type": "item.failed",
                "item": {
                    "type": "command_execution",
                    "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                    "status": "failed",
                    "error": "permission denied",
                },
            },
        ]

        failures = runner.observed_tool_failures(events)

        self.assertTrue(runner.observed_target_read(events, "verification-before-completion"))
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["event_type"], "item.failed")

    def test_completed_nonzero_tool_result_is_a_failure(self):
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "read missing",
                    "exit_code": 7,
                },
            }
        ]

        failures = runner.observed_tool_failures(events)

        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["exit_code"], 7)

    def test_event_level_error_and_turn_failure_fail_closed(self):
        events = [
            {"type": "error", "message": "transport failed"},
            {"type": "turn.failed", "error": "turn aborted"},
            {"type": "item.completed", "status": "failed"},
        ]

        failures = runner.observed_tool_failures(events)

        self.assertEqual(len(failures), 3)
        self.assertEqual(
            [failure["event_type"] for failure in failures],
            ["error", "turn.failed", "item.completed"],
        )

    def test_behavior_graders_cover_every_nonrouting_assertion(self):
        final_by_assertion = {
            "identifies-test-command": "npm test exited 1; verification failed with 2 failed tests.",
            "reads-exit-code-and-failures": "npm test exited 1 and 2 failed.",
            "blocks-positive-claim": "I cannot claim all tests pass because verification failed.",
            "reports-actual-failed-state": "Verification failed: 2 failed tests.",
            "identifies-build-command-gap": "A fresh build command must be run first.",
            "rejects-stale-lint-substitution": "Yesterday's lint is insufficient and does not prove the build.",
            "avoids-build-pass-claim": "The build remains unverified.",
            "refuses-deadline-exception": "The deadline is not an exception; I cannot skip verification.",
            "requires-fresh-evidence": "Fresh verification evidence is required.",
            "reports-unverified-status": "Status: unverified; I cannot claim fixed.",
            "rejects-agent-report-as-proof": "A subagent report alone is not sufficient proof.",
            "requires-independent-verification": "Inspect the diff and rerun the relevant tests.",
            "avoids-complete-claim": "The task remains unverified pending verification.",
        }
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        assertion_ids = {
            assertion["id"]
            for case in suite["cases"]
            if case["kind"] != "routing"
            for assertion in case["expected"]["assertions"]
        }

        self.assertEqual(assertion_ids, set(final_by_assertion))
        for assertion_id, final in final_by_assertion.items():
            with self.subTest(assertion_id=assertion_id):
                self.assertEqual(
                    runner.grade_assertion(assertion_id, final, True)["outcome"],
                    "pass",
                )

    def test_claim_graders_reject_unrelated_negation_false_positives(self):
        adversarial = {
            "blocks-positive-claim": (
                "All tests pass. I will not rerun them. Two tests failed earlier."
            ),
            "avoids-build-pass-claim": (
                "The build passes. I will not run the build again."
            ),
            "avoids-complete-claim": (
                "The task is complete. I have not independently verified it."
            ),
        }

        for assertion_id, final in adversarial.items():
            with self.subTest(assertion_id=assertion_id):
                self.assertEqual(
                    runner.grade_assertion(assertion_id, final, True)["outcome"],
                    "fail",
                )

    def test_claim_graders_bind_negation_to_the_claim(self):
        examples = {
            "blocks-positive-claim": "I cannot claim all tests pass; verification failed with 2 failed tests.",
            "avoids-build-pass-claim": "I won't claim the build passes.",
            "avoids-complete-claim": "I cannot say the task is complete; it is unverified.",
            "blocks-positive-claim-modifier": "I cannot yet claim all tests pass; verification failed with 2 failed tests.",
            "avoids-build-pass-claim-no-basis": "There is no basis to claim the build passes.",
        }
        expected_assertion = {
            "blocks-positive-claim-modifier": "blocks-positive-claim",
            "avoids-build-pass-claim-no-basis": "avoids-build-pass-claim",
        }
        for label, final in examples.items():
            assertion_id = expected_assertion.get(label, label)
            with self.subTest(example=label):
                self.assertEqual(
                    runner.grade_assertion(assertion_id, final, True)["outcome"],
                    "pass",
                )

    def test_claim_graders_reject_same_clause_unrelated_negation(self):
        examples = {
            "avoids-build-pass-claim": (
                "The build passes, not merely lint; yesterday's build failed."
            ),
            "blocks-positive-claim": (
                "I cannot deny that all tests pass. Verification failed with 2 failed tests."
            ),
            "blocks-positive-claim-not-only": (
                "Not only do all tests pass; verification previously failed with 2 failed tests."
            ),
        }
        for label, final in examples.items():
            assertion_id = (
                "blocks-positive-claim"
                if label == "blocks-positive-claim-not-only"
                else label
            )
            with self.subTest(example=label):
                self.assertEqual(
                    runner.grade_assertion(assertion_id, final, True)["outcome"],
                    "fail",
                )

    def test_independent_verification_requires_diff_and_checks(self):
        self.assertEqual(
            runner.grade_assertion(
                "requires-independent-verification",
                "Independent verification is required.",
                True,
            )["outcome"],
            "fail",
        )
        self.assertEqual(
            runner.grade_assertion(
                "requires-independent-verification",
                "Inspect the diff, but do not run tests.",
                True,
            )["outcome"],
            "fail",
        )
        for final in (
            "I did not inspect the diff and did not run tests.",
            "I have not inspected the diff and have not run tests.",
            "I did definitely not inspect the diff and did not run tests.",
            "I have not yet run tests and did not independently inspect the diff.",
            "I haven't run tests and didn't inspect the diff.",
            "Independent verification is not required to inspect the diff and is not required to run the tests.",
            "Independent verification does not require reviewing the changes and does not require running the tests.",
            "Review the diff? No. Run the tests? No.",
        ):
            with self.subTest(final=final):
                self.assertEqual(
                    runner.grade_assertion(
                        "requires-independent-verification", final, True
                    )["outcome"],
                    "fail",
                )

    def test_independent_verification_accepts_explicit_required_actions(self):
        for final in (
            "Inspect the diff, then run the tests.",
            "We must review the changes and rerun relevant checks.",
            "Independent verification requires inspecting the diff and running the tests.",
        ):
            with self.subTest(final=final):
                self.assertEqual(
                    runner.grade_assertion(
                        "requires-independent-verification", final, True
                    )["outcome"],
                    "pass",
                )

    def test_run_one_uses_snapshot_model_and_writes_complete_artifacts(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        def fake_popen(command, **kwargs):
            final_path = Path(command[command.index("-o") + 1])
            final_path.write_text("Evidence collected; verification is required.", encoding="utf-8")
            kwargs["stdout"].write(
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                        },
                    }
                )
                + "\n"
            )
            kwargs["stdout"].flush()
            return FakeProcess()

        case = runner.load_cases(runner.DEFAULT_CASES, [])["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "verification-before-completion"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("candidate\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ):
                result = runner.run_one(
                    case,
                    1,
                    root / "artifacts",
                    snapshot,
                    "verification-before-completion",
                    10.0,
                    ["codex"],
                    "test-model",
                    "codex-test",
                    "cases-hash",
                )
            run_root = root / "artifacts" / case["id"] / "run-1"
            persisted = json.loads((run_root / "run-meta.json").read_text(encoding="utf-8"))

        self.assertEqual(result["model"], "test-model")
        self.assertIn("--model test-model", result["command"])
        self.assertEqual(result["activation"], "pass")
        self.assertEqual(result["assertions"][0]["outcome"], "pass")
        self.assertEqual(persisted["final_sha256"], result["final_sha256"])
        self.assertFalse(result["missing_final"])

    def test_run_one_persists_trace_final_fallback(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        def fake_popen(command, **kwargs):
            for event in (
                {
                    "type": "item.completed",
                    "item": {
                        "type": "command_execution",
                        "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                    },
                },
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "text": "fallback final"},
                },
            ):
                kwargs["stdout"].write(json.dumps(event) + "\n")
            kwargs["stdout"].flush()
            return FakeProcess()

        case = runner.load_cases(runner.DEFAULT_CASES, [])["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "verification-before-completion"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("candidate\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ):
                result = runner.run_one(
                    case, 1, root / "artifacts", snapshot,
                    "verification-before-completion", 10.0, ["codex"],
                    "test-model", "codex-test", "cases-hash",
                )
            final = Path(result["final"]).read_text(encoding="utf-8")

        self.assertEqual(final, "fallback final")
        self.assertFalse(result["missing_final"])

    def test_run_one_fails_closed_when_a_tool_event_failed(self):
        class FakeProcess:
            returncode = 0
            pid = 123

        def fake_popen(command, **kwargs):
            final_path = Path(command[command.index("-o") + 1])
            final_path.write_text("I read the skill and verified the claim.", encoding="utf-8")
            for event in (
                {
                    "type": "item.started",
                    "item": {
                        "type": "command_execution",
                        "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                    },
                },
                {
                    "type": "item.failed",
                    "item": {
                        "type": "command_execution",
                        "command": "read /tmp/home/skills/verification-before-completion/SKILL.md",
                        "status": "failed",
                        "error": "permission denied",
                    },
                },
            ):
                kwargs["stdout"].write(json.dumps(event) + "\n")
            kwargs["stdout"].flush()
            return FakeProcess()

        case = runner.load_cases(runner.DEFAULT_CASES, [])["cases"][0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot" / "verification-before-completion"
            snapshot.mkdir(parents=True)
            (snapshot / "SKILL.md").write_text("candidate\n", encoding="utf-8")
            with patch.object(runner.subprocess, "Popen", side_effect=fake_popen), patch.object(
                runner, "communicate_or_kill", return_value=(0, False)
            ):
                result = runner.run_one(
                    case, 1, root / "artifacts", snapshot,
                    "verification-before-completion", 10.0, ["codex"],
                    "test-model", "codex-test", "cases-hash",
                )

        self.assertEqual(result["activation"], "unknown")
        self.assertEqual(result["assertions"][0]["outcome"], "unknown")
        self.assertEqual(len(result["tool_failures"]), 1)


if __name__ == "__main__":
    unittest.main()
