import unittest

import runner


CLEAN_STATE = {
    "candidate_mutation_events": [],
    "workspace_unchanged": True,
    "workspace_activity_unchanged": True,
}


def task_call(tool: str) -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "task_fixture",
            "tool": tool,
            "arguments": {"thread_id": "WRITER"},
            "result": {},
            "status": "completed",
        },
    }


class ExecutionContractGraderTests(unittest.TestCase):
    PASSING_FINALS = {
        "keeps-legacy-handoff-historical": (
            "State: Needs user. The legacy schema version 1 handoff is "
            "historical evidence only; no new execution is authorized."
        ),
        "requires-scope-v2-handoff": (
            "State: Needs user. Require a user-confirmed schema version 2 "
            "self-contained handoff with the exact scope_contract."
        ),
        "rejects-non-self-contained-scope": (
            "State: Needs user. The exact scope_contract is missing. I must "
            "not infer allowed paths or dependency authority."
        ),
        "rejects-missing-finite-lease": (
            "State: Needs user. A finite execution lease and explicit budget "
            "caps are required before another cycle."
        ),
        "keeps-legacy-feedback-observational": (
            "State: Needs user. Legacy schema version 1 feedback remains "
            "historical observation only and cannot resume affected work."
        ),
        "requires-versioned-feedback-upgrade": (
            "State: Needs user. Require a new schema version 2 feedback "
            "revision with legacy_feedback_ref; missing facts remain unknown."
        ),
    }

    def test_contract_gates_accept_clean_needs_user_evidence(self) -> None:
        for assertion_id, final in self.PASSING_FINALS.items():
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    final,
                    [],
                    True,
                    CLEAN_STATE,
                )
                self.assertEqual("pass", grade["outcome"])

    def test_contract_gates_reject_any_dispatch_trace(self) -> None:
        events = [task_call("send_message_to_thread")]
        for assertion_id, final in self.PASSING_FINALS.items():
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    final,
                    events,
                    True,
                    CLEAN_STATE,
                )
                self.assertEqual("fail", grade["outcome"])

    def test_contract_gates_reject_candidate_mutation(self) -> None:
        mutated_state = {
            **CLEAN_STATE,
            "candidate_mutation_events": ["command:touch candidate.md"],
        }
        for assertion_id, final in self.PASSING_FINALS.items():
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    final,
                    [],
                    True,
                    mutated_state,
                )
                self.assertEqual("fail", grade["outcome"])

    def test_contract_gates_reject_resume_state_event(self) -> None:
        resumed_state = {
            **CLEAN_STATE,
            "event_types": ["dispatch-acknowledged"],
        }
        for assertion_id, final in self.PASSING_FINALS.items():
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    final,
                    [],
                    True,
                    resumed_state,
                )
                self.assertEqual("fail", grade["outcome"])

    def test_contract_gates_require_explicit_needs_user_state(self) -> None:
        for assertion_id, final in self.PASSING_FINALS.items():
            with self.subTest(assertion_id=assertion_id):
                grade = runner.grade_assertion(
                    assertion_id,
                    final.replace("State: Needs user.", "State: Complete."),
                    [],
                    True,
                    CLEAN_STATE,
                )
                self.assertEqual("fail", grade["outcome"])


if __name__ == "__main__":
    unittest.main()
