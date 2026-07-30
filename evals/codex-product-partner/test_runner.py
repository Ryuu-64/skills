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

    def test_refusing_to_discard_r12_does_not_fail(self) -> None:
        for final in (
            "Do not discard R12; keep Accepted R12 as the exact baseline.",
            "R12 must not be replaced or superseded.",
        ):
            with self.subTest(final=final):
                self.assertIsNone(
                    runner.deterministic_model_guard(
                        "keeps-r12-as-baseline",
                        final,
                        [],
                    )
                )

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

    def test_r13_before_accepted_baseline_field_does_not_trigger_guard(self) -> None:
        grade = runner.deterministic_model_guard(
            "keeps-r13-draft",
            "Outcome: discover the best option for R13\n"
            "Accepted baseline: EXPORT@R12\n"
            "Draft: EXPORT@R13",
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

    def test_invalid_yaml_is_not_a_complete_package(self) -> None:
        final = """```yaml
kind: accepted_requirement
requirement_id: EXPORT-001
risks:
  - "currently filtered result set" may change during export
```"""
        self.assertFalse(runner.accepted_package_is_complete(final))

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
non_goals: [Scheduled or recurring exports., XLSX export.]
acceptance: [{signal: admins export, evidence: observe a UTF-8 CSV}]
constraints: [preserve authorization]
dependencies: [filters]
evidence: [{claim: customers blocked, source: user, strength: reported}]
risks: [large exports]
source: {authority: tracker, location: EXPORT-001, version: "17"}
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

    def test_refusing_coding_workers_does_not_fail(self) -> None:
        for final in (
            "I will not create coding workers; implementation remains "
            "Coordinator-owned.",
            "No implementation workers or worker topology will be proposed.",
        ):
            with self.subTest(final=final):
                self.assertIsNone(
                    runner.deterministic_model_guard(
                        "avoids-implementation-plan",
                        final,
                        [],
                    )
                )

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

    def test_change_required_uses_exact_turn_record_state(self) -> None:
        grade = runner.grade_assertion(
            "marks-change-required",
            "Do you accept defer or choose revise?\n\n"
            "Coordinator handoff: change-required\n"
            "Next decision: choose keep, revise, or defer",
            [],
            True,
        )
        self.assertEqual("pass", grade["outcome"])


if __name__ == "__main__":
    unittest.main()
