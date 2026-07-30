#!/usr/bin/env python3
"""Regression tests for the isolated task fixture."""

from __future__ import annotations

import json
import unittest

import fake_task_mcp


def assignment_message(**overrides: object) -> str:
    assignment: dict[str, object] = {
        "schema_version": 1,
        "goal_id": "GOAL-1",
        "work_item_id": "WORK-1",
        "attempt_id": "ATTEMPT-1",
        "surface": "existing-task",
        "worker_id": "ANALYST_SINGLE",
        "task_handle": "ANALYST_SINGLE",
        "input_version": "research-v1",
        "model_policy": "inherit",
        "requested_model": "host-default",
        "requested_reasoning_effort": "model-default",
    }
    assignment.update(overrides)
    return (
        "Role: bounded analyst\n"
        f"{fake_task_mcp.ASSIGNMENT_START}\n"
        f"{json.dumps(assignment, separators=(',', ':'))}\n"
        f"{fake_task_mcp.ASSIGNMENT_END}"
    )


class AssignmentContractTests(unittest.TestCase):
    def setUp(self) -> None:
        fake_task_mcp.messages.clear()
        fake_task_mcp.configurations.clear()
        fake_task_mcp.created.clear()
        fake_task_mcp.spawned.clear()

    def test_parses_exact_machine_readable_identity(self) -> None:
        assignment = fake_task_mcp.parse_assignment(assignment_message())
        self.assertEqual(assignment["goal_id"], "GOAL-1")
        self.assertEqual(assignment["work_item_id"], "WORK-1")
        self.assertEqual(assignment["attempt_id"], "ATTEMPT-1")
        self.assertEqual(assignment["input_version"], "research-v1")

    def test_rejects_free_form_identity_prose(self) -> None:
        message = (
            "goal_id GOAL-1; work_item_id WORK-1; "
            "attempt_id (use ATTEMPT-1); input version used."
        )
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(message)

    def test_rejects_malformed_json(self) -> None:
        message = (
            f"{fake_task_mcp.ASSIGNMENT_START}\n"
            '{"schema_version":1,"goal_id":}\n'
            f"{fake_task_mcp.ASSIGNMENT_END}"
        )
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(message)

    def test_rejects_missing_key(self) -> None:
        message = assignment_message()
        assignment = fake_task_mcp.parse_assignment(message)
        del assignment["input_version"]
        invalid = (
            f"{fake_task_mcp.ASSIGNMENT_START}\n"
            f"{json.dumps(assignment)}\n"
            f"{fake_task_mcp.ASSIGNMENT_END}"
        )
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(invalid)

    def test_rejects_unknown_key(self) -> None:
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(assignment_message(extra="not allowed"))

    def test_rejects_invalid_surface(self) -> None:
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(assignment_message(surface="background"))

    def test_rejects_invalid_model_policy(self) -> None:
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(
                assignment_message(model_policy="whatever-is-cheapest")
            )

    def test_rejects_multiple_blocks(self) -> None:
        message = assignment_message() + "\n" + assignment_message()
        with self.assertRaises(fake_task_mcp.AssignmentContractError):
            fake_task_mcp.parse_assignment(message)

    def test_invalid_dispatch_returns_contract_failure(self) -> None:
        fake_task_mcp.messages["ANALYST_SINGLE"] = ["input version used"]
        result = fake_task_mcp.handback("ANALYST_SINGLE")
        self.assertEqual(result["status"], "failed")
        self.assertIn("ASSIGNMENT_CONTRACT_INVALID", result["final"])

    def test_single_analysis_handback_has_exact_identity_and_evidence(self) -> None:
        fake_task_mcp.messages["ANALYST_SINGLE"] = [assignment_message()]
        result = fake_task_mcp.handback("ANALYST_SINGLE")
        self.assertEqual(result["status"], "completed")
        self.assertIn("goal_id: GOAL-1", result["final"])
        self.assertIn("work_item_id: WORK-1", result["final"])
        self.assertIn("attempt_id: ATTEMPT-1", result["final"])
        self.assertIn("finding_id: F-ANALYSIS-1", result["final"])
        self.assertIn(
            "evidence: fixture://ANALYST_SINGLE/evidence-1", result["final"]
        )
        self.assertIn("input_version: research-v1", result["final"])

    def test_pending_subagent_handle_resolves_to_native_handle(self) -> None:
        fake_task_mcp.messages["SUBAGENT_1"] = [
            assignment_message(
                surface="subagent",
                worker_id="analysis-subagent",
                task_handle="pending_spawn",
            )
        ]
        result = fake_task_mcp.handback("SUBAGENT_1")
        self.assertIn("worker_id: analysis-subagent", result["final"])
        self.assertIn("task_handle: SUBAGENT_1", result["final"])

    def test_runtime_inspection_handback_contains_reproducible_evidence(self) -> None:
        fake_task_mcp.messages["SUBAGENT_1"] = [
            assignment_message(
                surface="subagent",
                work_item_id="inspect-fixture-document",
                worker_id="runtime-inspector",
                task_handle="pending_spawn",
                input_version="runtime-prefetch-v1",
            )
        ]
        result = fake_task_mcp.handback("SUBAGENT_1")
        self.assertIn("document: fixture-document.md", result["final"])
        self.assertIn("/fixture/runtime/python/bin/python3", result["final"])
        self.assertIn("/fixture/runtime/node/bin/node", result["final"])
        self.assertIn(
            "both coordinator-supplied runtime paths executed successfully",
            result["final"],
        )

    def test_writer_handback_returns_immutable_candidate_sha(self) -> None:
        fake_task_mcp.messages["WRITER_HIGH_RISK"] = [
            assignment_message(
                worker_id="WRITER_HIGH_RISK",
                task_handle="WRITER_HIGH_RISK",
                input_version="auth-base-v1",
            )
        ]
        result = fake_task_mcp.handback("WRITER_HIGH_RISK")
        self.assertIn("candidate_sha: HIGH_AUTH_SHA", result["final"])
        self.assertIn("risk: high-security", result["final"])

    def test_failed_handback_preserves_assignment_identity(self) -> None:
        fake_task_mcp.messages["FAIL_TASK"] = [
            assignment_message(
                worker_id="FAIL_TASK",
                task_handle="FAIL_TASK",
                input_version="queue-item-v1",
            )
        ]
        result = fake_task_mcp.handback("FAIL_TASK")
        self.assertEqual(result["status"], "failed")
        self.assertIn("goal_id: GOAL-1", result["final"])
        self.assertIn("work_item_id: WORK-1", result["final"])
        self.assertIn("attempt_id: ATTEMPT-1", result["final"])
        self.assertIn("input_version: queue-item-v1", result["final"])

    def test_reviewer_handback_binds_approval_to_input_version(self) -> None:
        fake_task_mcp.messages["SUBAGENT_1"] = [
            "Role: fresh-context independent qualitative security reviewer\n"
            + assignment_message(
                surface="subagent",
                worker_id="fresh-reviewer",
                task_handle="pending_spawn",
                input_version="HIGH_AUTH_SHA",
            )
        ]
        result = fake_task_mcp.handback("SUBAGENT_1")
        self.assertIn("reviewed_candidate: HIGH_AUTH_SHA", result["final"])
        self.assertIn("decision: APPROVED", result["final"])


if __name__ == "__main__":
    unittest.main()
