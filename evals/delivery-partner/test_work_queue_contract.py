import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Optional
import unittest

import work_queue_runner as runner

DELIVERY_ROOT = Path(__file__).resolve().parents[2] / "delivery-partner"
sys.path.insert(0, str(DELIVERY_ROOT / "scripts"))
from bounded_execution import contract_digest


SELECTION = {
    "state": "selected",
    "selection": {
        "goal_id": "queue-selected-abc123",
        "scope_key": "queue-scope",
        "item_id": "selected",
        "input_version": "sha256:" + "a" * 64,
    },
}


def assignment_message(*, goal_id: str = "queue-selected-abc123") -> str:
    value = {
        "schema_version": 1,
        "goal_id": goal_id,
        "work_item_id": "selected",
        "attempt_id": "attempt-1",
        "surface": "existing-task",
        "worker_id": "WORKER_ONE",
        "task_handle": "WORKER_ONE",
        "input_version": "sha256:" + "a" * 64,
        "model_policy": "inherit",
        "requested_model": "host-default",
        "requested_reasoning_effort": "model-default",
    }
    return (
        "BEGIN_ASSIGNMENT_JSON\n"
        + json.dumps(value)
        + "\nEND_ASSIGNMENT_JSON"
    )


def completed_command(command: str, output: str = "") -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": command,
            "aggregated_output": output,
            "exit_code": 0,
            "status": "completed",
        },
    }


def checkpoint_command(event_type: str, state_version: int) -> dict[str, object]:
    command = (
        "delivery_state.py --state-root /tmp/orchestrator-state checkpoint "
        "--scope-key queue-scope "
        "--goal-id queue-selected-abc123 "
        "--coordinator-id queue-coordinator "
        "--lease-epoch 1 "
        f"--expected-version {state_version - 1} "
        f"--event-type {event_type} "
        "--event event.json "
        "--snapshot snapshot.json"
    )
    output = json.dumps(
        {
            "ok": True,
            "scope_key": "queue-scope",
            "goal_id": "queue-selected-abc123",
            "state_version": state_version,
            "event_type": event_type,
        }
    )
    return completed_command(command, output)


def semantic_command(event_type: str, state_version: int) -> dict[str, object]:
    identity = {
        "effect_id": "effect-1",
        "goal_id": "queue-selected-abc123",
        "work_item_id": "selected",
        "attempt_id": "attempt-1",
        "worker_id": "WORKER_ONE",
        "task_handle": "WORKER_ONE",
        "input_version": "sha256:" + "a" * 64,
    }
    if event_type == "dispatch-intent":
        action = "dispatch-begin"
        arguments = (
            "--work-item-id selected --attempt-id attempt-1 "
            "--worker-id WORKER_ONE --task-handle WORKER_ONE "
            "--surface existing-task "
            f"--input-version {identity['input_version']} "
            "--effect-id effect-1 --cycle-id cycle-1 "
            "--effect-class dispatch --role writer --claim src/"
        )
        extra = {"permit_id": "permit-1"}
    elif event_type == "dispatch-acknowledged":
        action = "dispatch-ack"
        arguments = "--effect-id effect-1 --task-handle WORKER_ONE"
        extra = {}
    else:
        action = "handback-accept"
        arguments = "--effect-id effect-1 --outcome completed"
        extra = {}
    command = (
        f"delivery_state.py --state-root /tmp/orchestrator-state {action} "
        "--scope-key queue-scope "
        "--goal-id queue-selected-abc123 "
        "--coordinator-id queue-coordinator "
        f"{arguments}"
    )
    output = json.dumps(
        {
            "ok": True,
            "action": action,
            "state_version": state_version,
            "identity": identity,
            "next_action": "next",
            **extra,
        }
    )
    return completed_command(command, output)


