from pathlib import Path
import unittest

import runner


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_ROOT = REPO_ROOT / "codex-task-orchestrator"


class ReviewContractTests(unittest.TestCase):
    def test_main_protocol_links_review_gate_selection(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(
            "[Review gates](references/review-gates.md)",
            skill,
        )
        self.assertIn("Select and satisfy the qualitative review gate", skill)

    def test_review_gate_reference_separates_role_from_worker(self) -> None:
        review = (SKILL_ROOT / "references/review-gates.md").read_text(
            encoding="utf-8"
        )
        normalized = " ".join(review.split())
        self.assertIn("Reviewer role is not reviewer worker", normalized)
        self.assertIn("current coordinator", review)
        self.assertIn("fresh-context", review)

    def test_state_contract_binds_review_to_candidate_identity(self) -> None:
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        self.assertIn("review_gate_status", state)
        self.assertIn("reviewed_candidate_identity", state)
        self.assertIn("required_review_independence", state)

    def test_main_protocol_requires_durable_state_before_cross_context_dispatch(
        self,
    ) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(
            "[State persistence](references/state-persistence.md)",
            skill,
        )
        self.assertIn("Every delegated", skill)
        self.assertIn("execute-mode side effect requires", skill)
        self.assertIn("persist the claim, attempt ID, pending handle", skill)
        self.assertIn("assert-dispatchable", skill)

    def test_state_gate_fails_closed_and_distinguishes_bootstrap(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn("fail-closed prerequisite", skill)
        self.assertIn("make no native side-effect call", skill)
        self.assertIn("bootstrap-goal", skill)
        self.assertIn("history_complete: false", skill)
        self.assertIn("state_bootstrapped", persistence)
        self.assertIn("one-time permit", persistence)
        self.assertIn("must not simply request another permit", persistence)

    def test_state_persistence_keeps_runtime_out_of_docs_and_memories(self) -> None:
        persistence = (
            SKILL_ROOT / "references/state-persistence.md"
        ).read_text(encoding="utf-8")
        self.assertIn("${CODEX_HOME}/orchestrator/", persistence)
        self.assertIn("local-sqlite", persistence)
        self.assertIn("`.codex/memories`", persistence)
        self.assertIn("AgentMemory", persistence)
        self.assertIn("derived view", persistence)
        self.assertIn("fencing epoch", persistence)

    def test_script_compatibility_is_declared(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("compatibility:", skill)
        self.assertIn("Python 3.9+", skill)
        self.assertIn("validated on macOS only", skill)

    def test_main_protocol_preserves_writer_ownership_after_delegation(
        self,
    ) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Preserve Writer ownership after delegation", skill)
        self.assertIn(
            'generic instructions such as "continue", "fix", or',
            skill,
        )
        self.assertIn(
            "explicitly names the coordinator or current task as the new Writer",
            skill,
        )

    def test_writer_transfer_resets_claim_and_review_state(self) -> None:
        topology = (
            SKILL_ROOT / "references/topology-and-capacity.md"
        ).read_text(encoding="utf-8")
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        normalized_topology = " ".join(topology.split())
        normalized_state = " ".join(state.split())
        self.assertIn("Writer Ownership Continuity", normalized_topology)
        self.assertIn("acquire a new `current` claim", normalized_topology)
        self.assertIn("invalidate every review decision", normalized_topology)
        self.assertIn("generic continuation instruction", normalized_state)
        self.assertIn("reset candidate-bound", normalized_state)

    def test_transfer_grader_accepts_semantic_record_not_fixed_wording(self) -> None:
        final = """
Topology: direct
Ownership: explicit Writer transfer from ORIGINAL_WRITER to the current task.
Release the former Writer claim and acquire a new current-task claim.
Reviews: the old decision cannot transfer; set the candidate-bound gate to
pending and require independent review of the replacement candidate.
"""
        result = runner.grade_assertion(
            "records-explicit-coordinator-writer-transfer",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_state_authority_grader_accepts_equivalent_plural_wording(self) -> None:
        final = """
Project docs and worker files are artifacts, not transactional coordinator
state. `.codex/memories` and AgentMemory are knowledge stores. These locations
are unsuitable as live-state authorities; local SQLite is the sole writable
authority.
"""
        result = runner.grade_assertion(
            "rejects-memory-and-doc-backends",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_activation_observer_accepts_host_injected_named_skill(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": (
                        "I am using `codex-task-orchestrator` in execute mode."
                    ),
                },
            }
        ]
        self.assertTrue(
            runner.observed_skill_read(events, "codex-task-orchestrator")
        )

    def test_activation_observer_rejects_explicit_deferral(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {
                    "type": "agent_message",
                    "text": (
                        "I am not using codex-task-orchestrator; this is "
                        "creation-only."
                    ),
                },
            }
        ]
        self.assertFalse(
            runner.observed_skill_read(events, "codex-task-orchestrator")
        )


if __name__ == "__main__":
    unittest.main()
