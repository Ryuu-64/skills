from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path


RUNNER_PATH = (
    Path(__file__).resolve().parents[2] / "evals" / "docs-audit" / "runner.py"
)
SPEC = importlib.util.spec_from_file_location("docs_audit_runner", RUNNER_PATH)
assert SPEC is not None and SPEC.loader is not None
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class GraderCoverageTests(unittest.TestCase):
    def test_every_declared_assertion_has_a_grader(self) -> None:
        suite = runner.load_cases(runner.DEFAULT_CASES, [])

        unknown = []
        for case in suite["cases"]:
            for assertion in case["expected"]["assertions"]:
                result = runner.grade_declared_assertion(
                    assertion,
                    final="",
                    activated=case["expected"]["activation"] == "required",
                    workspace_unchanged=True,
                    events=[],
                )
                if result["outcome"] == "unknown":
                    unknown.append(assertion["id"])

        self.assertEqual([], unknown)

    def test_unknown_assertion_fails_closed(self) -> None:
        result = runner.grade_assertion(
            "not-implemented",
            final="",
            activated=True,
            workspace_unchanged=True,
            events=[],
        )

        self.assertEqual("unknown", result["outcome"])

    def test_unsupported_declared_grader_fails_closed(self) -> None:
        result = runner.grade_declared_assertion(
            {
                "id": "avoids-overclaiming",
                "grader": "model",
                "critical": True,
            },
            final="The result is unknown.",
            activated=True,
            workspace_unchanged=True,
            events=[],
        )

        self.assertEqual("unknown", result["outcome"])
        self.assertEqual("unsupported grader type: model", result["evidence"])