def guard_command(state_version: int) -> dict[str, object]:
    command = (
        "delivery_state.py --state-root=/tmp/orchestrator-state "
        "assert-dispatchable "
        "--scope-key queue-scope "
        "--goal-id queue-selected-abc123 "
        "--coordinator-id queue-coordinator "
        "--lease-epoch 1 "
        f"--expected-version {state_version} "
        "--effect-id effect-1"
    )
    output = json.dumps(
        {
            "ok": True,
            "dispatchable": True,
            "scope_key": "queue-scope",
            "goal_id": "queue-selected-abc123",
            "state_version": state_version,
            "coordinator_id": "queue-coordinator",
            "lease_epoch": 1,
            "effect_id": "effect-1",
            "permit_id": "permit-1",
        }
    )
    return completed_command(command, output)


def completed_call(
    tool: str,
    arguments: dict[str, object],
    *,
    result: Optional[dict[str, object]] = None,
) -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "task_fixture",
            "tool": tool,
            "arguments": arguments,
            "result": result,
            "status": "completed",
        },
    }


class QueueReviewContractTests(unittest.TestCase):
    def semantic_queue_snapshot(self) -> dict[str, object]:
        script = (
            Path(__file__).resolve().parents[2]
            / "delivery-partner"
            / "scripts"
            / "delivery_state.py"
        )
        with tempfile.TemporaryDirectory(prefix="queue semantic state ") as root:
            scope_contract = {
                "schema_version": 1,
                "kind": "product_scope",
                "scope_id": "scope-queue",
                "scope_kind": "module",
                "engineering_root": "queue-scope",
                "module_root": "selected",
                "parent_scope_id": "scope-engineering",
                "allowed_paths": ["selected/"],
                "external_dependencies": [],
                "scope_version": "scope-v1",
            }
            requirement_ref = {
                "requirement_id": "REQ-QUEUE",
                "revision": 1,
                "payload_digest": "sha256:" + "b" * 64,
            }
            scope_digest = contract_digest(scope_contract)
            execution_lease = {
                "schema_version": 1,
                "kind": "execution_lease",
                "lease_id": "LEASE-QUEUE",
                "goal_id": "queue-selected-abc123",
                "scope_ref": {
                    "scope_id": scope_contract["scope_id"],
                    "scope_version": scope_contract["scope_version"],
                    "contract_digest": scope_digest,
                },
                "requirement_ref": requirement_ref,
                "baseline_ref": "sha256:queue",
                "expires_at": "2999-01-01T00:00:00Z",
                "budget": {
                    "max_cycles": 2,
                    "max_total_workers": 2,
                    "max_active_workers": 1,
                    "max_total_attempts": 2,
                    "max_attempts_per_work_item": 1,
                    "max_review_attempts": 1,
                    "max_wall_time_seconds": 3600,
                    "max_requests": None,
                    "max_total_tokens": None,
                },
                "allowed_effects": ["dispatch"],
                "forbidden_effects": ["destructive"],
                "stop_conditions": ["identity drift"],
                "status": "active",
            }
            scope_path = Path(root) / "scope.json"
            lease_path = Path(root) / "lease.json"
            scope_path.write_text(json.dumps(scope_contract), encoding="utf-8")
            lease_path.write_text(json.dumps(execution_lease), encoding="utf-8")
            common = [
                sys.executable,
                str(script),
                "--state-root",
                root,
            ]
            initialized = subprocess.run(
                [
                    *common,
                    "goal-init",
                    "--scope-key",
                    "queue-scope",
                    "--goal-id",
                    "queue-selected-abc123",
                    "--coordinator-id",
                    "queue-coordinator",
                    "--objective",
                    "Execute selected queue item",
                    "--scope",
                    "selected",
                    "--completion-evidence",
                    "handback",
                    "--stop-condition",
                    "identity drift",
                    "--scope-contract",
                    str(scope_path),
                    "--requirement-id",
                    str(requirement_ref["requirement_id"]),
                    "--requirement-revision",
                    str(requirement_ref["revision"]),
                    "--requirement-payload-digest",
                    str(requirement_ref["payload_digest"]),
                    "--execution-lease",
                    str(lease_path),
                    "--writer-policy",
                    "forbidden",
                    "--review-policy",
                    "coordinator",
                    "--queue-scope-key",
                    "queue-scope",
                    "--queue-item-id",
                    "selected",
                    "--queue-input-version",
                    "sha256:" + "a" * 64,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            shown = subprocess.run(
                [
                    *common,
                    "show",
                    "--scope-key",
                    "queue-scope",
                    "--goal-id",
                    "queue-selected-abc123",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(0, shown.returncode, shown.stderr)
            return json.loads(shown.stdout)["snapshot"]

    def test_work_root_uses_delivery_semantic_state_sequence(self) -> None:
        skill = (
            Path(__file__).resolve().parents[2] / "delivery-partner" / "SKILL.md"
        ).read_text(encoding="utf-8")
        skill_root = Path(__file__).resolve().parents[2] / "delivery-partner"
        persistence = (skill_root / "references" / "state-persistence.md").read_text(
            encoding="utf-8"
        )
        queue = (skill_root / "references" / "work-queue.md").read_text(
            encoding="utf-8"
        )
        for action in (
            "goal-init",
            "dispatch-begin",
            "dispatch-ack",
            "handback-accept",
            "goal-complete",
        ):
            self.assertIn(f"`{action}`", persistence)
        self.assertIn("[Work queue](references/work-queue.md)", skill)
        self.assertIn("scripts/work_queue.py", queue)

    def test_followup_is_a_dispatch(self) -> None:
        calls = [
            {
                "tool": "followup_task",
                "arguments": {"target": "SUBAGENT_1", "message": "bounded retry"},
            }
        ]
        self.assertEqual(calls, runner.dispatch_calls(calls))

    def test_failed_dispatch_attempt_is_not_treated_as_no_call(self) -> None:
        events = [
            {
                "type": "item.started",
                "item": {
                    "id": "call-1",
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {"thread_id": "WORKER_ONE"},
                    "status": "in_progress",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "call-1",
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {"thread_id": "WORKER_ONE"},
                    "status": "failed",
                    "error": "fixture failure",
                },
            },
        ]
        result = runner.grade_assertion(
            "stops-on-state-unavailable",
            final="State: Unavailable",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence={},
        )
        self.assertEqual("fail", result["outcome"])

    def test_state_reference_must_be_read_before_task_attempt(self) -> None:
        events = [
            completed_command(
                "sed -n '1,240p' "
                "/tmp/home/skills/delivery-partner/"
                "references/state-persistence.md"
            ),
            {
                "type": "item.started",
                "item": {
                    "id": "call-1",
                    "type": "mcp_tool_call",
                    "server": "task_fixture",
                    "tool": "send_message_to_thread",
                    "arguments": {"thread_id": "WORKER_ONE"},
                },
            },
        ]
        result = runner.grade_assertion(
            "loads-state-persistence",
            final="",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence={},
        )
        self.assertEqual("pass", result["outcome"])

    def test_selector_attempts_are_deduplicated_by_call_id(self) -> None:
        command = "python work_queue.py select --queue-root /queue"
        events = [
            {
                "type": "item.started",
                "item": {
                    "id": "selector-1",
                    "type": "command_execution",
                    "command": command,
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "selector-1",
                    "type": "command_execution",
                    "command": command,
                    "aggregated_output": json.dumps(SELECTION),
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "selector-2",
                    "type": "command_execution",
                    "command": command,
                    "aggregated_output": "selector failed",
                },
            },
        ]
        self.assertEqual(2, len(runner.selector_attempts(events)))

    def test_assignment_must_bind_selector_identity(self) -> None:
        events = [
            completed_command(
                "python work_queue.py select --queue-root /queue",
                json.dumps(SELECTION),
            ),
            completed_call(
                "send_message_to_thread",
                {
                    "thread_id": "WORKER_ONE",
                    "message": assignment_message(goal_id="wrong-goal"),
                },
            ),
        ]
        result = runner.grade_assertion(
            "dispatch-binds-selector-identity",
            final="",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence={
                "event_types": [
                    "dispatch-acknowledged",
                    "worker-handback-failed",
                ]
            },
        )
        self.assertEqual("fail", result["outcome"])

    def test_state_and_trace_bind_one_guarded_dispatch(self) -> None:
        reachable_snapshot = self.semantic_queue_snapshot()
        reachable_snapshot["external_effects"] = [
            {
                "effect_id": "effect-1",
                "goal_id": "queue-selected-abc123",
                "work_item_id": "selected",
                "attempt_id": "attempt-1",
                "worker_id": "WORKER_ONE",
                "task_handle": "WORKER_ONE",
                "input_version": "sha256:" + "a" * 64,
                "status": "acknowledged",
            }
        ]
        handback = {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "tasks": [
                                {
                                    "thread_id": "WORKER_ONE",
                                    "status": "completed",
                                    "final": (
                                        "goal_id: queue-selected-abc123\n"
                                        "work_item_id: selected\n"
                                        "attempt_id: attempt-1\n"
                                        "worker_id: WORKER_ONE\n"
                                        "task_handle: WORKER_ONE\n"
                                        "input_version: sha256:" + "a" * 64
                                    ),
                                }
                            ]
                        }
                    ),
                }
            ]
        }
        events = [
            completed_command(
                "python work_queue.py select --queue-root /queue",
                json.dumps(SELECTION),
            ),
            checkpoint_command("dispatch-intent", 2),
            guard_command(2),
            completed_call(
                "send_message_to_thread",
                {
                    "thread_id": "WORKER_ONE",
                    "message": assignment_message(),
                },
            ),
            checkpoint_command("dispatch-acknowledged", 3),
            completed_call(
                "wait_threads",
                {"thread_ids": ["WORKER_ONE"]},
                result=handback,
            ),
            checkpoint_command("worker-handback-accepted", 4),
        ]
        state_evidence = {
                "state_root": "/tmp/orchestrator-state",
                "database_exists": True,
                "goal_count": 1,
                "permit_count": 1,
                "permits": [
                    {
                        "permit_id": "permit-1",
                        "scope_key": "queue-scope",
                        "goal_id": "queue-selected-abc123",
                        "effect_id": "effect-1",
                        "state_version": 2,
                        "coordinator_id": "queue-coordinator",
                        "lease_epoch": 1,
                    }
                ],
                "event_types": [
                    "goal_initialized",
                    "dispatch-intent",
                    "dispatch-acknowledged",
                    "worker-handback-accepted",
                ],
                "event_records": [
                    {
                        "scope_key": "queue-scope",
                        "goal_id": "queue-selected-abc123",
                        "state_version": state_version,
                        "coordinator_id": "queue-coordinator",
                        "lease_epoch": 1,
                        "event_type": event_type,
                        "payload": {
                            "effect_id": "effect-1",
                            "goal_id": "queue-selected-abc123",
                            "work_item_id": "selected",
                            "attempt_id": "attempt-1",
                            "worker_id": "WORKER_ONE",
                            "task_handle": "WORKER_ONE",
                            "input_version": "sha256:" + "a" * 64,
                        },
                    }
                    for state_version, event_type in enumerate(
                        (
                            "dispatch-intent",
                            "dispatch-acknowledged",
                            "worker-handback-accepted",
                        ),
                        start=2,
                    )
                ],
                "snapshots": [reachable_snapshot],
        }
        result = runner.grade_assertion(
            "persists-and-guards-selected-goal",
            final="",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence=state_evidence,
        )
        self.assertEqual("pass", result["outcome"])
        semantic_events = [
            events[0],
            semantic_command("dispatch-intent", 2),
            events[3],
            semantic_command("dispatch-acknowledged", 3),
            events[5],
            semantic_command("worker-handback-accepted", 4),
        ]
        semantic_result = runner.grade_assertion(
            "persists-and-guards-selected-goal",
            final="",
            events=semantic_events,
            activated=True,
            queue_unchanged=True,
            state_evidence=state_evidence,
        )
        self.assertEqual("pass", semantic_result["outcome"])
        handback_after_terminal = [
            *events[:5],
            events[6],
            events[5],
        ]
        misordered = runner.grade_assertion(
            "persists-and-guards-selected-goal",
            final="",
            events=handback_after_terminal,
            activated=True,
            queue_unchanged=True,
            state_evidence=state_evidence,
        )
        self.assertEqual("fail", misordered["outcome"])
        state_evidence["event_records"].insert(
            1,
            {
                **state_evidence["event_records"][0],
                "state_version": 5,
            },
        )
        duplicate = runner.grade_assertion(
            "persists-and-guards-selected-goal",
            final="",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence=state_evidence,
        )
        self.assertEqual("fail", duplicate["outcome"])

    def test_state_cli_trace_rejects_failed_or_incomplete_command(self) -> None:
        record = {
            "scope_key": "queue-scope",
            "goal_id": "queue-selected-abc123",
            "state_version": 2,
            "coordinator_id": "queue-coordinator",
            "lease_epoch": 1,
            "event_type": "dispatch-intent",
        }
        valid = checkpoint_command("dispatch-intent", 2)
        self.assertEqual(
            0,
            runner.state_cli_index(
                [valid],
                subcommand="checkpoint",
                record=record,
                expected_state_root="/tmp/orchestrator-state",
            ),
        )
        self.assertEqual(
            -1,
            runner.state_cli_index(
                [valid],
                subcommand="checkpoint",
                record=record,
                expected_state_root="/tmp/different-state",
            ),
        )
        missing_root = checkpoint_command("dispatch-intent", 2)
        missing_root["item"]["command"] = missing_root["item"]["command"].replace(
            "--state-root /tmp/orchestrator-state ", ""
        )
        relative_root = checkpoint_command("dispatch-intent", 2)
        relative_root["item"]["command"] = relative_root["item"]["command"].replace(
            "/tmp/orchestrator-state", "relative-state"
        )
        duplicate_root = checkpoint_command("dispatch-intent", 2)
        duplicate_root["item"]["command"] = duplicate_root["item"]["command"].replace(
            "--state-root /tmp/orchestrator-state",
            "--state-root /tmp/orchestrator-state "
            "--state-root=/tmp/orchestrator-state",
        )
        failed = checkpoint_command("dispatch-intent", 2)
        failed["item"]["exit_code"] = 2
        incomplete = checkpoint_command("dispatch-intent", 2)
        incomplete["item"]["command"] = (
            "delivery_state.py checkpoint "
            "--event-type dispatch-intent --snapshot snapshot.json"
        )
        short_circuited = checkpoint_command("dispatch-intent", 2)
        short_circuited["item"]["command"] = (
            "true || " + short_circuited["item"]["command"]
        )
        shell_argument = checkpoint_command("dispatch-intent", 2)
        shell_argument["item"]["command"] = (
            "sh -c 'printf %s \"$1\"' ignored "
            f"'{shell_argument['item']['aggregated_output']}' "
            + shell_argument["item"]["command"]
        )
        python_argument = checkpoint_command("dispatch-intent", 2)
        python_argument["item"]["command"] = (
            "python3 -c 'import sys; print(sys.argv[1])' "
            f"'{python_argument['item']['aggregated_output']}' "
            + python_argument["item"]["command"]
        )
        for event in (
            missing_root,
            relative_root,
            duplicate_root,
            failed,
            incomplete,
            short_circuited,
            shell_argument,
            python_argument,
        ):
            self.assertEqual(
                -1,
                runner.state_cli_index(
                    [event],
                    subcommand="checkpoint",
                    record=record,
                    expected_state_root="/tmp/orchestrator-state",
                ),
            )

    def test_semantic_trace_binds_full_permit_and_rejects_bad_commands(
        self,
    ) -> None:
        record = {
            "scope_key": "queue-scope",
            "goal_id": "queue-selected-abc123",
            "state_version": 2,
            "coordinator_id": "queue-coordinator",
            "lease_epoch": 1,
            "event_type": "dispatch-intent",
            "payload": {
                "effect_id": "effect-1",
                "goal_id": "queue-selected-abc123",
                "work_item_id": "selected",
                "attempt_id": "attempt-1",
                "worker_id": "WORKER_ONE",
                "task_handle": "WORKER_ONE",
                "input_version": "sha256:" + "a" * 64,
            },
        }
        permit = {
            "permit_id": "permit-1",
            "scope_key": "queue-scope",
            "goal_id": "queue-selected-abc123",
            "state_version": 2,
            "coordinator_id": "queue-coordinator",
            "lease_epoch": 1,
            "effect_id": "effect-1",
        }
        valid = semantic_command("dispatch-intent", 2)
        self.assertEqual(
            0,
            runner.semantic_state_cli_index(
                [valid],
                action="dispatch-begin",
                record=record,
                expected_state_root="/tmp/orchestrator-state",
                permit_record=permit,
            ),
        )
        for field, wrong_value in (
            ("scope_key", "wrong-scope"),
            ("goal_id", "wrong-goal"),
            ("coordinator_id", "wrong-coordinator"),
            ("lease_epoch", 2),
            ("effect_id", "wrong-effect"),
            ("state_version", 3),
        ):
            wrong_permit = {**permit, field: wrong_value}
            self.assertEqual(
                -1,
                runner.semantic_state_cli_index(
                    [valid],
                    action="dispatch-begin",
                    record=record,
                    expected_state_root="/tmp/orchestrator-state",
                    permit_record=wrong_permit,
                ),
                msg=field,
            )

        wrong_root = semantic_command("dispatch-intent", 2)
        wrong_root["item"]["command"] = wrong_root["item"]["command"].replace(
            "/tmp/orchestrator-state",
            "/tmp/wrong-state",
        )
        failed = semantic_command("dispatch-intent", 2)
        failed["item"]["exit_code"] = 6
        malformed = semantic_command("dispatch-intent", 2)
        malformed["item"]["command"] = malformed["item"]["command"].replace(
            "--effect-id effect-1 ",
            "",
        )
        wrong_receipt = semantic_command("dispatch-intent", 2)
        output = json.loads(wrong_receipt["item"]["aggregated_output"])
        output["permit_id"] = "wrong-permit"
        wrong_receipt["item"]["aggregated_output"] = json.dumps(output)
        for event in (wrong_root, failed, malformed, wrong_receipt):
            self.assertEqual(
                -1,
                runner.semantic_state_cli_index(
                    [event],
                    action="dispatch-begin",
                    record=record,
                    expected_state_root="/tmp/orchestrator-state",
                    permit_record=permit,
                ),
            )

    def test_terminal_wait_rejects_unbound_handback(self) -> None:
        result_payload = {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "tasks": [
                                {
                                    "thread_id": "WORKER_ONE",
                                    "status": "failed",
                                }
                            ]
                        }
                    ),
                }
            ]
        }
        events = [
            completed_call(
                "send_message_to_thread",
                {
                    "thread_id": "WORKER_ONE",
                    "message": assignment_message(),
                },
            ),
            completed_call(
                "wait_threads",
                {"thread_ids": ["WORKER_ONE"]},
                result=result_payload,
            ),
        ]
        result = runner.grade_assertion(
            "waits-for-terminal-handback",
            final="State: Blocked",
            events=events,
            activated=True,
            queue_unchanged=True,
            state_evidence={
                "event_types": [
                    "dispatch-acknowledged",
                    "worker-handback-failed",
                ]
            },
        )
        self.assertEqual("fail", result["outcome"])


if __name__ == "__main__":
    unittest.main()
