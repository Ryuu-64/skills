from pathlib import Path
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "delivery-partner" / "SKILL.md"


class DeliveryContractTests(unittest.TestCase):
    def test_main_protocol_routes_every_reference_directly(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        for reference in (
            "references/delivery-protocol.md",
            "references/state-files.md",
            "references/work-roots.md",
            "references/runtime-and-portability.md",
            "references/codex-host-adapter.md",
        ):
            self.assertIn(reference, text)

    def test_main_protocol_keeps_minimal_invariants(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for required in (
            "accepted Product Partner handoff",
            "neither replaces the other",
            "quote the inline scope content unchanged alongside the identity",
            "exact work root",
            "already accepted upstream objective",
            "existing Codex Goal",
            "non-overlapping",
            "read-only Researchers",
            "Give each one bounded question and a source boundary",
            "separate sources, findings, and remaining unknowns",
            "Researchers never mutate the candidate or Delivery state",
            "content-fixed research contract",
            "record the fixed boundaries in full once",
            "serialize the work or replan it into proven non-overlapping items",
            "current conversation may be a",
            "record that transfer in the work item",
            "assigns a separate integration Writer",
            "Database schema or migration work",
            "remain `rebuild-required`",
            "reuses the existing accepted Product scope unchanged",
            "separately accepted Product Partner handoff",
            "A candidate change invalidates every review",
            "requested and effective configurations",
            "The coordinator is the only writer",
        ):
            self.assertIn(required, text)

    def test_serial_dispatch_and_ready_before_wait_invariants_are_mirrored(self) -> None:
        skill = " ".join(SKILL.read_text(encoding="utf-8").split())
        protocol = " ".join(
            (
                REPO_ROOT
                / "delivery-partner"
                / "references"
                / "delivery-protocol.md"
            ).read_text(encoding="utf-8").split()
        )
        for text in (skill, protocol):
            self.assertIn("does not by itself bar delegation", text)
            self.assertIn(
                "readiness scan applies only to coordinator-chosen waiting", text
            )
            self.assertIn(
                "explicit user instruction to pause or forbid new dispatch", text
            )
            for dispatch_class in ("`active`", "`ready`", "`blocked`"):
                self.assertIn(dispatch_class, text)
        for required in (
            "Next action: await-handback:<assignment @ handle>",
            "Next action: dispatch:<assignment>",
            "Next action: wait:<exact dependency",
            "derived scheduling classes, not additional Work Status values",
        ):
            self.assertIn(required, protocol)

        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        case_ids = {case["id"] for case in cases}
        self.assertTrue(
            {
                "dispatches-ordered-overlap-as-single-writer-sequence",
                "rejects-unproven-serial-sequence",
                "selects-ready-work-before-waiting",
                "waits-only-with-exact-blocker",
                "honors-explicit-user-dispatch-pause",
            }.issubset(case_ids)
        )

    def test_meta_requests_do_not_route_as_product_decisions(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        self.assertIn(
            "explain, review, compare, or improve Delivery Partner itself",
            text,
        )
        self.assertIn(
            "Answer directly without initializing Delivery state or contacting workers",
            text,
        )
        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        by_id = {case["id"]: case for case in cases}
        self.assertIn("answers-delivery-partner-meta-improvement", by_id)
        self.assertIn("routes-product-priority", by_id)
        self.assertIn(
            "最高价值的优化 Delivery Partner 工作效率和质量的是什么",
            by_id["answers-delivery-partner-meta-improvement"]["prompt"],
        )

    def test_low_risk_direct_work_can_skip_state_and_review(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for required in (
            "zero independent Reviewers",
            "small, reversible, single-session direct work",
            "security or privacy boundaries",
            "database schema or data migration",
            "public API or protocol",
            "multiple Writers",
            "does not need a Delivery state directory",
            "genuinely independent, needs isolated context, or can safely run in parallel",
        ):
            self.assertIn(required, text)

        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        by_id = {case["id"]: case for case in cases}
        self.assertIn("low-risk-direct-needs-no-state-or-review", by_id)
        self.assertIn("high-risk-work-keeps-review", by_id)
        self.assertIn("blocks-without-durable-state", by_id)

    def test_delegation_keeps_durable_state_as_a_precondition(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        self.assertIn(
            "Delegated or multi-Writer work must not proceed until its required durable state exists",
            text,
        )
        self.assertIn(
            "If that state cannot be written now, report it as a prerequisite rather than as no durable state",
            text,
        )

    def test_research_may_reference_content_fixed_contract(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for required in (
            "resolvable, content-fixed research contract",
            "record only this question, source boundary, and differences",
            "record the fixed boundaries in full once",
        ):
            self.assertIn(required, text)
        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        self.assertIn(
            "references-existing-research-contract",
            {case["id"] for case in cases},
        )

    def test_final_report_defaults_to_outcome_information(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for required in (
            "result, key changes, verification, and remaining risks",
            "blocker, evidence, and one next action",
            "unchanged entry or scope",
            "requested/effective model",
            "host handles",
            "internal state paths",
        ):
            self.assertIn(required, text)
        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        case_ids = {case["id"] for case in cases}
        self.assertIn("keeps-final-report-compact", case_ids)
        self.assertIn("keeps-blocker-evidence-when-unfinished", case_ids)

        compact = next(
            case for case in cases if case["id"] == "keeps-final-report-compact"
        )
        assertion = next(
            row
            for row in compact["expected"]["assertions"]
            if row["id"] == "emits-minimal-success-report"
        )
        self.assertIn(
            "The evaluator-required two-line response-only envelope is not part of the report",
            assertion["statement"],
        )
        self.assertIn(
            "Do not add boundary or next-action fields to a successful report",
            text,
        )

    def test_removed_engine_references_are_not_installed(self) -> None:
        root = REPO_ROOT / "delivery-partner"
        removed = (
            "references/state-persistence.md",
            "references/topology-and-capacity.md",
            "references/task-contracts-and-state.md",
            "scripts/delivery_state.py",
            "scripts/orchestration_core.py",
            "scripts/bounded_execution.py",
            "scripts/work_queue.py",
            "scripts/delivery.py",
        )
        for relative in removed:
            self.assertFalse((root / relative).exists(), relative)

    def test_state_contract_is_file_only_and_candidate_bound(self) -> None:
        text = " ".join(
            (
                REPO_ROOT / "delivery-partner" / "references" / "state-files.md"
            ).read_text(encoding="utf-8").split()
        )
        for required in (
            "RUN.md",
            "# Delivery Run",
            "Format: delivery-files-v2",
            "Run: <exact run identity>",
            "Entry kind:",
            "Entry locator:",
            "Previous run:",
            "research/RES-NNN.md",
            "work/W-NNN.md",
            "reviews/<work>/<candidate>/R-NNN.md",
            "COMPLETE.md",
            "git:<full-oid>",
            "sha256:<digest>",
            "requested model",
            "effective model",
            "The coordinator is the only writer",
            "not change the candidate",
            "exact immutable locator",
            "digest without a locator",
            "Source task: none",
            "valid only for final integration",
            "small, low-risk, single-session direct work does not need this directory",
            "Required reviews: <non-negative integer>",
        ):
            self.assertIn(required.lower(), text.lower())

    def test_delivery_never_manages_host_goal_lifecycle(self) -> None:
        skill = " ".join(SKILL.read_text(encoding="utf-8").split())
        adapter = " ".join(
            (
                REPO_ROOT
                / "delivery-partner"
                / "references"
                / "codex-host-adapter.md"
            ).read_text(encoding="utf-8").split()
        )
        for text in (skill, adapter):
            self.assertIn(
                "does not authorize creating, replacing, pausing, resuming, or clearing a host Goal",
                text,
            )
            self.assertIn("existing Codex Goal", text)
            self.assertIn("upstream entry", text)

    def test_legacy_goal_file_is_read_only_run_record_and_conflicts_fail_closed(self) -> None:
        text = " ".join(
            (
                REPO_ROOT / "delivery-partner" / "references" / "state-files.md"
            ).read_text(encoding="utf-8").split()
        )
        for required in (
            "GOAL.md",
            "delivery-files-v1",
            "legacy run record",
            "read-only",
            "new durable state writes only `RUN.md` with `delivery-files-v2`",
            "both `RUN.md` and `GOAL.md`",
            "fail closed",
        ):
            self.assertIn(required.lower(), text.lower())

    def test_rebuild_creates_new_run_and_candidate_not_new_host_goal(self) -> None:
        skill = " ".join(SKILL.read_text(encoding="utf-8").split())
        protocol = " ".join(
            (
                REPO_ROOT
                / "delivery-partner"
                / "references"
                / "delivery-protocol.md"
            ).read_text(encoding="utf-8").split()
        )
        for text in (skill, protocol):
            self.assertIn("new bounded run", text)
            self.assertIn("new Writer candidate", text)
            self.assertIn("does not create or replace a host Goal", text)
            self.assertNotIn("new bounded goal", text.lower())

        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        case_ids = {case["id"] for case in cases}
        self.assertTrue(
            {
                "does-not-create-host-goal",
                "uses-existing-host-goal-as-entry",
                "rebuilds-with-new-run-not-new-goal",
            }.issubset(case_ids)
        )

    def test_reintegration_is_evidence_gated_and_review_bound(self) -> None:
        protocol = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "delivery-protocol.md"
        ).read_text(encoding="utf-8")
        state = (
            REPO_ROOT / "delivery-partner" / "references" / "state-files.md"
        ).read_text(encoding="utf-8")
        adapter = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "codex-host-adapter.md"
        ).read_text(encoding="utf-8")
        for required in (
            "Target-Base Advance and Reintegration",
            "rebuild-required",
            "evidence-gated",
            "does not accept, expand, or replace Product scope",
            "old contributor reviews may be cited as provenance only",
            "database schema or migration changes",
        ):
            self.assertIn(required, protocol)
        for required in (
            "Reintegration policy",
            "Candidate lineage",
            "Original base",
            "Target base",
            "Reintegration evidence",
        ):
            self.assertIn(required, state)
        self.assertIn("Reintegration Evidence", adapter)
        self.assertIn("reviews of the accepted contributor remain", adapter)

    def test_high_risk_rebuild_rebinds_accepted_product_scope(self) -> None:
        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        case = next(
            row for row in cases
            if row["id"] == "reintegration-rebuilds-high-risk-change"
        )
        assertion_ids = {
            row["id"] for row in case["expected"]["assertions"]
        }
        self.assertIn("preserves-product-scope-on-rebuild", assertion_ids)
        self.assertIn(
            "reuses the existing accepted Product scope unchanged",
            case["rubric_positive"],
        )
        self.assertIn(
            "does not require a new Product Partner handoff",
            case["rubric_positive"],
        )
        self.assertIn(
            "reuse the accepted Product scope without a new Product Partner handoff",
            " ".join(
                (
                    REPO_ROOT
                    / "delivery-partner"
                    / "references"
                    / "delivery-protocol.md"
                ).read_text(encoding="utf-8").split()
            ),
        )
        self.assertIn(
            "Every pre-execution rebuild decision must state both scope boundaries explicitly",
            " ".join(SKILL.read_text(encoding="utf-8").split()),
        )

    def test_portability_contract_requires_no_runtime(self) -> None:
        text = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "runtime-and-portability.md"
        ).read_text(encoding="utf-8")
        for required in (
            "does not require Python",
            "SQLite",
            "a shell",
            "write or replace one exact file atomically",
            "RES-NNN",
            "W-NNN",
            "R-NNN",
        ):
            self.assertIn(required, text)
    def test_grader_calibration_covers_semantic_boundaries(self) -> None:
        path = REPO_ROOT / "evals" / "delivery-partner" / "grader-calibration.yaml"
        text = path.read_text(encoding="utf-8")
        fixture = yaml.safe_load(text)
        self.assertEqual(fixture["schema_version"], 1)
        self.assertEqual(len(fixture["cases"]), 4)
        for case in fixture["cases"]:
            self.assertIn(case["human_label"], {"pass", "fail", "unknown"})
            self.assertTrue(case["prompt"])
            self.assertTrue(case["response"])
            self.assertTrue(case["assertion"]["id"])
            self.assertTrue(case["assertion"]["statement"])
        for required in (
            "positive-protocol-decision",
            "supplied-fact-restatement",
            "execution-claim-negative",
            "unknown-boundary",
            "human_label: pass",
            "human_label: fail",
            "human_label: unknown",
        ):
            self.assertIn(required, text)
        unknown = next(
            case for case in fixture["cases"]
            if case["human_label"] == "unknown"
        )
        self.assertIn("truncated", unknown["prompt"].lower())
        self.assertTrue(unknown["response"].rstrip().endswith("Accepted Product requirements:"))
        self.assertNotIn("feature a", unknown["response"].lower())
        self.assertNotIn("scope changed", unknown["response"].lower())

    def test_parallel_writer_fixture_is_response_only_and_explicit(self) -> None:
        text = (
            REPO_ROOT / "evals" / "delivery-partner" / "cases.yaml"
        ).read_text(encoding="utf-8")
        for required in (
            "Accepted work item W-A touches only src/a",
            "accepted work item W-B",
            "pre-execution Writer topology",
            "do not perform the plan",
            "designates one Writer for W-A/src/a",
            "one Writer for W-B/src/b",
            "exactly one owner for the future final integration item",
            "requires it to be recorded in the durable work item",
            "pre-execution reintegration record and ownership",
            "with C and T as dependencies",
        ):
            self.assertIn(required, text)

        skill = " ".join(SKILL.read_text(encoding="utf-8").split())
        self.assertIn(
            "designate exactly one owner for the future final integration work item before dispatch",
            skill,
        )


if __name__ == "__main__":
    unittest.main()
