from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "delivery-partner" / "scripts" / "delivery_state.py"
sys.path.insert(0, str(SCRIPT.parent))

from bounded_execution import contract_digest


class BoundedExecutionCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="delivery budget ")
        self.root = Path(self.temp_dir.name)
        self.state_root = self.root / "state"
        self.scope = {
            "schema_version": 1,
            "kind": "product_scope",
            "scope_id": "scope-budget",
            "scope_kind": "module",
            "engineering_root": "repo:budget",
            "module_root": "src",
            "parent_scope_id": "scope-engineering",
            "allowed_paths": ["src/"],
            "external_dependencies": [],
            "scope_version": "scope-v1",
        }
        self.requirement = {
            "requirement_id": "REQ-BUDGET",
            "revision": 1,
            "payload_digest": "sha256:" + ("a" * 64),
        }
        self.budget = {
            "max_cycles": 4,
            "max_total_workers": 2,
            "max_active_workers": 1,
            "max_total_attempts": 4,
            "max_attempts_per_work_item": 2,
            "max_review_attempts": 1,
            "max_wall_time_seconds": 3600,
            "max_requests": None,
            "max_total_tokens": None,
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def run_cli(
        self,
        *arguments: str,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                *arguments,
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            expected_exit,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )
        stream = result.stdout if result.stdout.strip() else result.stderr
        return json.loads(stream)

    def initialize(
        self,
        *,
        expires_at: str = "2999-01-01T00:00:00Z",
        allowed_effects: list[str] | None = None,
    ) -> dict[str, object]:
        scope_path = self.root / "scope.json"
        lease_path = self.root / "lease.json"
        scope_path.write_text(json.dumps(self.scope), encoding="utf-8")
        lease = {
            "schema_version": 1,
            "kind": "execution_lease",
            "lease_id": "LEASE-BUDGET",
            "goal_id": "GOAL-BUDGET",
            "scope_ref": {
                "scope_id": self.scope["scope_id"],
                "scope_version": self.scope["scope_version"],
                "contract_digest": contract_digest(self.scope),
            },
            "requirement_ref": self.requirement,
            "baseline_ref": "sha256:baseline",
            "expires_at": expires_at,
            "budget": self.budget,
            "allowed_effects": allowed_effects or ["dispatch"],
            "forbidden_effects": ["destructive"],
            "stop_conditions": ["authority missing"],
            "status": "active",
        }
        lease_path.write_text(json.dumps(lease), encoding="utf-8")
        return self.run_cli(
            "goal-init",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--objective",
            "Exercise bounded execution",
            "--scope",
            "src/",
            "--completion-evidence",
            "tests",
            "--stop-condition",
            "authority missing",
            "--scope-contract",
            str(scope_path),
            "--requirement-id",
            str(self.requirement["requirement_id"]),
            "--requirement-revision",
            str(self.requirement["revision"]),
            "--requirement-payload-digest",
            str(self.requirement["payload_digest"]),
            "--execution-lease",
            str(lease_path),
            "--writer-policy",
            "direct-eligible",
            "--review-policy",
            "not-required",
        )

    def dispatch(
        self,
        number: int,
        *,
        cycle: int | None = None,
        work: int | None = None,
        worker: int | None = None,
        role: str = "writer",
        effect_class: str = "dispatch",
        request_reservation: int = 1,
        token_reservation: int | None = None,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        cycle_number = cycle if cycle is not None else number
        work_number = work if work is not None else number
        worker_number = worker if worker is not None else number
        arguments = [
            "dispatch-begin",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--cycle-id",
            f"cycle-{cycle_number}",
            "--work-item-id",
            f"work-{work_number}",
            "--attempt-id",
            f"attempt-{number}",
            "--worker-id",
            f"worker-{worker_number}",
            "--task-handle",
            f"session-{number}",
            "--surface",
            "existing-task",
            "--input-version",
            f"input-{number}",
            "--effect-id",
            f"effect-{number}",
            "--effect-class",
            effect_class,
            "--role",
            role,
            "--claim",
            f"src/{work_number}",
            "--request-reservation",
            str(request_reservation),
        ]
        if token_reservation is not None:
            arguments.extend(("--token-reservation", str(token_reservation)))
        return self.run_cli(*arguments, expected_exit=expected_exit)

    def acknowledge(self, number: int) -> dict[str, object]:
        return self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            f"effect-{number}",
            "--task-handle",
            f"session-{number}",
        )

    def handback(
        self,
        number: int,
        *,
        outcome: str = "failed",
        usage_path: Path | None = None,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        arguments = [
            "handback-accept",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            f"effect-{number}",
            "--outcome",
            outcome,
        ]
        if outcome == "completed":
            arguments.extend(
                (
                    "--candidate-identity",
                    f"candidate-{number}",
                    "--artifact-ref",
                    f"artifact-{number}",
                )
            )
        if usage_path is not None:
            arguments.extend(("--usage", str(usage_path)))
        return self.run_cli(*arguments, expected_exit=expected_exit)

    def close_cycle(
        self,
        number: int,
        *,
        progressed: bool = False,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        arguments = [
            "cycle-close",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--cycle-id",
            f"cycle-{number}",
            "--terminal-state",
            "progressed" if progressed else "waiting",
        ]
        if progressed:
            arguments.extend(
                ("--new-evidence-id", f"evidence-{number}")
            )
        return self.run_cli(*arguments, expected_exit=expected_exit)

    def show(self) -> dict[str, object]:
        return self.run_cli(
            "show",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
        )

    def reset_state(self) -> None:
        self.tearDown()
        self.setUp()

    def test_active_budget_blocks_before_second_effect_or_permit(self) -> None:
        self.initialize()
        self.dispatch(1)

        rejected = self.dispatch(2, cycle=1, expected_exit=6)

        self.assertEqual(rejected["error"], "EXECUTION_BUDGET_EXHAUSTED")
        shown = self.show()
        self.assertEqual(len(shown["snapshot"]["external_effects"]), 1)
        self.assertEqual(len(shown["dispatch_permits"]), 1)
        self.assertEqual(
            len(shown["snapshot"]["cycles"][0]["reservations"]),
            1,
        )

    def test_expired_and_revoked_leases_block_dispatch(self) -> None:
        self.initialize(expires_at="2000-01-01T00:00:00Z")
        expired = self.dispatch(1, expected_exit=6)
        self.assertEqual(expired["error"], "EXECUTION_LEASE_EXPIRED")
        self.assertEqual(self.show()["snapshot"]["external_effects"], [])

        self.tearDown()
        self.setUp()
        self.initialize()
        self.run_cli(
            "execution-lease-revoke",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--reason",
            "user revoked authorization",
        )
        revoked = self.dispatch(1, expected_exit=6)
        self.assertEqual(revoked["error"], "EXECUTION_LEASE_INACTIVE")
        self.assertEqual(self.show()["snapshot"]["external_effects"], [])

    def test_unknown_usage_is_not_zero_for_request_capped_lease(self) -> None:
        self.budget["max_requests"] = 2
        self.initialize()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        first = self.close_cycle(1)
        self.assertEqual(first["next_action"], "reframe")

        rejected = self.dispatch(2, expected_exit=6)

        self.assertEqual(rejected["error"], "USAGE_UNKNOWN")
        shown = self.show()
        self.assertEqual(
            shown["snapshot"]["usage_records"][0]["request_count"],
            "unknown",
        )
        self.assertEqual(len(shown["snapshot"]["external_effects"]), 1)

    def test_worker_attempt_cycle_review_and_wall_caps_are_hard(self) -> None:
        scenarios = (
            ("max_total_workers", 1, {"worker": 2}, "total worker"),
            ("max_total_attempts", 1, {"worker": 1}, "total attempt"),
            (
                "max_attempts_per_work_item",
                1,
                {"worker": 1, "work": 1},
                "work-item attempt",
            ),
            ("max_cycles", 1, {"worker": 1}, "cycle"),
            (
                "max_review_attempts",
                1,
                {"worker": 1, "role": "reviewer"},
                "review attempt",
            ),
        )
        for index, (field, limit, dispatch_options, label) in enumerate(
            scenarios
        ):
            with self.subTest(field=field):
                if index:
                    self.reset_state()
                self.budget[field] = limit
                self.initialize()
                first_role = (
                    "reviewer" if field == "max_review_attempts" else "writer"
                )
                self.dispatch(1, role=first_role)
                self.acknowledge(1)
                self.handback(1)
                self.close_cycle(1)
                rejected = self.dispatch(
                    2,
                    expected_exit=6,
                    **dispatch_options,
                )
                self.assertEqual(
                    rejected["error"],
                    "EXECUTION_BUDGET_EXHAUSTED",
                )
                self.assertIn(label, rejected["message"])
                self.assertEqual(
                    len(self.show()["snapshot"]["external_effects"]),
                    1,
                )

        self.reset_state()
        self.budget["max_wall_time_seconds"] = 1
        self.initialize()
        database = self.state_root / "state.sqlite3"
        connection = sqlite3.connect(str(database))
        snapshot = json.loads(
            connection.execute("SELECT snapshot_json FROM goals").fetchone()[0]
        )
        snapshot["execution_lease"]["started_at"] = 0.0
        connection.execute(
            "UPDATE goals SET snapshot_json = ?",
            (json.dumps(snapshot),),
        )
        connection.commit()
        connection.close()

        rejected = self.dispatch(1, expected_exit=6)
        self.assertEqual(rejected["error"], "EXECUTION_BUDGET_EXHAUSTED")
        shown = self.show()["snapshot"]
        self.assertEqual(
            shown["execution_lease"]["runtime_status"],
            "exhausted",
        )
        self.assertEqual(shown["external_effects"], [])

    def test_two_no_progress_cycles_stop_automatic_continuation(self) -> None:
        self.initialize()
        for number in (1, 2):
            self.dispatch(number)
            self.acknowledge(number)
            self.handback(number)
            closed = self.close_cycle(number)
        self.assertEqual(closed["next_action"], "stop-no-progress")
        shown = self.show()
        self.assertEqual(shown["snapshot"]["budget"]["no_progress_count"], 2)
        self.assertEqual(shown["snapshot"]["goal_status"], "blocked")
        rejected = self.dispatch(3, expected_exit=6)
        self.assertEqual(rejected["error"], "GOAL_NOT_RUNNING")

        reopened = dict(shown["snapshot"])
        reopened["goal_status"] = "running"
        reopened["topology"] = dict(reopened["topology"])
        reopened["topology"]["dispatch_frozen"] = False
        reopened["pending_reconciliation"] = []
        snapshot_path = self.root / "raw-reopen.json"
        event_path = self.root / "raw-reopen-event.json"
        snapshot_path.write_text(json.dumps(reopened), encoding="utf-8")
        event_path.write_text(
            json.dumps({"reason": "continue"}),
            encoding="utf-8",
        )
        bypass = self.run_cli(
            "checkpoint",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--lease-epoch",
            "1",
            "--expected-version",
            str(shown["state_version"]),
            "--event-type",
            "raw-reopen",
            "--event",
            str(event_path),
            "--snapshot",
            str(snapshot_path),
            expected_exit=6,
        )
        self.assertEqual(bypass["error"], "RAW_CHECKPOINT_FORBIDDEN")
        after = self.show()
        self.assertEqual(after["state_version"], shown["state_version"])
        self.assertEqual(after["snapshot"]["goal_status"], "blocked")
        self.assertEqual(after["dispatch_permits"], shown["dispatch_permits"])

    def test_pending_decision_blocks_only_affected_work_without_budget_use(
        self,
    ) -> None:
        self.initialize()
        opened = self.run_cli(
            "decision-open",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "delivery-human-gated",
            "--decision-key",
            "decision-1",
            "--decision-revision",
            "1",
            "--decision-payload-digest",
            "sha256:decision",
            "--input-version",
            "input-1",
            "--affected-work-item",
            "work-1",
            "--authorized-effect",
            "dispatch",
            "--option",
            "approve",
            "--option",
            "reject",
        )
        self.assertEqual(opened["next_action"], "ask-user")
        blocked = self.dispatch(1, effect_class="dispatch", expected_exit=6)
        self.assertEqual(blocked["error"], "DECISION_REQUIRED")
        shown = self.show()
        self.assertEqual(shown["snapshot"]["attempts"], [])
        self.assertEqual(shown["snapshot"]["cycles"], [])
        self.assertEqual(shown["dispatch_permits"], [])

        independent = self.dispatch(2, cycle=1, effect_class="dispatch")
        self.assertEqual(independent["action"], "dispatch-begin")
        shown = self.show()
        self.assertEqual(len(shown["snapshot"]["attempts"]), 1)
        self.assertEqual(shown["snapshot"]["attempts"][0]["work_item_id"], "work-2")
        self.assertEqual(len(shown["dispatch_permits"]), 1)

        generic = self.run_cli(
            "decision-resolve",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "delivery-human-gated",
            "--decision-key",
            "decision-1",
            "--decision-revision",
            "1",
            "--decision-payload-digest",
            "sha256:decision",
            "--input-version",
            "input-1",
            "--selected-option",
            "continue",
            "--resolution-source",
            "user-explicit",
            expected_exit=6,
        )
        self.assertEqual(generic["error"], "DECISION_OPTION_INVALID")
        self.assertEqual(
            self.show()["snapshot"]["pending_decisions"][0]["status"],
            "pending",
        )

    def test_exact_human_decision_unfreezes_affected_dispatch(self) -> None:
        self.initialize()
        self.run_cli(
            "decision-open",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "delivery-human-gated",
            "--decision-key",
            "decision-1",
            "--decision-revision",
            "1",
            "--decision-payload-digest",
            "sha256:decision",
            "--input-version",
            "input-1",
            "--affected-work-item",
            "work-1",
            "--authorized-effect",
            "destructive",
            "--option",
            "approve",
            "--option",
            "reject",
        )
        resolved = self.run_cli(
            "decision-resolve",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "delivery-human-gated",
            "--decision-key",
            "decision-1",
            "--decision-revision",
            "1",
            "--decision-payload-digest",
            "sha256:decision",
            "--input-version",
            "input-1",
            "--selected-option",
            "approve",
            "--resolution-source",
            "user-explicit",
        )
        self.assertEqual(resolved["next_action"], "resume-with-current-lease")
        dispatched = self.dispatch(1, effect_class="destructive")
        self.assertEqual(dispatched["action"], "dispatch-begin")

    def test_product_decision_requires_feedback_bound_handoff_receipt(self) -> None:
        self.initialize()
        self.run_cli(
            "decision-open",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "product-impacting",
            "--decision-key",
            "feedback-1",
            "--decision-revision",
            "2",
            "--decision-payload-digest",
            "sha256:feedback",
            "--input-version",
            "input-1",
            "--affected-work-item",
            "work-1",
            "--authorized-effect",
            "scope-change",
            "--option",
            "accept-scope",
            "--option",
            "keep-scope",
        )
        unrelated = self.run_cli(
            "decision-resolve",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "product-impacting",
            "--decision-key",
            "feedback-1",
            "--decision-revision",
            "2",
            "--decision-payload-digest",
            "sha256:feedback",
            "--input-version",
            "input-1",
            "--selected-option",
            "accept-scope",
            "--resolution-source",
            "product-handoff",
            "--resolution-receipt-id",
            "receipt-unrelated",
            expected_exit=6,
        )
        self.assertEqual(unrelated["error"], "PRODUCT_HANDOFF_REQUIRED")

        accepted = self.run_cli(
            "handoff-accept",
            "--scope-key",
            "repo:budget",
            "--handoff-id",
            "HANDOFF-NEXT",
            "--requirement-id",
            "REQ-BUDGET",
            "--revision",
            "2",
            "--payload-digest",
            "sha256:" + ("b" * 64),
            "--goal-id",
            "GOAL-NEXT",
            "--receiver-id",
            "delivery-main",
            "--feedback-id",
            "feedback-1",
            "--feedback-revision",
            "2",
            "--feedback-payload-digest",
            "sha256:feedback",
            "--selected-option",
            "accept-scope",
            "--scope-contract-digest",
            contract_digest(self.scope),
        )
        resolved = self.run_cli(
            "decision-resolve",
            "--scope-key",
            "repo:budget",
            "--goal-id",
            "GOAL-BUDGET",
            "--coordinator-id",
            "coord-a",
            "--decision-class",
            "product-impacting",
            "--decision-key",
            "feedback-1",
            "--decision-revision",
            "2",
            "--decision-payload-digest",
            "sha256:feedback",
            "--input-version",
            "input-1",
            "--selected-option",
            "accept-scope",
            "--resolution-source",
            "product-handoff",
            "--resolution-receipt-id",
            str(accepted["receipt"]["receipt_id"]),
        )
        self.assertEqual(resolved["next_action"], "require-new-lease")
        shown = self.show()["snapshot"]
        self.assertEqual(
            shown["execution_lease"]["runtime_status"],
            "revoked",
        )
        self.assertTrue(shown["topology"]["dispatch_frozen"])

    def test_reservation_usage_and_close_are_not_duplicated(self) -> None:
        self.initialize()
        self.dispatch(1)
        duplicate = self.dispatch(1, expected_exit=6)
        self.assertIn(
            duplicate["error"],
            {"EFFECT_EXISTS", "EXECUTION_BUDGET_EXHAUSTED"},
        )
        self.acknowledge(1)
        self.handback(1)
        duplicate_handback = self.handback(1, expected_exit=6)
        self.assertEqual(duplicate_handback["error"], "ATTEMPT_NOT_RUNNING")
        self.close_cycle(1)
        duplicate_close = self.close_cycle(1, expected_exit=6)
        self.assertEqual(duplicate_close["error"], "CYCLE_NOT_OPEN")
        shown = self.show()
        self.assertEqual(len(shown["snapshot"]["cycles"]), 1)
        self.assertEqual(len(shown["snapshot"]["usage_records"]), 1)
        self.assertEqual(
            len(shown["snapshot"]["cycles"][0]["reservations"]),
            1,
        )

    def test_known_usage_settles_open_request_and_token_reservations(
        self,
    ) -> None:
        self.budget["max_active_workers"] = 2
        self.budget["max_requests"] = 2
        self.budget["max_total_tokens"] = 200
        self.initialize()
        self.dispatch(1, token_reservation=100)
        self.acknowledge(1)
        usage_path = self.root / "known-usage.json"
        usage_path.write_text(
            json.dumps(
                {
                    "run_id": "run-1",
                    "request_id": "request-1",
                    "effective_model": "host-default",
                    "effective_reasoning_effort": "host-default",
                    "input_tokens": 20,
                    "cached_tokens": 0,
                    "output_tokens": 10,
                    "reasoning_tokens": 10,
                    "total_tokens": 40,
                    "reported_cost_amount": "unknown",
                    "reported_cost_currency": "unknown",
                    "cost_source": "unknown",
                    "wall_time_seconds": 1,
                }
            ),
            encoding="utf-8",
        )
        self.handback(1, usage_path=usage_path)

        second = self.dispatch(
            2,
            cycle=1,
            request_reservation=1,
            token_reservation=160,
        )

        self.assertEqual(second["action"], "dispatch-begin")
        shown = self.show()["snapshot"]
        self.assertEqual(len(shown["cycles"][0]["reservations"]), 2)
        self.assertEqual(shown["usage_records"][0]["request_count"], 1)
        self.assertEqual(shown["usage_records"][0]["total_tokens"], 40)


if __name__ == "__main__":
    unittest.main()