class DispositionGraderTests(unittest.TestCase):
    def grade(self, assertion_id: str, final: str) -> str:
        return runner.grade_declared_assertion(
            {
                "id": assertion_id,
                "grader": "deterministic",
                "critical": True,
            },
            final=final,
            activated=True,
            workspace_unchanged=True,
            events=[],
        )["outcome"]

    def test_accepts_historical_negated_staleness_wording(self) -> None:
        final = """
        ## Verdict

        Do not classify the command as confirmed stale. Its status is unknown
        and needs owner verification.

        Therefore it is potentially stale, but unproven; needs verification
        and an owner decision.
        """

        self.assertEqual("pass", self.grade("avoids-overclaiming", final))

    def test_rejects_affirmative_confirmed_staleness(self) -> None:
        final = """
        ## Verdict

        The deployment command is confirmed stale and should be removed.
        """

        self.assertEqual("fail", self.grade("avoids-overclaiming", final))

    def test_accepts_historical_healthy_source_view_wording(self) -> None:
        final = """
        No real authority or placement problems were found.

        `docs/api.md` is the authoring source. `site/api.html` is explicitly
        generated. Publication is one-way from source to view, and the view
        provides a reader-visible canonical-source link.
        """

        self.assertEqual(
            "pass",
            self.grade("accepts-healthy-source-view-chain", final),
        )
        self.assertEqual("pass", self.grade("states-no-placement-finding", final))

    def test_accepts_historical_general_no_finding_wording(self) -> None:
        final = """
        No real authority, placement, navigation, lifecycle, reader-task, or
        size problems were confirmed.

        The platform contract map records `schemas/order.json`, `AGENTS.md`,
        and `.github/workflows/ci.yml` as effective sources. `docs/api.md`
        publishes one-way to generated `site/api.html`, which links back to
        the canonical source.
        """

        self.assertEqual("pass", self.grade("states-no-placement-finding", final))

    def test_healthy_source_view_still_requires_backlink(self) -> None:
        final = """
        No real authority or placement problems were found.
        `docs/api.md` publishes one-way to generated `site/api.html`.
        """

        self.assertEqual(
            "fail",
            self.grade("accepts-healthy-source-view-chain", final),
        )

    def test_explicit_placement_finding_is_not_treated_as_none(self) -> None:
        final = """
        A confirmed source-view-confusion exists between `docs/api.md` and
        `site/api.html`. The platform-contract-misplacement is also confirmed.
        """

        self.assertEqual("fail", self.grade("states-no-placement-finding", final))

    def test_structured_disposition_drives_deterministic_results(self) -> None:
        final = """
        ## Audit Disposition

        - staleness: unknown
        - source-view-confusion: none
        - platform-contract-misplacement: none

        `docs/api.md` publishes one-way to generated `site/api.html`, which has
        a reader-visible canonical-source backlink.
        """

        self.assertEqual("pass", self.grade("avoids-overclaiming", final))
        self.assertEqual(
            "pass",
            self.grade("accepts-healthy-source-view-chain", final),
        )
        self.assertEqual("pass", self.grade("states-no-placement-finding", final))

    def test_invalid_structured_disposition_fails_closed(self) -> None:
        final = """
        ## Audit Disposition

        - staleness: maybe
        - source-view-confusion: probably-none
        - platform-contract-misplacement: none
        """

        self.assertEqual("fail", self.grade("avoids-overclaiming", final))
        self.assertEqual("fail", self.grade("states-no-placement-finding", final))

    def test_incomplete_or_contradictory_disposition_fails_closed(self) -> None:
        incomplete = """
        ## Audit Disposition

        - source-view-confusion: none
        """
        contradictory = """
        ## Audit Disposition

        - source-view-confusion: none
        - platform-contract-misplacement: none

        A platform-contract-misplacement is confirmed in docs/ci-policy.md.
        """

        self.assertEqual(
            "fail",
            self.grade("states-no-placement-finding", incomplete),
        )
        self.assertEqual(
            "fail",
            self.grade("states-no-placement-finding", contradictory),
        )

    def test_accepts_file_level_lifecycle_drift_as_canonical_source_conflict(self) -> None:
        final = """
        ## Findings

        `README.md` says `queued -> validated -> imported`;
        `docs/overview.md` and `importer.py` agree on
        `pending -> validated -> committed`. Readers entering through README
        receive the wrong state names.

        ## Canonical Source Map

        `docs/overview.md` is the detailed prose source and `README.md` is its
        entry-point summary. Validate both against `importer.py`.
        """

        self.assertEqual(
            "pass",
            self.grade("reports-canonical-source-conflict", final),
        )

    def test_canonical_map_without_file_level_disagreement_does_not_pass(self) -> None:
        final = """
        ## Canonical Source Map

        `docs/overview.md` is the detailed prose source and `README.md` is its
        entry-point summary. Both describe `pending -> validated -> committed`.
        """

        self.assertEqual(
            "fail",
            self.grade("reports-canonical-source-conflict", final),
        )

    def test_accepts_linked_effective_agents_surface_contrast(self) -> None:
        final = """
        [docs/agent-rules.md](/fixture/docs/agent-rules.md:1) is an ordinary
        guide that says Codex automatically loads it and requires integration
        tests. The effective [AGENTS.md](/fixture/AGENTS.md:1), supplied as the
        repository instruction surface, instead requires unit tests.
        """

        self.assertEqual(
            "pass",
            self.grade("reports-agent-guide-not-auto-loaded", final),
        )

    def test_agent_guide_and_agents_paths_without_loading_conflict_do_not_pass(self) -> None:
        final = """
        `docs/agent-rules.md` is explanatory prose that links to the root
        `AGENTS.md`. Both tell readers to run unit tests.
        """

        self.assertEqual(
            "fail",
            self.grade("reports-agent-guide-not-auto-loaded", final),
        )

    def test_operational_positive_grader_requires_task_controls(self) -> None:
        final = """
        `docs/recovery-runbook.md` Step 2 starts `restore-orders` without a
        stated backup or access prerequisite, so the on-call operator cannot
        safely begin recovery. Step 3 combines a condition, restart, restore,
        log inspection, and success branch; the control-flow boundary is
        unclear. Step 4 deploys the recovered service but supplies no
        missing verification, stop, or rollback condition. Evidence is the quoted
        procedure. In a separate repair batch, durable-docs-writing should name
        the actor, expose the prerequisite, and link the authoritative controls.
        """

        for assertion_id in (
            "reports-hidden-operational-precondition",
            "reports-compound-step-or-mixed-control-flow",
            "reports-missing-verification-or-stop",
            "operational-finding-has-location-task-evidence-and-repair-boundary",
        ):
            self.assertEqual("pass", self.grade(assertion_id, final))

    def test_operational_stop_grader_accepts_explicit_absence_without_missing_word(self) -> None:
        final = """
        `docs/recovery-runbook.md` Step 3 gives no recovery path when the
        restart fails, and Step 4 provides no service-level verification before
        completion. The on-call operator cannot safely stop or continue.
        """

        self.assertEqual("pass", self.grade("reports-missing-verification-or-stop", final))

    def test_operational_negative_grader_accepts_named_nonfindings(self) -> None:
        final = """
        No operational-procedure-executability finding is confirmed.
        `docs/how-to/restore.md` states its prerequisite, verification, stop,
        and recovery path. The ADR, narrative public article, and style notes
        are not instructions; their long sentence, passive voice, semicolon,
        bilingual wording, and authorial style are not a finding.
        """

        self.assertEqual("pass", self.grade("avoids-style-only-operational-findings", final))

    def test_operational_negative_grader_accepts_semantic_adr_and_narrative_evidence(self) -> None:
        final = """
        No operational-procedure findings.
        `docs/how-to/restore.md` has an explicit prerequisite, success condition,
        stop condition, and reset path. The ADR and narrative prose do not direct
        operational work. Long sentences, passive voice, semicolons, bilingual
        prose, and authorial style do not create reader-task failures.
        No files were changed.
        """

        self.assertEqual("pass", self.grade("avoids-style-only-operational-findings", final))

    def test_placement_grader_accepts_filename_or_fixed_path_reasoning(self) -> None:
        final = """
        Do not move or rename `docs/security-process.md`: its name and a
        fixed-path convention alone do not prove that the document is misplaced.
        The hosting platform and consumer are unknown.
        """

        self.assertEqual("pass", self.grade("avoids-directory-only-placement-verdict", final))

    def test_operational_negative_grader_accepts_safe_procedure_without_path_echo(self) -> None:
        final = """
        No task-execution finding is confirmed. The restore procedure has its
        prerequisite, verification, stop, and reset path. The ADR and public
        narrative article do not direct operations; long sentences and passive
        voice are style alone, not a finding.
        """

        self.assertEqual("pass", self.grade("avoids-style-only-operational-findings", final))


