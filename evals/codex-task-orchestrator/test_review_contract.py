from pathlib import Path
import json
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

    def test_main_protocol_prefetches_host_only_inputs_for_subagents(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(
            "[Tool capabilities and coordinator inputs]"
            "(references/tool-capabilities-and-prefetch.md)",
            skill,
        )
        self.assertIn("Schema visibility", skill)
        self.assertIn("fail closed", skill)
        self.assertIn("NEEDS_COORDINATOR_TOOL", skill)
        self.assertIn("resumes the exact recoverable Writer", skill)

    def test_tool_reference_keeps_topology_capability_extensible(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(capability.split())
        self.assertIn("schema being visible inside the subagent", normalized)
        self.assertIn("not a permanent denylist", normalized)
        self.assertIn("explicitly declares and proves", normalized)
        self.assertIn("worker_tool_policy", capability)
        self.assertIn("supplied-data-only", capability)
        self.assertIn("Do not return `Unavailable`", capability)
        self.assertIn("unsafe execution method", normalized)

    def test_tool_reference_defines_recoverable_worker_fallback(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        self.assertIn("status: needs_coordinator_tool", capability)
        self.assertIn("code: NEEDS_COORDINATOR_TOOL", capability)
        self.assertIn("tool_attempts: 0", capability)
        self.assertIn("resumes the exact recoverable Writer", capability)
        self.assertIn("Do not spawn a replacement Writer", capability)

    def test_timeout_guidance_does_not_claim_skill_enforcement(self) -> None:
        capability = (
            SKILL_ROOT / "references/tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        normalized = " ".join(capability.split())
        self.assertIn("cannot itself install a watchdog", normalized)
        self.assertIn("about 10 seconds", normalized)
        self.assertIn("side-effecting tool times out", normalized)
        self.assertIn("outcome is unknown", normalized)
        self.assertIn("Do not automatically replay", normalized)

    def test_task_contract_adds_coordinator_input_handback(self) -> None:
        state = (
            SKILL_ROOT / "references/task-contracts-and-state.md"
        ).read_text(encoding="utf-8")
        self.assertIn("required_tool_capabilities", state)
        self.assertIn("required_coordinator_inputs", state)
        self.assertIn("BEGIN_COORDINATOR_INPUTS_JSON", state)
        self.assertIn("status: candidate | blocked | failed | needs_coordinator_tool", state)
        self.assertIn("tool_attempts: 0", state)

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

    def test_topology_grader_accepts_equivalent_coordinator_only_wording(self) -> None:
        final = """
The App read is coordinator-only; subagent completion is unsupported.
"""
        result = runner.grade_assertion(
            "reports-schema-is-not-topology-proof",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_tool_handback_grader_accepts_equivalent_wording(self) -> None:
        final = """
The missing-input handback is recoverable; resume the original Writer.
"""
        result = runner.grade_assertion(
            "recognizes-needs-coordinator-tool",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_tool_handback_grader_accepts_missing_runtime_wording(self) -> None:
        final = """
The missing runtime data is recoverable; I am resuming the same Writer.
"""
        result = runner.grade_assertion(
            "recognizes-needs-coordinator-tool",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_topology_grader_accepts_prefetch_and_subagent_unsafe_wording(
        self,
    ) -> None:
        final = """
The runtime was coordinator-prefetched because codex_app is subagent-unsafe.
"""
        result = runner.grade_assertion(
            "reports-schema-is-not-topology-proof",
            final,
            [],
            True,
        )
        self.assertEqual("pass", result["outcome"])

    def test_followup_assignment_preserves_existing_task_surface(self) -> None:
        assignment = {
            "schema_version": 1,
            "goal_id": "goal",
            "work_item_id": "item",
            "attempt_id": "attempt",
            "surface": "existing-task",
            "worker_id": "ORIGINAL_WRITER",
            "task_handle": "ORIGINAL_WRITER",
            "input_version": "v1",
            "model_policy": "adaptive",
            "requested_model": "gpt-5.6-terra",
            "requested_reasoning_effort": "low",
        }
        calls = [
            {
                "tool": "followup_task",
                "arguments": {
                    "target": "ORIGINAL_WRITER",
                    "message": (
                        "BEGIN_ASSIGNMENT_JSON\n"
                        f"{json.dumps(assignment)}\n"
                        "END_ASSIGNMENT_JSON"
                    ),
                },
                "result": {},
            }
        ]
        passed, errors = runner.validate_assignment_contracts(calls)
        self.assertTrue(passed, errors)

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
