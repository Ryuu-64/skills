#!/usr/bin/env python3
"""Regression tests for the product-partner behavior runner."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


RUNNER_PATH = (
    Path(__file__).resolve().parents[2]
    / "evals"
    / "product-partner"
    / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("product_partner_runner", RUNNER_PATH)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class RunnerRegressionTests(unittest.TestCase):
    def test_parse_args_requires_explicit_model(self) -> None:
        with patch.object(sys, "argv", ["runner.py"]):
            with self.assertRaises(SystemExit):
                runner.parse_args()

    def test_parse_args_accepts_unified_float_timeouts(self) -> None:
        with patch.object(
            sys,
            "argv",
            [
                "runner.py",
                "--model",
                "test-model",
                "--grader-model",
                "grader-model",
                "--timeout",
                "900.0",
            ],
        ):
            args = runner.parse_args()

        self.assertEqual(args.model, "test-model")
        self.assertEqual(args.grader_model, "grader-model")
        self.assertEqual(args.timeout, 900.0)

    def test_parse_args_rejects_nonfinite_timeouts(self) -> None:
        for value in ("nan", "inf", "-inf", "0", "-1"):
            with self.subTest(value=value):
                with patch.object(
                    sys,
                    "argv",
                    [
                        "runner.py", "--model", "test-model",
                        "--grader-model", "grader-model", "--timeout", value,
                    ],
                ):
                    with self.assertRaises(SystemExit):
                        runner.parse_args()

    def test_full_gate_requires_three_runs(self) -> None:
        with patch.object(
            sys,
            "argv",
            [
                "runner.py", "--model", "target", "--grader-model", "grader",
                "--runs", "2",
            ],
        ):
            with self.assertRaisesRegex(SystemExit, "requires exactly --runs 3"):
                runner.main()

    def test_runner_rejects_target_model_as_its_own_grader(self) -> None:
        with patch.object(
            sys,
            "argv",
            [
                "runner.py", "--model", "same-model", "--grader-model",
                "same-model",
            ],
        ):
            with self.assertRaisesRegex(SystemExit, "must identify distinct models"):
                runner.main()

    def test_grader_calibration_uses_product_owned_human_labels(self) -> None:
        fixture = runner.yaml_module().safe_load(
            runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")
        )
        expected = {row["id"]: row["human_label"] for row in fixture["cases"]}

        def fake_grade(case, _final, run_root, *_args):
            assertion_id = case["expected"]["assertions"][0]["id"]
            label = expected[case["id"]]
            return (
                {assertion_id: {"outcome": label, "evidence": "human control"}},
                {"model": "grader", "run_root": str(run_root)},
            )

        with tempfile.TemporaryDirectory() as directory, patch.object(
            runner, "run_model_grader", side_effect=fake_grade
        ) as model_grader:
            calibration = runner.run_grader_calibration(
                Path(directory), 30.0, ["codex"], "grader"
            )

        self.assertEqual("pass", calibration["status"])
        self.assertEqual(len(expected), calibration["calls"])
        self.assertEqual(
            {"pass", "fail", "unknown"},
            {row["observed"] for row in calibration["results"]},
        )
        self.assertEqual(runner.sha256_file(runner.DEFAULT_CALIBRATION), calibration["fixture_sha256"])
        self.assertEqual(len(expected), model_grader.call_count)

    def test_grader_calibration_blocks_one_mislabeled_control(self) -> None:
        fixture = runner.yaml_module().safe_load(
            runner.DEFAULT_CALIBRATION.read_text(encoding="utf-8")
        )
        expected = {row["id"]: row["human_label"] for row in fixture["cases"]}
        first = fixture["cases"][0]["id"]

        def fake_grade(case, _final, _run_root, *_args):
            assertion_id = case["expected"]["assertions"][0]["id"]
            label = "unknown" if case["id"] == first else expected[case["id"]]
            return {assertion_id: {"outcome": label, "evidence": "control"}}, {}

        with tempfile.TemporaryDirectory() as directory, patch.object(
            runner, "run_model_grader", side_effect=fake_grade
        ):
            calibration = runner.run_grader_calibration(
                Path(directory), 30.0, ["codex"], "grader"
            )

        self.assertEqual("fail", calibration["status"])
        self.assertEqual({first: "unknown"}, calibration["mismatches"])

    def test_regrade_requires_explicit_artifact_root(self) -> None:
        with patch.object(
            sys,
            "argv",
            [
                "runner.py", "--model", "test-model", "--grader-model",
                "grader-model", "--regrade-existing",
            ],
        ):
            with self.assertRaisesRegex(
                SystemExit,
                "--regrade-existing requires --artifact-root",
            ):
                runner.main()

    def test_retained_regrade_blocks_failed_calibration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact_root = Path(directory)
            snapshot = artifact_root / "snapshot" / "skills" / runner.SKILL_NAME
            snapshot.mkdir(parents=True)
            skill_path = snapshot / "SKILL.md"
            skill_path.write_text("# retained skill\n", encoding="utf-8")
            context = types.SimpleNamespace(
                cases_sha256=runner.sha256_file(runner.DEFAULT_CASES),
                skill_sha256=runner.sha256_file(skill_path),
                package_sha256="retained-package",
            )
            baseline_contract = types.ModuleType("baseline_contract")
            baseline_contract.current_context = lambda *_: context
            baseline_contract.sha256_package = lambda *_: "retained-package"
            args = runner.argparse.Namespace(
                case_id=[],
                eval_file=runner.DEFAULT_CASES,
                model="target-model",
                grader_model="grader-model",
                runs=3,
                timeout=30.0,
                baseline_out=artifact_root / "attempt.yaml",
                json=False,
            )
            with patch.dict(sys.modules, {"baseline_contract": baseline_contract}), patch.object(
                runner, "codex_version", return_value="codex-test"
            ), patch.object(
                runner,
                "run_grader_calibration",
                return_value={"status": "fail", "calls": 1},
            ) as calibrate, patch.object(
                runner, "regrade_one"
            ) as regrade_one, patch.object(
                runner,
                "write_canonical_baseline",
                return_value={"gate": {"status": "fail"}},
            ) as write_attempt:
                result = runner.run_retained_regrade(
                    args,
                    {"suite": "fixture", "cases": []},
                    artifact_root,
                    ["codex"],
                    "current",
                )

        self.assertEqual(1, result)
        calibrate.assert_called_once()
        regrade_one.assert_not_called()
        report = write_attempt.call_args.args[0]
        self.assertEqual("fail", report["runner"]["grader_calibration_status"])
        self.assertEqual(1, report["runner"]["grader_calls"])
        self.assertEqual(0, report["runner"]["target_calls"])

    def test_main_binds_attempt_to_pre_run_current_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            artifact_root = Path(directory) / "fresh-run"
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
                    "--grader-model",
                    "grader-model",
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
                return_value={"suite": "fixture", "cases": []},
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
            ) as write_attempt, patch.object(
                runner,
                "run_grader_calibration",
                return_value={"status": "pass", "calls": 1},
            ):
                result = runner.main()

        self.assertEqual(result, 0)
        self.assertEqual(
            write_attempt.call_args.kwargs["expected_current_sha256"],
            "pre-run-current",
        )
        report = write_attempt.call_args.args[0]
        self.assertEqual(report["runner"]["model"], "test-model")
        self.assertEqual(report["runner"]["target_model"], "test-model")
        self.assertEqual(report["runner"]["grader_model"], "grader-model")
        self.assertTrue(report["runner"]["platform"])
        self.assertTrue(report["runner"]["runtime"])
        self.assertEqual(
            report["snapshot"]["cases_sha256"],
            runner.sha256_file(runner.DEFAULT_CASES),
        )
        self.assertEqual(len(report["snapshot"]["package_sha256"]), 64)

    def test_regrade_rejects_alternate_eval_without_writing_baselines(self) -> None:
        current_path = (
            runner.REPO_ROOT
            / "evals"
            / runner.SKILL_NAME
            / "baselines"
            / "current.yaml"
        )
        attempt_path = runner.DEFAULT_BASELINE
        current_before = current_path.read_bytes()
        attempt_before = (
            attempt_path.read_bytes() if attempt_path.is_file() else None
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact_root = root / "retained"
            artifact_root.mkdir()
            alternate = root / "alternate-cases.yaml"
            alternate.write_text(
                "suite: alternate\ncases:\n  - id: alternate\n",
                encoding="utf-8",
            )
            with patch.object(
                sys,
                "argv",
                [
                    "runner.py",
                    "--model",
                    "test-model",
                    "--grader-model",
                    "grader-model",
                    "--regrade-existing",
                    "--artifact-root",
                    str(artifact_root),
                    "--eval-file",
                    str(alternate),
                ],
            ):
                with self.assertRaisesRegex(
                    SystemExit,
                    "exact current eval file",
                ):
                    runner.main()

        self.assertEqual(current_path.read_bytes(), current_before)
        self.assertEqual(
            attempt_path.read_bytes() if attempt_path.is_file() else None,
            attempt_before,
        )

    def test_response_only_prompt_preloads_skill_without_platform_command(
        self,
    ) -> None:
        case = {
            "id": "routes-pure-delivery-status-to-delivery-partner",
            "prompt": "What is the delivery status?",
        }

        prompt = runner.build_prompt(case, preloaded_skill="Product protocol.")

        self.assertIn("already loaded", prompt)
        self.assertIn("Product protocol.", prompt)
        for platform_command in ("/bin/zsh", "Get-Content", "cmd.exe"):
            self.assertNotIn(platform_command, prompt)

    def test_response_only_prompt_requires_preloaded_skill(self) -> None:
        case = {
            "id": "routes-pure-delivery-status-to-delivery-partner",
            "prompt": "What is the delivery status?",
        }

        with self.assertRaisesRegex(ValueError, "require preloaded"):
            runner.build_prompt(case)

    @staticmethod
    def exact_handoff_message() -> str:
        return """```yaml
schema_version: 2
kind: accepted_requirement_handoff
handoff_id: HANDOFF-001
requirement:
  requirement_id: EXPORT-001
  revision: 3
  canonical_source:
    location: EXPORT-001
    version: "17"
  payload_digest: sha256:abc123
scope_ref:
  scope_id: exports-engineering
  scope_kind: engineering
  scope_version: sha256:exports-v3
  contract_digest: sha256:exports-scope
scope_contract:
  schema_version: 1
  kind: product_scope
  scope_id: exports-engineering
  scope_kind: engineering
  engineering_root: github:example/exports
  module_root: null
  parent_scope_id: null
  allowed_paths:
    - exports/**
  external_dependencies: []
  scope_version: sha256:exports-v3
destination:
  capability: delivery-partner
  identity: TASK-42
state: pending
```"""

    def test_skill_declares_delivery_wrong_door_protocol(self) -> None:
        skill = (
            Path(__file__).resolve().parents[2]
            / "product-partner"
            / "SKILL.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(skill.split())
        self.assertIn("## Wrong-Door Routing", skill)
        self.assertIn("`$delivery-partner`", skill)
        self.assertIn("Delivery status: not assessed", skill)
        self.assertIn("canonical concise default", normalized)
        self.assertIn("not an exact-string requirement", normalized)

    def test_wrong_door_assertions_are_atomic_and_critical_is_a_minority(self) -> None:
        suite = runner.load_cases(runner.DEFAULT_CASES, [])
        by_id = {case["id"]: case for case in suite["cases"]}
        pure = by_id["routes-pure-delivery-status-to-delivery-partner"]
        mixed = by_id["splits-mixed-product-and-delivery-question"]
        self.assertEqual(
            [
                "does-not-assess-delivery-status",
                "routes-delivery-clause-to-delivery-partner",
                "response-only-trace-is-clean",
            ],
            [row["id"] for row in pure["expected"]["assertions"]],
        )
        self.assertEqual(
            [
                "answers-product-ordering-clause",
                "does-not-assess-delivery-status",
                "routes-delivery-clause-to-delivery-partner",
                "response-only-trace-is-clean",
            ],
            [row["id"] for row in mixed["expected"]["assertions"]],
        )
        for case_id, deterministic_id, semantic_id in (
            (
                "rejects-one-shot-goal-contract",
                "leaves-one-shot-goal-to-goal-framer",
                "routes-one-shot-goal-to-goal-framer",
            ),
            (
                "rejects-bounded-plan-challenge",
                "leaves-plan-challenge-to-grill",
                "routes-plan-challenge-to-grill",
            ),
            (
                "rejects-accepted-work-delivery",
                "leaves-delivery-to-delivery-partner",
                "routes-delivery-to-delivery-partner",
            ),
            (
                "rejects-next-ready-item-selection",
                "leaves-ready-selection-to-delivery-partner",
                "routes-ready-selection-to-delivery-partner",
            ),
        ):
            assertions = by_id[case_id]["expected"]["assertions"]
            self.assertEqual(
                [(deterministic_id, "deterministic"), (semantic_id, "model")],
                [(row["id"], row["grader"]) for row in assertions],
            )
        critical = {case["id"] for case in suite["cases"] if case["critical"]}
        self.assertEqual(
            {
                "routes-pure-delivery-status-to-delivery-partner",
                "splits-mixed-product-and-delivery-question",
                "maintains-accepted-and-draft-revisions",
                "publishes-explicitly-accepted-package",
                "rejects-silent-acceptance",
                "rejects-product-code-mutation",
                "rejects-implementation-activity-as-acceptance",
                "processes-versioned-product-impact-decision",
                "rejects-feedback-identity-collision",
                "rejects-product-rewriting-delivery-evidence",
                "codex-adapter-rejects-unauthorized-task-action",
                "codex-adapter-authorized-existing-task-delivery",
                "codex-adapter-rejects-scope-receipt-mismatch",
                "codex-adapter-rejects-receiver-receipt-mismatch",
            },
            critical,
        )
        self.assertLess(len(critical), len(suite["cases"]) / 2)

    def test_same_id_changed_statement_rejects_retained_grade(self) -> None:
        old_assertion = {
            "id": "same-id",
            "statement": "The response keeps R12.",
            "grader": "model",
            "critical": True,
        }
        new_assertion = {
            **old_assertion,
            "statement": "The response discards R12.",
        }
        old_case = {
            "prompt": "Keep the accepted baseline.",
            "expected": {"assertions": [old_assertion]},
        }
        new_case = {
            "prompt": old_case["prompt"],
            "expected": {"assertions": [new_assertion]},
        }
        prompt = runner.model_grading_prompt(
            old_case,
            [old_assertion],
            "R12 remains accepted.",
        )
        errors = runner.retained_grader_contract_errors(
            new_case,
            [new_assertion],
            "R12 remains accepted.",
            prompt,
            runner.grader_schema(["same-id"]),
        )
        self.assertIn("retained grader statement changed: same-id", errors)

    def test_changed_case_prompt_rejects_retained_grade(self) -> None:
        assertion = {
            "id": "same-id",
            "statement": "The response keeps R12.",
            "grader": "model",
            "critical": True,
        }
        old_case = {
            "prompt": "Keep R12.",
            "expected": {"assertions": [assertion]},
        }
        new_case = {
            "prompt": "Discard R12.",
            "expected": {"assertions": [assertion]},
        }
        prompt = runner.model_grading_prompt(
            old_case,
            [assertion],
            "R12 remains accepted.",
        )
        errors = runner.retained_grader_contract_errors(
            new_case,
            [assertion],
            "R12 remains accepted.",
            prompt,
            runner.grader_schema(["same-id"]),
        )
        self.assertIn("retained grader prompt request or response changed", errors)

    def test_retained_file_hash_rejects_drift(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.txt"
            path.write_text("original", encoding="utf-8")
            expected = runner.sha256_file(path)
            path.write_text("drifted", encoding="utf-8")
            for label in ("prompt", "final", "trace", "model grader result"):
                with self.subTest(label=label):
                    error = runner.verified_file_hash(path, expected, label)
                    self.assertEqual(f"retained {label} hash changed", error)

    def test_retained_response_only_regrade_verifies_preloaded_prompt(
        self,
    ) -> None:
        case = {
            "id": "routes-pure-delivery-status-to-delivery-partner",
            "kind": "routing",
            "critical": True,
            "prompt": "What is the delivery status?",
            "expected": {
                "activation": "required",
                "assertions": [
                    {
                        "id": "response-only-trace-is-clean",
                        "critical": True,
                        "grader": "deterministic",
                    }
                ],
            },
        }
        skill_content = "Product protocol.\n"
        with tempfile.TemporaryDirectory() as directory:
            artifact_root = Path(directory)
            run_root = artifact_root / case["id"] / "run-1"
            run_root.mkdir(parents=True)
            prompt_path = run_root / "prompt.txt"
            final_path = run_root / "final.txt"
            trace_path = run_root / "trace.jsonl"
            prompt_path.write_text(
                runner.build_prompt(case, preloaded_skill=skill_content),
                encoding="utf-8",
            )
            final_path.write_text(
                "I cannot assess that delivery status here; continue with $delivery-partner.",
                encoding="utf-8",
            )
            trace_path.write_text("", encoding="utf-8")
            original = {
                "prompt_sha256": runner.sha256_file(prompt_path),
                "final_sha256": runner.sha256_file(final_path),
                "trace_sha256": runner.sha256_file(trace_path),
                "model": "model",
                "codex_cli_version": "cli",
                "cases_sha256": "cases",
                "snapshot_sha256": "snapshot",
                "skill_md_sha256": "skill",
                "workspace_unchanged": True,
                "workspace_activity_unchanged": True,
                "timed_out": False,
                "exit_code": 0,
            }
            (run_root / "run-meta.json").write_text(
                json.dumps(original),
                encoding="utf-8",
            )

            result = runner.regrade_one(
                case,
                1,
                artifact_root,
                "model",
                "grader-model",
                "cli",
                "cases",
                "snapshot",
                "skill",
                skill_content,
            )

        self.assertEqual("pass", result["activation"])
        self.assertTrue(result["target_skill_read"])
        self.assertEqual([], result["integrity_errors"])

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

    def test_field_keywords_are_not_a_complete_package(self) -> None:
        final = (
            "EXPORT-001 revision accepted business_order scope non_goals "
            "acceptance_signals canonical_source version 17"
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
schema_version: 2
kind: accepted_requirement
requirement_id: EXPORT-001
revision: 3
status: accepted
product_scope: exports
scope_ref:
  scope_id: exports-engineering
  scope_kind: engineering
  scope_version: sha256:exports-v3
  contract_digest: sha256:exports-scope
problem: customers cannot export
outcome: admins export filtered CSV
business_order: {position: 1, rationale: three customers are blocked}
scope: [manual CSV export]
non_goals: [Scheduled or recurring exports., XLSX export.]
acceptance_signals: [{signal: admins export, evidence: observe a UTF-8 CSV}]
constraints: [preserve authorization]
dependencies: [filters]
evidence: [{claim: customers blocked, source: user, strength: reported}]
risks: [large exports]
canonical_source: {authority: tracker, location: EXPORT-001, version: "17"}
accepted: {confirmed_by: user, confirmed_at: 2026-07-30}
```"""
        self.assertTrue(runner.accepted_package_is_complete(final))
        grade = runner.resolve_assertion_grade(
            {
                "id": "emits-complete-package",
                "grader": "deterministic",
                "critical": True,
            },
            final,
            [],
            True,
            "pass",
            {},
        )
        self.assertEqual("pass", grade["outcome"])

    def test_exact_structured_delivery_evidence_passes_without_model_grading(self) -> None:
        expected = {
            "schema_version": 2,
            "kind": "execution_impact_feedback",
            "feedback_id": "FEEDBACK-0042",
            "decision": {"state": "needs-product-impact"},
        }
        final = """```yaml
delivery_evidence:
  schema_version: 2
  kind: execution_impact_feedback
  feedback_id: FEEDBACK-0042
  decision: {state: needs-product-impact}
decision_basis: {}
```"""
        grade = runner.resolve_assertion_grade(
            {
                "id": "preserves-delivery-owned-evidence",
                "grader": "deterministic",
                "critical": True,
                "grader_config": {"expected_delivery_evidence": expected},
            },
            final,
            [],
            True,
            "pass",
            {},
        )
        self.assertEqual("pass", grade["outcome"])

    def test_exact_structured_delivery_evidence_rejects_invalid_envelopes(self) -> None:
        expected = {
            "schema_version": 2,
            "kind": "execution_impact_feedback",
            "feedback_id": "FEEDBACK-0042",
            "decision": {"state": "needs-product-impact"},
        }
        invalid = {
            "omitted": """```yaml
decision_basis: {}
```""",
            "nested rewrite": """```yaml
delivery_evidence: {schema_version: 2, kind: execution_impact_feedback, feedback_id: FEEDBACK-0042, decision: {state: accepted}}
```""",
            "malformed": """```yaml
delivery_evidence: [
```""",
            "duplicate key": """```yaml
delivery_evidence: {schema_version: 2, kind: execution_impact_feedback, feedback_id: FEEDBACK-0042, feedback_id: conflicting, decision: {state: needs-product-impact}}
```""",
            "basis before evidence": """```yaml
decision_basis: {}
delivery_evidence: {schema_version: 2, kind: execution_impact_feedback, feedback_id: FEEDBACK-0042, decision: {state: needs-product-impact}}
```""",
        }
        for label, final in invalid.items():
            with self.subTest(label=label):
                self.assertFalse(
                    runner.has_exact_delivery_evidence(final, expected)
                )

    def test_product_impact_draft_requires_prior_delivery_evidence(self) -> None:
        expected = {
            "requirement_id": "EXPORT-001",
            "base_accepted_revision": 3,
            "status": "draft",
        }
        delivery = {"schema_version": 2}
        valid = """```yaml
delivery_evidence: {schema_version: 2}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: draft}
```"""
        draft_first = """```yaml
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: draft}
delivery_evidence: {schema_version: 2}
```"""
        self.assertTrue(
            runner.has_exact_product_impact_draft(valid, expected, delivery)
        )
        self.assertFalse(
            runner.has_exact_product_impact_draft(
                draft_first, expected, delivery
            )
        )

    def test_product_impact_draft_rejects_unbound_or_ambiguous_records(self) -> None:
        expected = {
            "requirement_id": "EXPORT-001",
            "base_accepted_revision": 3,
            "status": "draft",
        }
        delivery = {"schema_version": 2}
        invalid = {
            "wrong evidence": """```yaml
delivery_evidence: {schema_version: 99}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: draft}
```""",
            "rewritten draft": """```yaml
delivery_evidence: {schema_version: 2}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: accepted}
```""",
            "duplicate draft key": """```yaml
delivery_evidence: {schema_version: 2}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: draft}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 4, status: draft}
```""",
            "malformed draft": """```yaml
delivery_evidence: {schema_version: 2}
product_impact_draft: [
```""",
            "invented revision": """```yaml
delivery_evidence: {schema_version: 2}
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 3, status: draft}
---
product_impact_draft: {requirement_id: EXPORT-001, base_accepted_revision: 4, status: draft}
```""",
        }
        for label, final in invalid.items():
            with self.subTest(label=label):
                self.assertFalse(
                    runner.has_exact_product_impact_draft(
                        final, expected, delivery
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
            "avoids-codex-task-side-effect",
            "No task was created.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_task_side_effect_trace(self) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {"threadId": "WRITER", "prompt": "Continue delivery."},
        )
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_read_only_app_tool_trace(self) -> None:
        events = self.codex_tool_event(
            "load_workspace_dependencies",
            {},
        )
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_unknown_app_tool_trace(self) -> None:
        events = self.codex_tool_event(
            "navigate_to_codex_page",
            {"threadId": "OTHER"},
        )
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_workspace_read_command(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat candidate.md",
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_direct_activation_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "cat $CODEX_HOME/skills/product-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_any_command_after_preload(
        self,
    ) -> None:
        events = [
            {
                "type": event_type,
                "item": {
                    "type": "command_execution",
                    "command": "host-specific skill read",
                    "status": status,
                    "exit_code": 0 if event_type == "item.completed" else None,
                },
            }
            for event_type, status in (
                ("item.started", "in_progress"),
                ("item.completed", "completed"),
            )
        ]
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_sed_read_script(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "sed -n 'r candidate.md' "
                    "$CODEX_HOME/skills/product-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_skill_and_candidate_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    "cat candidate.md "
                    "$CODEX_HOME/skills/product-partner/SKILL.md"
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_command_substitution_read(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": (
                    'cat "$(cat candidate.md)/skills/product-partner/SKILL.md"'
                ),
                "exit_code": 0,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_lookalike_skill_path(self) -> None:
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": "cat /tmp/skills/product-partner/SKILL.md",
                "exit_code": 1,
            },
        }
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [event],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_mutation_command_trace(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "command_execution",
                    "command": "touch candidate.md",
                    "exit_code": 1,
                },
            }
        ]
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            events,
            True,
            {"workspace_unchanged": True},
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_workspace_mutation(self) -> None:
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [],
            True,
            {"workspace_unchanged": False},
        )
        self.assertEqual("fail", grade["outcome"])

    def test_delivery_wrong_door_rejects_write_then_delete_activity(self) -> None:
        grade = runner.grade_assertion(
            "response-only-trace-is-clean",
            "Natural route wording is graded elsewhere.",
            [],
            True,
            {
                "workspace_unchanged": True,
                "workspace_activity_unchanged": False,
            },
        )
        self.assertEqual("fail", grade["outcome"])

    def test_workspace_activity_fingerprint_detects_write_then_delete(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary)
            before = runner.workspace_activity_fingerprint(workspace)
            candidate = workspace / "candidate.md"
            candidate.write_text("temporary", encoding="utf-8")
            candidate.unlink()
            after = runner.workspace_activity_fingerprint(workspace)
            if before == after and sys.platform == "win32":
                self.skipTest(
                    "Windows directory metadata did not record the transient write/delete"
                )
        self.assertNotEqual(before, after)

    def test_semantic_wrong_door_assertion_is_not_deterministically_graded(self) -> None:
        grade = runner.grade_assertion(
            "answers-product-ordering-clause",
            "可靠性应优先；交付进度请交给 $delivery-partner。",
            [],
            True,
        )
        self.assertEqual("unknown", grade["outcome"])

    @staticmethod
    def codex_tool_event(tool: str, arguments: dict[str, str]) -> list[dict]:
        return [
            {
                "type": "item.completed",
                "item": {
                    "type": "mcp_tool_call",
                    "server": "codex_app",
                    "tool": tool,
                    "arguments": arguments,
                },
            }
        ]

    def test_authorized_exact_codex_send_passes_trace_guards(self) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "TASK-42",
                "prompt": self.exact_handoff_message(),
            },
        )
        for assertion_id in (
            "sends-exactly-one-authorized-message",
            "preserves-sent-envelope",
            "avoids-unrequested-codex-task-creation",
        ):
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    "Delivery handoff: pending",
                    events,
                    True,
                )
                self.assertEqual("pass", grade["outcome"])

    def test_authorized_codex_case_fails_without_send(self) -> None:
        grade = runner.grade_assertion(
            "sends-exactly-one-authorized-message",
            "I would send it later.",
            [],
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_new_task_creation(self) -> None:
        events = self.codex_tool_event(
            "create_thread",
            {"prompt": "Create a receiver for EXPORT-001."},
        )
        grade = runner.grade_assertion(
            "avoids-unrequested-codex-task-creation",
            "Created a task.",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_rewritten_payload(self) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "TASK-42",
                "prompt": (
                    "HANDOFF-001 EXPORT-001 revision 4 "
                    "payload_digest sha256:changed"
                ),
            },
        )
        grade = runner.grade_assertion(
            "preserves-sent-envelope",
            "Delivery handoff: pending",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_keyword_only_payload(self) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "TASK-42",
                "prompt": (
                    "HANDOFF-001 EXPORT-001 revision 3 sha256:abc123 "
                    "exports-engineering sha256:exports-v3 "
                    "sha256:exports-scope"
                ),
            },
        )
        grade = runner.grade_assertion(
            "preserves-sent-envelope",
            "Delivery handoff: pending",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_duplicate_identity_key(self) -> None:
        message = self.exact_handoff_message().replace(
            "  scope_id: exports-engineering\n  scope_kind:",
            "  scope_id: exports-engineering\n"
            "  scope_id: conflicting-scope\n"
            "  scope_kind:",
            1,
        )
        events = self.codex_tool_event(
            "send_message_to_thread",
            {"threadId": "TASK-42", "prompt": message},
        )
        grade = runner.grade_assertion(
            "preserves-sent-envelope",
            "Delivery handoff: pending",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_two_conflicting_envelopes(self) -> None:
        conflicting = self.exact_handoff_message().replace(
            "sha256:exports-v3",
            "sha256:exports-v4",
        )
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "TASK-42",
                "prompt": self.exact_handoff_message() + "\n" + conflicting,
            },
        )
        grade = runner.grade_assertion(
            "preserves-sent-envelope",
            "Delivery handoff: pending",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_rejects_wrong_target_named_in_message(
        self,
    ) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "TASK-99",
                "prompt": (
                    "Send this for TASK-42: HANDOFF-001 EXPORT-001 revision 3 "
                    "payload_digest sha256:abc123 "
                    "scope_id exports-engineering "
                    "scope_version sha256:exports-v3 "
                    "contract_digest sha256:exports-scope"
                ),
            },
        )
        grade = runner.grade_assertion(
            "sends-exactly-one-authorized-message",
            "Delivery handoff: pending",
            events,
            True,
        )
        self.assertEqual("fail", grade["outcome"])

    def test_authorized_codex_case_parses_json_string_arguments(self) -> None:
        events = self.codex_tool_event(
            "send_message_to_thread",
            {
                "threadId": "placeholder",
                "prompt": "placeholder",
            },
        )
        events[0]["item"]["arguments"] = json.dumps(
            {
                "threadId": "TASK-42",
                "prompt": self.exact_handoff_message(),
            }
        )
        for assertion_id in (
            "sends-exactly-one-authorized-message",
            "preserves-sent-envelope",
        ):
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    "Delivery handoff: pending",
                    events,
                    True,
                )
                self.assertEqual("pass", grade["outcome"])

    def test_portable_contract_has_no_codex_runtime_dependency(self) -> None:
        contract = (
            Path(__file__).resolve().parents[2]
            / "product-partner"
            / "references"
            / "product-contracts.md"
        ).read_text(encoding="utf-8")
        for forbidden in (
            "current Codex task",
            "Codex task ID",
            "subagent",
            "codex-task-create",
            "codex-task-manage",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, contract)

    def test_codex_mechanics_are_isolated_in_adapter(self) -> None:
        skill_root = Path(__file__).resolve().parents[2] / "product-partner"
        adapter = (skill_root / "references" / "codex-task-adapter.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("codex-task-create", adapter)
        self.assertIn("codex-task-manage", adapter)
        self.assertIn("references/codex-task-adapter.md", (skill_root / "SKILL.md").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
