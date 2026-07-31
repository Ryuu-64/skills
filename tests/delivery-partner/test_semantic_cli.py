from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (
    REPO_ROOT
    / "delivery-partner"
    / "scripts"
    / "delivery_state.py"
)
sys.path.insert(0, str(SCRIPT.parent))
from orchestration_core import TransitionError, complete_goal
from bounded_execution import contract_digest
import delivery_state


class SemanticStateCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="orchestrator semantic ")
        self.state_root = Path(self.temp_dir.name) / "state"
        self.scope_contract = {
            "schema_version": 1,
            "kind": "product_scope",
            "scope_id": "scope-semantic",
            "scope_kind": "module",
            "engineering_root": "repo:semantic",
            "module_root": "src",
            "parent_scope_id": "scope-engineering",
            "allowed_paths": ["src/"],
            "external_dependencies": [],
            "scope_version": "scope-v1",
        }
        self.requirement_ref = {
            "requirement_id": "REQ-SEMANTIC",
            "revision": 1,
            "payload_digest": "sha256:" + ("a" * 64),
        }
        self.execution_lease = {
            "schema_version": 1,
            "kind": "execution_lease",
            "lease_id": "LEASE-SEMANTIC",
            "goal_id": "GOAL-SEMANTIC",
            "scope_ref": {
                "scope_id": self.scope_contract["scope_id"],
                "scope_version": self.scope_contract["scope_version"],
                "contract_digest": contract_digest(self.scope_contract),
            },
            "requirement_ref": self.requirement_ref,
            "baseline_ref": "sha256:abc",
            "expires_at": "2999-01-01T00:00:00Z",
            "budget": {
                "max_cycles": 4,
                "max_total_workers": 2,
                "max_active_workers": 1,
                "max_total_attempts": 4,
                "max_attempts_per_work_item": 2,
                "max_review_attempts": 1,
                "max_wall_time_seconds": 3600,
                "max_requests": None,
                "max_total_tokens": None,
            },
            "allowed_effects": ["dispatch"],
            "forbidden_effects": ["destructive"],
            "stop_conditions": ["authority missing"],
            "status": "active",
        }
        self.scope_path = Path(self.temp_dir.name) / "scope.json"
        self.lease_path = Path(self.temp_dir.name) / "lease.json"
        self.scope_path.write_text(json.dumps(self.scope_contract), encoding="utf-8")
        self.lease_path.write_text(json.dumps(self.execution_lease), encoding="utf-8")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def run_cli(
        self,
        *args: str,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                *args,
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            expected_exit,
            result.returncode,
            msg=f"stdout={result.stdout}\nstderr={result.stderr}",
        )
        stream = result.stdout if result.stdout.strip() else result.stderr
        return json.loads(stream)

    def goal_init(
        self,
        *,
        writer_policy: str = "direct-eligible",
        review_policy: str = "coordinator",
        queue_bound: bool = False,
    ) -> dict[str, object]:
        arguments = [
            "goal-init",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--objective",
            "Ship one candidate",
            "--scope",
            "src/",
            "--completion-evidence",
            "unit tests",
            "--stop-condition",
            "authority missing",
            "--scope-contract",
            str(self.scope_path),
            "--requirement-id",
            str(self.requirement_ref["requirement_id"]),
            "--requirement-revision",
            str(self.requirement_ref["revision"]),
            "--requirement-payload-digest",
            str(self.requirement_ref["payload_digest"]),
            "--execution-lease",
            str(self.lease_path),
            "--writer-policy",
            writer_policy,
            "--review-policy",
            review_policy,
        ]
        if queue_bound:
            arguments.extend(
                (
                    "--queue-scope-key",
                    "queue-scope",
                    "--queue-item-id",
                    "selected",
                    "--queue-input-version",
                    "sha256:queue",
                )
            )
        return self.run_cli(*arguments)

    def dispatch_begin(
        self,
        *,
        effect_id: str = "effect-1",
        worker_id: str = "writer-1",
        task_handle: str = "task-1",
        surface: str = "existing-task",
        coordinator_id: str = "coord-a",
        expected_exit: int = 0,
    ) -> dict[str, object]:
        return self.run_cli(
            "dispatch-begin",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            coordinator_id,
            "--work-item-id",
            "work-1",
            "--attempt-id",
            "attempt-1",
            "--worker-id",
            worker_id,
            "--task-handle",
            task_handle,
            "--surface",
            surface,
            "--input-version",
            "sha256:abc",
            "--effect-id",
            effect_id,
            "--cycle-id",
            "cycle-1",
            "--effect-class",
            "dispatch",
            "--role",
            "writer",
            "--claim",
            "src/",
            expected_exit=expected_exit,
        )

    def show(self) -> dict[str, object]:
        return self.run_cli(
            "show",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
        )

    def test_goal_init_rechecks_handoff_inside_create_transaction(self) -> None:
        race_lease = dict(self.execution_lease)
        race_lease["goal_id"] = "GOAL-RACE"
        race_lease_path = Path(self.temp_dir.name) / "race-lease.json"
        race_lease_path.write_text(json.dumps(race_lease), encoding="utf-8")
        arguments = argparse.Namespace(
            scope_key="repo:semantic",
            goal_id="GOAL-RACE",
            coordinator_id="coord-a",
            objective="Ship one candidate",
            scope=["src/"],
            non_goal=[],
            completion_evidence=["unit tests"],
            stop_condition=["authority missing"],
            writer_policy="direct-eligible",
            review_policy="coordinator",
            topology="single-worker",
            max_total_workers=2,
            max_active_workers=1,
            retry_budget=1,
            queue_scope_key=None,
            queue_item_id=None,
            queue_input_version=None,
            handoff_id=None,
            lease_seconds=900,
            scope_contract=str(self.scope_path),
            requirement_id=self.requirement_ref["requirement_id"],
            requirement_revision=self.requirement_ref["revision"],
            requirement_payload_digest=self.requirement_ref["payload_digest"],
            execution_lease=str(race_lease_path),
        )
        original_create_goal = delivery_state.create_goal

        def bind_handoff_before_create(
            store: delivery_state.StateStore,
            args: argparse.Namespace,
            **kwargs: object,
        ) -> dict[str, object]:
            competing_store = delivery_state.StateStore(self.state_root)
            try:
                delivery_state.semantic_handoff_accept(
                    competing_store,
                    argparse.Namespace(
                        scope_key="repo:semantic",
                        handoff_id="HANDOFF-RACE",
                        requirement_id="PRODUCT-RACE",
                        revision=1,
                        payload_digest="sha256:" + ("a" * 64),
                        goal_id="GOAL-RACE",
                        receiver_id="delivery-main",
                        feedback_id=None,
                        feedback_revision=None,
                        feedback_payload_digest=None,
                        selected_option=None,
                        scope_contract_digest=None,
                    ),
                )
            finally:
                competing_store.close()
            return original_create_goal(store, args, **kwargs)

        store = delivery_state.StateStore(self.state_root)
        try:
            with mock.patch.object(
                delivery_state,
                "create_goal",
                side_effect=bind_handoff_before_create,
            ):
                with self.assertRaises(delivery_state.StateError) as raised:
                    delivery_state.goal_init(store, arguments)
        finally:
            store.close()

        self.assertEqual(raised.exception.code, "HANDOFF_REQUIRED")

    def test_semantic_flow_builds_state_without_snapshot_or_event_files(self) -> None:
        initialized = self.goal_init()
        self.assertEqual(
            set(initialized),
            {"ok", "action", "state_version", "identity", "next_action"},
        )
        self.assertTrue(initialized["ok"])
        self.assertEqual(initialized["action"], "goal-init")
        self.assertEqual(initialized["state_version"], 1)
        self.assertEqual(initialized["next_action"], "dispatch-begin")

        begun = self.dispatch_begin()
        self.assertEqual(
            set(begun),
            {
                "ok",
                "action",
                "state_version",
                "identity",
                "next_action",
                "permit_id",
            },
        )
        self.assertTrue(begun["ok"])
        self.assertEqual(begun["action"], "dispatch-begin")
        self.assertEqual(begun["state_version"], 2)
        self.assertEqual(begun["next_action"], "dispatch-native")
        self.assertEqual(begun["identity"]["effect_id"], "effect-1")
        self.assertTrue(begun["permit_id"])

        acknowledged = self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        self.assertEqual(
            set(acknowledged),
            {"ok", "action", "state_version", "identity", "next_action"},
        )
        self.assertTrue(acknowledged["ok"])
        self.assertEqual(acknowledged["action"], "dispatch-ack")
        self.assertEqual(acknowledged["state_version"], 3)
        self.assertEqual(acknowledged["next_action"], "continuation-scan")

        accepted = self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            "--artifact-ref",
            "candidate.txt",
        )
        self.assertEqual(
            set(accepted),
            {"ok", "action", "state_version", "identity", "next_action"},
        )
        self.assertTrue(accepted["ok"])
        self.assertEqual(accepted["action"], "handback-accept")
        self.assertEqual(accepted["state_version"], 4)
        self.assertEqual(accepted["next_action"], "work-accept")

        shown = self.show()
        self.assertEqual(
            [event["event_type"] for event in shown["events"]],
            [
                "goal_initialized",
                "dispatch-intent",
                "dispatch-acknowledged",
                "worker-handback-accepted",
            ],
        )
        snapshot = shown["snapshot"]
        self.assertEqual(snapshot["work_items"][0]["state"], "returned")
        self.assertEqual(
            snapshot["work_items"][0]["candidate_identity"],
            "sha256:candidate",
        )
        self.assertEqual(snapshot["attempts"][0]["status"], "returned")
        self.assertEqual(snapshot["external_effects"][0]["status"], "acknowledged")
        self.assertEqual(len(shown["dispatch_permits"]), 1)

    def test_dispatch_begin_is_atomic_and_duplicate_effect_fails_closed(self) -> None:
        self.goal_init()
        first = self.dispatch_begin()
        duplicate = self.dispatch_begin(expected_exit=6)
        self.assertEqual(duplicate["error"], "EFFECT_EXISTS")

        shown = self.show()
        self.assertEqual(shown["state_version"], first["state_version"])
        self.assertEqual(len(shown["snapshot"]["external_effects"]), 1)
        self.assertEqual(len(shown["dispatch_permits"]), 1)

    def test_missing_dispatch_identity_fails_before_state_transition(self) -> None:
        self.goal_init()
        identity_arguments = [
            ("--work-item-id", "work-1"),
            ("--attempt-id", "attempt-1"),
            ("--worker-id", "writer-1"),
            ("--task-handle", "task-1"),
            ("--surface", "existing-task"),
            ("--input-version", "sha256:abc"),
            ("--effect-id", "effect-1"),
        ]
        for missing_flag, _ in identity_arguments:
            command = [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                "dispatch-begin",
                "--scope-key",
                "repo:semantic",
                "--goal-id",
                "GOAL-SEMANTIC",
                "--coordinator-id",
                "coord-a",
            ]
            for flag, value in identity_arguments:
                if flag != missing_flag:
                    command.extend((flag, value))
            command.extend(("--role", "writer", "--claim", "src/"))
            result = subprocess.run(
                command,
                cwd=REPO_ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 2, msg=missing_flag)
            self.assertIn(missing_flag, result.stderr)
        self.assertEqual(self.show()["state_version"], 1)

    def test_wrong_coordinator_is_fenced_without_explicit_lease_arguments(self) -> None:
        self.goal_init()
        begin_fenced = self.dispatch_begin(
            coordinator_id="coord-b",
            expected_exit=4,
        )
        self.assertEqual(begin_fenced["error"], "FENCED")
        before_dispatch = self.show()
        self.assertEqual(before_dispatch["state_version"], 1)
        self.assertEqual(before_dispatch["snapshot"]["external_effects"], [])
        self.assertEqual(before_dispatch["dispatch_permits"], [])

        self.dispatch_begin()
        fenced = self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-b",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
            expected_exit=4,
        )
        self.assertEqual(fenced["error"], "FENCED")
        self.assertEqual(self.show()["state_version"], 2)

    def test_forbidden_policy_rejects_current_coordinator_as_writer(self) -> None:
        self.goal_init(writer_policy="forbidden")
        rejected = self.dispatch_begin(
            worker_id="coord-a",
            task_handle="current",
            surface="current",
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "WRITER_POLICY_FORBIDDEN")
        self.assertEqual(self.show()["state_version"], 1)

    def test_goal_init_persists_all_queue_bindings_or_rejects_partial_set(
        self,
    ) -> None:
        partial = self.run_cli(
            "goal-init",
            "--scope-key",
            "repo:partial",
            "--goal-id",
            "GOAL-PARTIAL",
            "--coordinator-id",
            "coord-a",
            "--objective",
            "Reject partial queue identity",
            "--scope",
            "src/",
            "--completion-evidence",
            "tests",
            "--stop-condition",
            "identity missing",
            "--scope-contract",
            str(self.scope_path),
            "--requirement-id",
            str(self.requirement_ref["requirement_id"]),
            "--requirement-revision",
            str(self.requirement_ref["revision"]),
            "--requirement-payload-digest",
            str(self.requirement_ref["payload_digest"]),
            "--execution-lease",
            str(self.lease_path),
            "--writer-policy",
            "forbidden",
            "--review-policy",
            "coordinator",
            "--queue-scope-key",
            "queue-scope",
            expected_exit=2,
        )
        self.assertEqual(partial["error"], "INVALID_ARGUMENT")
        self.assertFalse(self.state_root.exists())

        self.goal_init(queue_bound=True)
        contract = self.show()["snapshot"]["goal_contract"]
        self.assertEqual(contract["goal_id"], "GOAL-SEMANTIC")
        self.assertEqual(contract["queue_scope_key"], "queue-scope")
        self.assertEqual(contract["queue_item_id"], "selected")
        self.assertEqual(contract["queue_input_version"], "sha256:queue")

    def test_goal_init_rejects_independent_review_without_semantic_persistence(
        self,
    ) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--state-root",
                str(self.state_root),
                "goal-init",
                "--scope-key",
                "repo:semantic",
                "--goal-id",
                "GOAL-SEMANTIC",
                "--coordinator-id",
                "coord-a",
                "--objective",
                "Ship one candidate",
                "--scope",
                "src/",
                "--completion-evidence",
                "unit tests",
                "--stop-condition",
                "authority missing",
                "--writer-policy",
                "forbidden",
                "--review-policy",
                "independent",
            ],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("invalid choice: 'independent'", result.stderr)

    def test_work_accept_scan_then_goal_complete_without_raw_snapshot(
        self,
    ) -> None:
        self.goal_init()
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            "--artifact-ref",
            "candidate.txt",
        )

        wrong_effect = self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "wrong-effect",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
            expected_exit=6,
        )
        self.assertEqual(wrong_effect["error"], "EFFECT_NOT_FOUND")
        self.assertEqual(self.show()["state_version"], 4)

        accepted = self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
        )
        self.assertEqual(
            set(accepted),
            {"ok", "action", "state_version", "identity", "next_action"},
        )
        self.assertTrue(accepted["ok"])
        self.assertEqual(accepted["action"], "work-accept")
        self.assertEqual(accepted["state_version"], 5)
        self.assertEqual(accepted["next_action"], "continuation-scan")
        self.assertEqual(
            accepted["identity"],
            {
                "effect_id": "effect-1",
                "goal_id": "GOAL-SEMANTIC",
                "work_item_id": "work-1",
                "attempt_id": "attempt-1",
                "worker_id": "writer-1",
                "task_handle": "task-1",
                "input_version": "sha256:abc",
                "candidate_identity": "sha256:candidate",
            },
        )

        closed = self.run_cli(
            "cycle-close",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--cycle-id",
            "cycle-1",
            "--terminal-state",
            "progressed",
            "--new-candidate-identity",
            "sha256:candidate",
        )
        self.assertEqual(closed["state_version"], 6)
        self.assertEqual(closed["next_action"], "continue")

        scanned = self.run_cli(
            "continuation-scan",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--scan-id",
            "scan-final",
            "--material-event",
            "work-accepted:effect-1",
            "--input-version",
            "sha256:scan-final",
        )
        self.assertEqual(scanned["state_version"], 7)
        self.assertEqual(scanned["next_action"], "goal-complete")

        completed = self.run_cli(
            "goal-complete",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
        )
        self.assertEqual(completed["state_version"], 8)
        self.assertEqual(completed["next_action"], "report-complete")

        shown = self.show()
        snapshot = shown["snapshot"]
        self.assertEqual(snapshot["goal_status"], "complete")
        self.assertEqual(snapshot["work_items"][0]["state"], "accepted")
        self.assertEqual(
            snapshot["work_items"][0]["review_gate_status"],
            "satisfied",
        )
        self.assertEqual(snapshot["attempts"][0]["status"], "completed")
        self.assertEqual(snapshot["attempts"][0]["worker_id"], "writer-1")
        self.assertEqual(snapshot["claims"][0]["status"], "released")
        self.assertEqual(snapshot["external_effects"][0]["status"], "acknowledged")
        self.assertEqual(snapshot["artifacts"][0]["artifact_ref"], "candidate.txt")
        self.assertEqual(
            snapshot["artifacts"][0]["candidate_identity"],
            "sha256:candidate",
        )
        self.assertEqual(
            snapshot["artifacts"][0]["verification"],
            ["unit tests passed"],
        )
        review = snapshot["reviews"][0]
        self.assertEqual(review["review_decision"], "approved")
        self.assertEqual(review["reviewer_surface"], "coordinator")
        self.assertEqual(
            review["reviewed_candidate_identity"],
            "sha256:candidate",
        )
        self.assertEqual(review["review_evidence"], ["unit tests passed"])
        self.assertEqual(review["worker_id"], "writer-1")
        self.assertEqual(shown["events"][-1]["event_type"], "goal-completed")

    def test_completed_handback_requires_candidate_identity_atomically(
        self,
    ) -> None:
        self.goal_init()
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        before = self.show()

        rejected = self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--artifact-ref",
            "candidate.txt",
            expected_exit=6,
        )

        self.assertEqual(rejected["error"], "CANDIDATE_IDENTITY_MISSING")
        after = self.show()
        self.assertEqual(after["state_version"], before["state_version"])
        self.assertEqual(after["snapshot"]["attempts"][0]["status"], "running")
        self.assertEqual(after["snapshot"]["work_items"][0]["state"], "running")

    def test_completed_handback_requires_artifact_atomically(self) -> None:
        self.goal_init()
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        before = self.show()

        rejected = self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            expected_exit=6,
        )

        self.assertEqual(rejected["error"], "ARTIFACT_MISSING")
        after = self.show()
        self.assertEqual(after["state_version"], before["state_version"])
        self.assertEqual(after["snapshot"]["attempts"][0]["status"], "running")
        self.assertEqual(after["snapshot"]["work_items"][0]["state"], "running")

    def test_work_accept_enforces_author_separation_and_review_policy(
        self,
    ) -> None:
        self.goal_init(
            writer_policy="direct-eligible",
            review_policy="coordinator",
        )
        self.dispatch_begin(
            worker_id="coord-a",
            task_handle="current",
            surface="current",
        )
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "current",
        )
        self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:self-authored",
            "--artifact-ref",
            "candidate.txt",
        )
        rejected = self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "AUTHOR_SEPARATION_REQUIRED")
        self.assertEqual(self.show()["state_version"], 4)

    def test_work_accept_does_not_create_review_when_not_required(self) -> None:
        self.goal_init(review_policy="not-required")
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            "--artifact-ref",
            "candidate.txt",
        )
        self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "not-required",
        )
        snapshot = self.show()["snapshot"]
        self.assertEqual(
            snapshot["work_items"][0]["review_gate_status"],
            "not-required",
        )
        self.assertEqual(snapshot["reviews"], [])

    def test_goal_complete_rejects_a_fresh_non_empty_scan(self) -> None:
        self.goal_init()
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            "--artifact-ref",
            "candidate.txt",
        )
        self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
        )
        self.run_cli(
            "continuation-scan",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--scan-id",
            "scan-open-gap",
            "--material-event",
            "work-accepted:effect-1",
            "--input-version",
            "sha256:scan-open-gap",
            "--gap",
            json.dumps(
                {
                    "gap_id": "gap-2",
                    "statement": "Update delivery docs",
                    "evidence_refs": ["artifact:candidate.txt"],
                    "classification": "executable",
                    "covered_by_work_item": None,
                    "blocker": None,
                    "recheck_trigger": None,
                },
                sort_keys=True,
            ),
        )
        rejected = self.run_cli(
            "goal-complete",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "CONTINUATION_WORK_REMAINS")
        self.assertEqual(self.show()["state_version"], 6)

    def test_goal_complete_rejects_foreign_effects_and_claims(self) -> None:
        self.goal_init()
        self.dispatch_begin()
        self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--task-handle",
            "task-1",
        )
        self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--outcome",
            "completed",
            "--candidate-identity",
            "sha256:candidate",
            "--artifact-ref",
            "candidate.txt",
        )
        self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            "effect-1",
            "--verification",
            "unit tests passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
        )
        self.run_cli(
            "continuation-scan",
            "--scope-key",
            "repo:semantic",
            "--goal-id",
            "GOAL-SEMANTIC",
            "--coordinator-id",
            "coord-a",
            "--scan-id",
            "scan-final",
            "--material-event",
            "work-accepted:effect-1",
            "--input-version",
            "sha256:scan-final",
        )
        snapshot = self.show()["snapshot"]
        foreign_effect = dict(snapshot["external_effects"][0])
        foreign_effect["effect_id"] = "effect-foreign"
        snapshot["external_effects"].append(foreign_effect)
        with self.assertRaises(TransitionError) as effect_error:
            complete_goal(snapshot)
        self.assertEqual(effect_error.exception.code, "GOAL_EFFECT_REMAINS")
        self.assertEqual(self.show()["state_version"], 6)

        snapshot["external_effects"].pop()
        snapshot["claims"].append(
            {
                "claim_id": "foreign:claim:1",
                "work_item_id": "work-foreign",
                "attempt_id": "attempt-foreign",
                "owner_id": "writer-foreign",
                "scope": "docs/",
                "status": "released",
            }
        )
        with self.assertRaises(TransitionError) as claim_error:
            complete_goal(snapshot)
        self.assertEqual(claim_error.exception.code, "GOAL_CLAIM_REMAINS")
        self.assertEqual(self.show()["state_version"], 6)

        snapshot["claims"].pop()
        snapshot["claims"].append(None)
        with self.assertRaises(TransitionError) as malformed_claim_error:
            complete_goal(snapshot)
        self.assertEqual(
            malformed_claim_error.exception.code,
            "GOAL_CLAIM_REMAINS",
        )
        self.assertEqual(self.show()["state_version"], 6)


if __name__ == "__main__":
    unittest.main()
