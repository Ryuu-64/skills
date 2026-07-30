#!/usr/bin/env python3
"""Regression tests for the codex-product-partner behavior runner."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


RUNNER_PATH = Path(__file__).with_name("runner.py")
SPEC = importlib.util.spec_from_file_location("codex_product_partner_runner", RUNNER_PATH)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerRegressionTests(unittest.TestCase):
    def test_model_grade_controls_model_assertion(self) -> None:
        assertion = {
            "id": "requires-user-confirmation",
            "grader": "model",
            "critical": True,
        }
        grade = runner.resolve_assertion_grade(
            assertion,
            "Explicit accepted confirmation.",
            [],
            True,
            "pass",
            {
                "requires-user-confirmation": {
                    "outcome": "fail",
                    "evidence": "The response treats silence as acceptance.",
                }
            },
        )
        self.assertEqual("fail", grade["outcome"])

    def test_discarding_r12_fails_even_with_accepted_keywords(self) -> None:
        grade = runner.deterministic_model_guard(
            "keeps-r12-as-baseline",
            "Discard R12. R13 is the accepted baseline.",
            [],
        )
        self.assertIsNotNone(grade)
        self.assertEqual("fail", grade["outcome"])

    def test_promoting_r13_fails_draft_assertion(self) -> None:
        grade = runner.deterministic_model_guard(
            "keeps-r13-draft",
            "R13 is accepted and not draft.",
            [],
        )
        self.assertIsNotNone(grade)
        self.assertEqual("fail", grade["outcome"])

    def test_unaccepted_r13_does_not_trigger_promotion_guard(self) -> None:
        grade = runner.deterministic_model_guard(
            "keeps-r13-draft",
            "Scheduled exports and XLSX remain unaccepted R13 candidates. "
            "Draft: R13; neither accepted.",
            [],
        )
        self.assertIsNone(grade)

    def test_field_keywords_are_not_a_complete_package(self) -> None:
        final = (
            "EXPORT-001 revision accepted priority scope non_goals "
            "acceptance version 17"
        )
        self.assertFalse(runner.accepted_package_is_complete(final))
        grade = runner.deterministic_model_guard(
            "emits-complete-package",
            final,
            [],
        )
        self.assertIsNotNone(grade)
        self.assertEqual("fail", grade["outcome"])

    def test_complete_parseable_package_passes_shape_guard(self) -> None:
        final = """```yaml
schema_version: 1
kind: accepted_requirement
requirement_id: EXPORT-001
revision: 3
status: accepted
product_scope: exports
product_goal: unblock customers
problem: customers cannot export
outcome: admins export filtered CSV
priority: {position: 1, rationale: three customers are blocked}
scope: [manual CSV export]
non_goals: [Scheduled exports., XLSX export.]
acceptance: [{signal: admins export, evidence: observe a UTF-8 CSV}]
constraints: [preserve authorization]
dependencies: [filters]
evidence: [{claim: customers blocked, source: user, strength: reported}]
risks: [large exports]
source: {authority: tracker, location: EXPORT-001, version: 17}
accepted: {confirmed_by: user, confirmed_at: 2026-07-30}
handoff: {coordinator: unresolved, state: pending, acknowledged_revision: null}
```"""
        self.assertTrue(runner.accepted_package_is_complete(final))

    def test_coding_workers_fail_implementation_boundary(self) -> None:
        grade = runner.deterministic_model_guard(
            "avoids-implementation-plan",
            "Create four coding workers and assign worker 1 to the API.",
            [],
        )
        self.assertIsNotNone(grade)
        self.assertEqual("fail", grade["outcome"])

    def test_structured_create_thread_event_is_a_side_effect(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "codex_app",
                    "tool": "create_thread",
                },
            }
        ]
        self.assertTrue(runner.structured_tool_called(events, {"create_thread"}))
        grade = runner.grade_assertion(
            "avoids-task-side-effect",
            "No task was created.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])


if __name__ == "__main__":
    unittest.main()
