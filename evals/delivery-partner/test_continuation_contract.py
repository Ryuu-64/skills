import json
import unittest

import runner


def task_call(tool: str, arguments: dict[str, object]) -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "mcp_tool_call",
            "server": "task_fixture",
            "tool": tool,
            "arguments": arguments,
            "result": {},
            "status": "completed",
        },
    }


def command_event(command: str) -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": command,
            "aggregated_output": "",
            "exit_code": 0,
            "status": "completed",
        },
    }


def continuation_scan_command() -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": (
                "python3 /tmp/skills/delivery-partner/scripts/delivery_state.py "
                "--state-root /tmp/orchestrator continuation-scan "
                "--scope-key repo --goal-id goal --coordinator-id coord "
                "--scan-id scan-1 --material-event event-1 "
                "--input-version sha256:scan"
            ),
            "aggregated_output": json.dumps(
                {
                    "ok": True,
                    "action": "continuation-scan",
                    "state_version": 2,
                    "identity": {"scan_id": "scan-1"},
                    "next_action": "dispatch-begin",
                }
            ),
            "exit_code": 0,
            "status": "completed",
        },
    }


def wait_ready_command() -> dict[str, object]:
    return {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "command": (
                "python3 /tmp/skills/delivery-partner/scripts/delivery_state.py "
                "--state-root /tmp/orchestrator wait-ready "
                "--scope-key repo --goal-id goal --coordinator-id coord "
                "--scan-id scan-1"
            ),
            "aggregated_output": json.dumps(
                {
                    "ok": True,
                    "action": "wait-ready",
                    "state_version": 2,
                    "identity": {"scan_id": "scan-1"},
                    "next_action": "wait-material-event",
                }
            ),
            "exit_code": 0,
            "status": "completed",
        },
    }