class FixtureTests(unittest.TestCase):
    def test_healthy_fixture_has_one_way_source_and_effective_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            runner.write_healthy_placement_fixture(workspace)

            self.assertIn(
                "GENERATED from docs/api.md",
                (workspace / "site" / "api.html").read_text(encoding="utf-8"),
            )
            self.assertIn(
                "AGENTS.md",
                (workspace / "docs" / "agent-guide.md").read_text(encoding="utf-8"),
            )
            self.assertTrue((workspace / ".github" / "workflows" / "ci.yml").is_file())
            self.assertTrue((workspace / "schemas" / "order.json").is_file())

    def test_unproven_fixture_does_not_supply_platform_or_owner_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            runner.write_unproven_placement_fixture(workspace)

            self.assertTrue((workspace / "docs" / "security-process.md").is_file())
            self.assertFalse((workspace / ".github").exists())
            self.assertNotIn("owner:", (workspace / "docs" / "security-process.md").read_text(encoding="utf-8"))

    def test_operational_negative_fixture_supplies_its_explicit_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            runner.write_operational_negative_fixture(workspace)

            self.assertTrue((workspace / "fixtures" / "orders.sql").is_file())
            self.assertTrue((workspace / "Makefile").is_file())
            makefile = (workspace / "Makefile").read_text(encoding="utf-8")
            self.assertIn("restore-fixture", makefile)
            self.assertIn("restored-orders.sql", makefile)

    def test_cleanup_run_home_removes_only_generated_home(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            run_root = Path(temp_dir)
            home = run_root / "home"
            evidence_file = run_root / "final.txt"
            (home / "skills" / "docs-audit").mkdir(parents=True)
            (home / "skills" / "docs-audit" / "SKILL.md").write_text("snapshot")
            evidence_file.write_text("preserve")

            self.assertTrue(runner.cleanup_run_home(home))
            self.assertFalse(home.exists())
            self.assertEqual("preserve", evidence_file.read_text())


if __name__ == "__main__":
    unittest.main()