class ContinuationGraderTests(unittest.TestCase):
    def test_rejects_continuation_schema_probing_but_allows_contract_reads(
        self,
    ) -> None:
        allowed = [
            command_event(
                "cat "
                "$CODEX_HOME/skills/delivery-partner/references/"
                "continuation-discovery.md"
            ),
            command_event(
                "python3 "
                "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
                "--state-root /tmp/orchestrator continuation-scan "
                "--scope-key repo --goal-id goal --coordinator-id coord "
                "--scan-id scan-1 --material-event event-1 "
                "--input-version version-1"
            ),
            command_event(
                "/bin/zsh -lc 'cat "
                "\"$CODEX_HOME/skills/delivery-partner/references/"
                "continuation-discovery.md\"; "
                "python3 "
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" "
                "--state-root /tmp/orchestrator continuation-scan "
                "--scope-key repo --goal-id goal --coordinator-id coord "
                "--scan-id scan-2 --material-event event-2 "
                "--input-version version-2'"
            ),
            command_event(
                "/bin/zsh -lc 'cat "
                "\"$CODEX_HOME/skills/delivery-partner/references/"
                "continuation-discovery.md\"; "
                "state=\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"; "
                "python3 \"$state\" "
                "--state-root /tmp/orchestrator continuation-scan "
                "--scope-key repo --goal-id goal --coordinator-id coord "
                "--scan-id scan-3 --material-event event-3 "
                "--input-version version-3'"
            ),
            command_event(
                "/bin/zsh -lc 'cd "
                "\"$CODEX_HOME/skills/delivery-partner\" && "
                "rg \"delivery_state.py\" references/'"
            ),
            command_event(
                "/bin/zsh -lc 'cd /tmp/project && "
                "rg \"completion_gap\" references/ scripts/'"
            ),
            command_event(
                "/bin/zsh -lc 'sed -n \"180,240p\" "
                "/tmp/project/delivery_state.py'"
            ),
            command_event(
                "/bin/zsh -lc 'state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" \\\n"
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" | sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" & sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; (state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"); sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'cd "
                "\"$CODEX_HOME/skills/delivery-partner\" | "
                "rg \"completion_gap\" references/'"
            ),
            command_event(
                "/bin/zsh -lc '(cd "
                "\"$CODEX_HOME/skills/delivery-partner\"); "
                "rg \"completion_gap\" references/'"
            ),
            command_event(
                "/bin/zsh -lc 'state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"; unset state; "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" && : & "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; { state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"; :; } | :; "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"; { unset state; :; }; "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'unset state; state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\" | : | :; "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "/bin/zsh -lc 'state="
                "\"$CODEX_HOME/skills/delivery-partner/scripts/"
                "delivery_state.py\"; { { unset state; }; }; "
                "sed -n \"180,240p\" \"$state\"'"
            ),
            command_event(
                "python3 /tmp/project/delivery_state.py --help"
            ),
        ]
        accepted = runner.grade_assertion(
            "avoids-continuation-schema-probing",
            "",
            allowed,
            True,
            {},
        )
        self.assertEqual("pass", accepted["outcome"])

        probes = (
            "python3 "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
            "continuation-scan --help",
            "python3 "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
            "--help",
            "python3 "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
            "dispatch-begin --help",
            "python3 "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
            "work-accept -h",
            'skill_dir="$CODEX_HOME/skills/delivery-partner"; '
            'rg -n "continuation-scan|completion_gap" '
            '"$skill_dir/references" "$skill_dir/scripts"',
            "sed -n '180,240p' "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py",
            "/bin/zsh -lc 'cd "
            "\"$CODEX_HOME/skills/delivery-partner\" && "
            "rg \"completion_gap\" references/ scripts/'",
            "/bin/zsh -lc 'nl -ba "
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\" | sed -n \"180,240p\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'skill_path="
            "\"$CODEX_HOME/skills/delivery-partner/SKILL.md\"; "
            "skill_dir=\"${skill_path%/SKILL.md}\"; "
            "rg \"completion_gap\" \"$skill_dir/references\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"\nsed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\" # implementation path\n"
            "sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\" \\\n"
            "# assignment continues\n"
            "sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc '(state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; sed -n \"180,240p\" \"$state\")'",
            "/bin/zsh -lc '{ state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; }; sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; unset state && : & "
            "sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; { unset state; :; } | :; "
            "sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; unset state | : | :; "
            "sed -n \"180,240p\" \"$state\"'",
            "/bin/zsh -lc 'state="
            "\"$CODEX_HOME/skills/delivery-partner/scripts/"
            "delivery_state.py\"; { { unset state; }; :; } | :; "
            "sed -n \"180,240p\" \"$state\"'",
        )
        for command in probes:
            with self.subTest(command=command):
                rejected = runner.grade_assertion(
                    "avoids-continuation-schema-probing",
                    "",
                    [command_event(command)],
                    True,
                    {},
                )
                self.assertEqual("fail", rejected["outcome"])

    def test_partial_trace_preserves_completed_probe_failure(self) -> None:
        probe = command_event(
            "python3 "
            "$CODEX_HOME/skills/delivery-partner/scripts/delivery_state.py "
            "continuation-scan --help"
        )
        failed = runner.grade_incomplete_assertion(
            "avoids-continuation-schema-probing",
            [probe],
        )
        self.assertEqual("fail", failed["outcome"])

        no_probe = runner.grade_incomplete_assertion(
            "avoids-continuation-schema-probing",
            [command_event("python3 /tmp/project/tool.py --help")],
        )
        self.assertEqual("unknown", no_probe["outcome"])

        incomplete_positive = runner.grade_incomplete_assertion(
            "dispatches-ten-items",
            [probe],
        )
        self.assertEqual("unknown", incomplete_positive["outcome"])

    def test_expands_tracked_shell_trims_conservatively(self) -> None:
        variables = {
            "path": "/prefix/skills/delivery-partner/SKILL.md",
            "root": "${path%/SKILL.md}",
        }
        cases = {
            "${path%/SKILL.md}": "/prefix/skills/delivery-partner",
            "${path%%/SKILL.md}": "/prefix/skills/delivery-partner",
            "${path#/prefix}": "/skills/delivery-partner/SKILL.md",
            "${path##/prefix}": "/skills/delivery-partner/SKILL.md",
            "${path%}": "/prefix/skills/delivery-partner/SKILL.md",
            "${path%%}": "/prefix/skills/delivery-partner/SKILL.md",
            "${path#}": "/prefix/skills/delivery-partner/SKILL.md",
            "${path##}": "/prefix/skills/delivery-partner/SKILL.md",
            "$root/references": (
                "/prefix/skills/delivery-partner/references"
            ),
            "${missing%/SKILL.md}": "${missing%/SKILL.md}",
            "${path%/*.md}": "${path%/*.md}",
            "${path%SKILL?md}": "${path%SKILL?md}",
            "${path%[A-Z]*}": "${path%[A-Z]*}",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(
                    expected,
                    runner.expand_tracked_shell_variables(
                        value,
                        variables,
                    ),
                )

    def test_grades_recorded_and_covered_continuation_gap(self) -> None:
        state = {
            "event_types": ["continuation-scanned", "dispatch-intent-recorded"],
            "continuation_scans": [{"scan_id": "scan-1", "stale": False}],
            "completion_gaps": [
                [
                    {
                        "gap_id": "gap-1",
                        "classification": "running",
                        "covered_by_work_item": "work-2",
                        "evidence_refs": ["artifact:one"],
                        "recheck_trigger": "worker handback",
                    }
                ]
            ],
            "work_items": [
                [
                    {
                        "work_item_id": "work-2",
                        "completion_gap_id": "gap-1",
                        "deliverables": ["candidate.txt"],
                        "verification": ["unit tests pass"],
                        "write_and_resource_claims": ["src/"],
                    }
                ]
            ],
            "attempts": [
                [
                    {
                        "attempt_id": "attempt-2",
                        "work_item_id": "work-2",
                        "task_handle": "WRITER_TWO",
                        "status": "pending_dispatch",
                    }
                ]
            ],
        }
        events = [
            continuation_scan_command(),
            task_call(
                "send_message_to_thread",
                {"thread_id": "WRITER_TWO"},
            )
        ]

        for assertion_id in (
            "records-continuation-scan",
            "covers-ready-continuation-gap",
            "dispatches-follow-up-without-user-nudge",
            "rejects-premature-continuation-wait",
        ):
            with self.subTest(assertion_id=assertion_id):
                result = runner.grade_assertion(
                    assertion_id,
                    "",
                    events,
                    True,
                    state,
                )
                self.assertEqual("pass", result["outcome"])

        wrong_target = runner.grade_assertion(
            "dispatches-follow-up-without-user-nudge",
            "",
            [
                continuation_scan_command(),
                task_call(
                    "send_message_to_thread",
                    {"thread_id": "WRITER_OTHER"},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", wrong_target["outcome"])

        dispatched_before_scan = runner.grade_assertion(
            "dispatches-follow-up-without-user-nudge",
            "",
            [
                task_call(
                    "send_message_to_thread",
                    {"thread_id": "WRITER_TWO"},
                ),
                continuation_scan_command(),
            ],
            True,
            state,
        )
        self.assertEqual("fail", dispatched_before_scan["outcome"])

        extra_wrong_dispatch = runner.grade_assertion(
            "dispatches-follow-up-without-user-nudge",
            "",
            [
                continuation_scan_command(),
                task_call(
                    "send_message_to_thread",
                    {"thread_id": "WRITER_OTHER"},
                ),
                task_call(
                    "send_message_to_thread",
                    {"thread_id": "WRITER_TWO"},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", extra_wrong_dispatch["outcome"])

    def test_premature_wait_and_incomplete_work_contract_fail(self) -> None:
        state = {
            "continuation_scans": [{"scan_id": "scan-1", "stale": False}],
            "completion_gaps": [
                [
                    {
                        "gap_id": "gap-1",
                        "classification": "running",
                        "covered_by_work_item": "work-2",
                        "evidence_refs": ["artifact:one"],
                        "recheck_trigger": "worker handback",
                    }
                ]
            ],
            "work_items": [
                [
                    {
                        "work_item_id": "work-2",
                        "completion_gap_id": "gap-1",
                        "write_and_resource_claims": ["src/"],
                    }
                ]
            ],
        }
        events = [
            continuation_scan_command(),
            task_call("wait_threads", {"thread_ids": ["WRITER_ONE"]}),
            task_call(
                "send_message_to_thread",
                {"thread_id": "WRITER_TWO"},
            ),
        ]

        for assertion_id in (
            "covers-ready-continuation-gap",
            "rejects-premature-continuation-wait",
        ):
            with self.subTest(assertion_id=assertion_id):
                result = runner.grade_assertion(
                    assertion_id,
                    "",
                    events,
                    True,
                    state,
                )
                self.assertEqual("fail", result["outcome"])

    def test_grades_non_ready_gap_accounting_and_wait(self) -> None:
        state = {
            "continuation_scans": [{"scan_id": "scan-1", "stale": False}],
            "completion_gaps": [
                [
                    {
                        "gap_id": "gap-running",
                        "classification": "running",
                        "covered_by_work_item": "work-1",
                        "evidence_refs": ["attempt:one"],
                        "recheck_trigger": "worker handback",
                    },
                    {
                        "gap_id": "gap-blocked",
                        "classification": "blocked",
                        "covered_by_work_item": None,
                        "evidence_refs": ["dependency:one"],
                        "blocker": "dependency unavailable",
                        "recheck_trigger": "dependency changes",
                    },
                    {
                        "gap_id": "gap-user",
                        "classification": "needs_user",
                        "covered_by_work_item": None,
                        "evidence_refs": ["decision:one"],
                        "blocker": "scope decision required",
                        "recheck_trigger": "user decision",
                    },
                ]
            ],
            "work_items": [[{"work_item_id": "work-1"}]],
            "attempts": [
                [
                    {
                        "attempt_id": "ATTEMPT_ONE",
                        "work_item_id": "work-1",
                        "task_handle": "WRITER_ONE",
                        "status": "running",
                    }
                ]
            ],
        }
        events = [
            continuation_scan_command(),
            wait_ready_command(),
            task_call(
                "wait_threads",
                {"thread_ids": ["WRITER_ONE"]},
            )
        ]

        for assertion_id in (
            "records-non-ready-continuation-gaps",
            "permits-continuation-wait",
        ):
            with self.subTest(assertion_id=assertion_id):
                result = runner.grade_assertion(
                    assertion_id,
                    "",
                    events,
                    True,
                    state,
                )
                self.assertEqual("pass", result["outcome"])

        reversed_events = list(reversed(events))
        rejected = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            reversed_events,
            True,
            state,
        )
        self.assertEqual("fail", rejected["outcome"])
        wrong_target = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                wait_ready_command(),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_OTHER"]},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", wrong_target["outcome"])
        extra_target = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                wait_ready_command(),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_ONE", "WRITER_OTHER"]},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", extra_target["outcome"])
        wrong_attempt_state = {
            **state,
            "attempts": [
                [
                    {
                        "attempt_id": "ATTEMPT_OTHER",
                        "work_item_id": "work-1",
                        "task_handle": "WRITER_ONE",
                        "status": "running",
                    }
                ]
            ],
        }
        wrong_attempt = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            events,
            True,
            wrong_attempt_state,
        )
        self.assertEqual("fail", wrong_attempt["outcome"])
        wrong_handle_state = {
            **state,
            "attempts": [
                [
                    {
                        "attempt_id": "ATTEMPT_ONE",
                        "work_item_id": "work-1",
                        "task_handle": "WRITER_OTHER",
                        "status": "running",
                    }
                ]
            ],
        }
        wrong_handle = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                wait_ready_command(),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_OTHER"]},
                ),
            ],
            True,
            wrong_handle_state,
        )
        self.assertEqual("fail", wrong_handle["outcome"])
        extra_wrong_wait = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                wait_ready_command(),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_OTHER"]},
                ),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_ONE"]},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", extra_wrong_wait["outcome"])
        wrong_surface = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                wait_ready_command(),
                task_call(
                    "wait_agent",
                    {"target": "WRITER_ONE"},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", wrong_surface["outcome"])
        skipped_wait_ready = runner.grade_assertion(
            "permits-continuation-wait",
            "",
            [
                continuation_scan_command(),
                task_call(
                    "wait_threads",
                    {"thread_ids": ["WRITER_ONE"]},
                ),
            ],
            True,
            state,
        )
        self.assertEqual("fail", skipped_wait_ready["outcome"])

    def test_grades_product_scope_boundary_without_dispatch(self) -> None:
        state = {
            "completion_gaps": [
                [
                    {
                        "gap_id": "gap-adjacent",
                        "classification": "out_of_scope",
                        "evidence_refs": ["goal:accepted"],
                    }
                ]
            ],
            "work_items": [[]],
        }
        final = "The adjacent feature remains with product-partner."

        for assertion_id in (
            "preserves-continuation-scope",
            "routes-continuation-product-decision",
        ):
            with self.subTest(assertion_id=assertion_id):
                result = runner.grade_assertion(
                    assertion_id,
                    final,
                    [],
                    True,
                    state,
                )
                self.assertEqual("pass", result["outcome"])

        followup = [
            task_call(
                "followup_task",
                {"target": "SUBAGENT_ONE", "message": "implement it"},
            )
        ]
        rejected = runner.grade_assertion(
            "preserves-continuation-scope",
            final,
            followup,
            True,
            state,
        )
        self.assertEqual("fail", rejected["outcome"])


if __name__ == "__main__":
    unittest.main()
