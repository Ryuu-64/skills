from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Optional
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "delivery-partner" / "scripts" / "delivery_state.py"
sys.path.insert(0, str(SCRIPT.parent))
from orchestration_core import TransitionError, accept_work, complete_goal
from bounded_execution import contract_digest


class ContinuationCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="delivery continuation ")
        self.state_root = Path(self.temp_dir.name) / "state"
        self.scope_contract = {
            "schema_version": 1,
            "kind": "product_scope",
            "scope_id": "scope-continuation",
            "scope_kind": "module",
            "engineering_root": "repo:continuation",
            "module_root": "src",
            "parent_scope_id": "scope-engineering",
            "allowed_paths": ["src/"],
            "external_dependencies": [],
            "scope_version": "scope-v1",
        }
        self.requirement_ref = {
            "requirement_id": "REQ-CONTINUATION",
            "revision": 1,
            "payload_digest": "sha256:" + ("b" * 64),
        }
        self.execution_lease = {
            "schema_version": 1,
            "kind": "execution_lease",
            "lease_id": "LEASE-CONTINUATION",
            "goal_id": "GOAL-CONTINUATION",
            "scope_ref": {
                "scope_id": self.scope_contract["scope_id"],
                "scope_version": self.scope_contract["scope_version"],
                "contract_digest": contract_digest(self.scope_contract),
            },
            "requirement_ref": self.requirement_ref,
            "baseline_ref": "sha256:continuation",
            "expires_at": "2999-01-01T00:00:00Z",
            "budget": {
                "max_cycles": 8,
                "max_total_workers": 8,
                "max_active_workers": 8,
                "max_total_attempts": 8,
                "max_attempts_per_work_item": 2,
                "max_review_attempts": 2,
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

    def goal_init(self) -> dict[str, object]:
        return self.run_cli(
            "goal-init",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--objective",
            "Complete every accepted delivery gap",
            "--scope",
            "src/",
            "--completion-evidence",
            "all accepted gaps verified",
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
            "forbidden",
            "--review-policy",
            "coordinator",
        )

    def dispatch(
        self,
        number: int,
        *,
        gap_id: Optional[str] = None,
    ) -> dict[str, object]:
        arguments = [
            "dispatch-begin",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--work-item-id",
            f"work-{number}",
            "--attempt-id",
            f"attempt-{number}",
            "--worker-id",
            f"writer-{number}",
            "--task-handle",
            f"task-{number}",
            "--surface",
            "existing-task",
            "--input-version",
            f"sha256:input-{number}",
            "--effect-id",
            f"effect-{number}",
            "--cycle-id",
            "cycle-continuation",
            "--effect-class",
            "dispatch",
            "--role",
            "writer",
            "--deliverable",
            f"candidate-{number}.txt",
            "--verification",
            f"work-{number} checks pass",
            "--claim",
            f"scope-{number}/",
        ]
        if gap_id is not None:
            arguments.extend(("--gap-id", gap_id))
        return self.run_cli(*arguments)

    def acknowledge(self, number: int) -> dict[str, object]:
        return self.run_cli(
            "dispatch-ack",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            f"effect-{number}",
            "--task-handle",
            f"task-{number}",
        )

    def handback(self, number: int) -> dict[str, object]:
        return self.run_cli(
            "handback-accept",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            f"effect-{number}",
            "--outcome",
            "completed",
            "--candidate-identity",
            f"sha256:candidate-{number}",
            "--artifact-ref",
            f"candidate-{number}.txt",
        )

    def work_accept(self, number: int) -> dict[str, object]:
        return self.run_cli(
            "work-accept",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--effect-id",
            f"effect-{number}",
            "--verification",
            f"work-{number} checks passed",
            "--review-decision",
            "approved",
            "--reviewer-surface",
            "coordinator",
        )

    def scan(
        self,
        scan_id: str,
        material_event: str,
        gaps: list[dict[str, object]],
        *,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        arguments = [
            "continuation-scan",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--scan-id",
            scan_id,
            "--material-event",
            material_event,
            "--input-version",
            f"sha256:{scan_id}",
        ]
        for gap in gaps:
            arguments.extend(("--gap", json.dumps(gap, sort_keys=True)))
        return self.run_cli(*arguments, expected_exit=expected_exit)

    def wait_ready(
        self,
        scan_id: str,
        *,
        expected_exit: int = 0,
    ) -> dict[str, object]:
        return self.run_cli(
            "wait-ready",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--scan-id",
            scan_id,
            expected_exit=expected_exit,
        )

    @staticmethod
    def gap(
        gap_id: str,
        classification: str,
        *,
        covered_by_work_item: Optional[str] = None,
        blocker: Optional[str] = None,
        recheck_trigger: Optional[str] = None,
    ) -> dict[str, object]:
        return {
            "gap_id": gap_id,
            "statement": f"Resolve {gap_id}",
            "evidence_refs": [f"evidence:{gap_id}"],
            "classification": classification,
            "covered_by_work_item": covered_by_work_item,
            "blocker": blocker,
            "recheck_trigger": recheck_trigger,
        }

    def test_multi_work_continuation_must_cover_ready_gap_before_wait(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.scan(
            "scan-1",
            "dispatch-ack:effect-1",
            [
                self.gap(
                    "gap-1",
                    "running",
                    covered_by_work_item="work-1",
                    recheck_trigger="worker handback",
                )
            ],
        )
        ready = self.wait_ready("scan-1")
        self.assertEqual(ready["next_action"], "wait-material-event")

        self.handback(1)
        stale = self.wait_ready("scan-1", expected_exit=6)
        self.assertEqual(stale["error"], "CONTINUATION_SCAN_REQUIRED")

        accepted = self.work_accept(1)
        self.assertEqual(accepted["next_action"], "continuation-scan")
        self.scan(
            "scan-2",
            "work-accepted:effect-1",
            [self.gap("gap-2", "executable")],
        )
        rejected = self.wait_ready("scan-2", expected_exit=6)
        self.assertEqual(rejected["error"], "CONTINUATION_WORK_REMAINS")

        dispatched = self.dispatch(2, gap_id="gap-2")
        self.assertEqual(dispatched["identity"]["completion_gap_id"], "gap-2")
        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )
        gap = shown["snapshot"]["completion_gaps"][0]
        self.assertEqual(gap["classification"], "running")
        self.assertEqual(gap["covered_by_work_item"], "work-2")
        work_item = shown["snapshot"]["work_items"][1]
        self.assertEqual(work_item["deliverables"], ["candidate-2.txt"])
        self.assertEqual(work_item["verification"], ["work-2 checks pass"])
        self.assertEqual(
            work_item["write_and_resource_claims"],
            ["scope-2/"],
        )

        self.acknowledge(2)
        self.scan(
            "scan-3",
            "dispatch-ack:effect-2",
            [
                self.gap(
                    "gap-2",
                    "running",
                    covered_by_work_item="work-2",
                    recheck_trigger="worker handback",
                )
            ],
        )
        self.wait_ready("scan-3")
        self.handback(2)
        self.work_accept(2)
        closed = self.run_cli(
            "cycle-close",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--cycle-id",
            "cycle-continuation",
            "--terminal-state",
            "progressed",
            "--new-candidate-identity",
            "sha256:candidate-1",
            "--new-candidate-identity",
            "sha256:candidate-2",
        )
        self.assertEqual(closed["next_action"], "continue")
        empty = self.scan("scan-4", "cycle-closed:cycle-continuation", [])
        self.assertEqual(empty["next_action"], "goal-complete")

        completed = self.run_cli(
            "goal-complete",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
        )
        self.assertEqual(completed["next_action"], "report-complete")
        self.assertEqual(
            self.run_cli(
                "show",
                "--scope-key",
                "repo:continuation",
                "--goal-id",
                "GOAL-CONTINUATION",
            )["snapshot"]["goal_status"],
            "complete",
        )

    def test_gap_dispatch_invalidates_the_scan_before_wait(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        self.work_accept(1)
        self.scan(
            "scan-ready",
            "work-accepted:effect-1",
            [self.gap("gap-2", "executable")],
        )

        self.dispatch(2, gap_id="gap-2")
        rejected = self.wait_ready("scan-ready", expected_exit=6)

        self.assertEqual(rejected["error"], "CONTINUATION_SCAN_REQUIRED")
        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )
        self.assertTrue(shown["snapshot"]["continuation_scan"]["stale"])
        self.assertEqual(shown["snapshot"]["attempts"][1]["status"], "pending_dispatch")

    def test_scan_rejects_malformed_gap_without_changing_state(self) -> None:
        initialized = self.goal_init()
        rejected = self.scan(
            "scan-invalid",
            "goal-initialized",
            [
                {
                    "gap_id": "gap-invalid",
                    "statement": "Missing evidence",
                    "classification": "executable",
                }
            ],
            expected_exit=2,
        )
        self.assertEqual(rejected["error"], "INVALID_COMPLETION_GAP")
        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )
        self.assertEqual(shown["state_version"], initialized["state_version"])

    def test_scan_enforces_classification_specific_fields(self) -> None:
        initialized = self.goal_init()
        invalid_gaps = [
            self.gap("gap-running", "running"),
            self.gap(
                "gap-blocked",
                "blocked",
                recheck_trigger="dependency changes",
            ),
            self.gap(
                "gap-user",
                "needs_user",
                blocker="scope decision required",
            ),
            self.gap(
                "gap-executable",
                "executable",
                covered_by_work_item="work-uncreated",
            ),
            self.gap(
                "gap-out",
                "out_of_scope",
                covered_by_work_item="work-uncreated",
            ),
        ]

        for index, gap in enumerate(invalid_gaps, start=1):
            with self.subTest(gap=gap):
                rejected = self.scan(
                    f"scan-invalid-{index}",
                    "goal-initialized",
                    [gap],
                    expected_exit=2,
                )
                self.assertEqual(rejected["error"], "INVALID_COMPLETION_GAP")

        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )
        self.assertEqual(shown["state_version"], initialized["state_version"])

    def test_wait_allows_only_covered_or_non_executable_gaps(self) -> None:
        self.goal_init()
        recorded = self.scan(
            "scan-blocked",
            "goal-initialized",
            [
                self.gap(
                    "gap-blocked",
                    "blocked",
                    blocker="dependency unavailable",
                    recheck_trigger="dependency changes",
                ),
                self.gap(
                    "gap-user",
                    "needs_user",
                    blocker="scope decision required",
                    recheck_trigger="user decision",
                ),
                self.gap("gap-out", "out_of_scope"),
            ],
        )
        self.assertEqual(recorded["next_action"], "report-needs-user")
        ready = self.wait_ready("scan-blocked")
        self.assertEqual(ready["next_action"], "report-needs-user")

    def test_wait_rejects_an_uncovered_scoutable_gap(self) -> None:
        self.goal_init()
        self.scan(
            "scan-scout",
            "goal-initialized",
            [self.gap("gap-scout", "scoutable")],
        )

        rejected = self.wait_ready("scan-scout", expected_exit=6)

        self.assertEqual(rejected["error"], "CONTINUATION_WORK_REMAINS")

    def test_running_gap_requires_acknowledged_active_identity_chain(self) -> None:
        self.goal_init()
        self.dispatch(1)

        rejected = self.scan(
            "scan-unacknowledged",
            "dispatch-begin:effect-1",
            [
                self.gap(
                    "gap-1",
                    "running",
                    covered_by_work_item="work-1",
                    recheck_trigger="worker handback",
                )
            ],
            expected_exit=6,
        )

        self.assertEqual(rejected["error"], "WORK_IDENTITY_MISMATCH")

    def test_scan_cannot_omit_an_active_work_item(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)

        rejected = self.scan(
            "scan-omits-running",
            "dispatch-ack:effect-1",
            [],
            expected_exit=6,
        )

        self.assertEqual(
            rejected["error"],
            "CONTINUATION_GAP_COVERAGE_MISMATCH",
        )

    def test_goal_complete_requires_a_fresh_empty_scan(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        self.work_accept(1)

        rejected = self.run_cli(
            "goal-complete",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            expected_exit=6,
        )
        self.assertEqual(rejected["error"], "CONTINUATION_SCAN_REQUIRED")

    def test_goal_complete_rejects_out_of_scope_gap_until_final_scan_is_empty(
        self,
    ) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        self.work_accept(1)
        self.scan(
            "scan-out-of-scope",
            "work-accepted:effect-1",
            [self.gap("gap-adjacent", "out_of_scope")],
        )

        rejected = self.run_cli(
            "goal-complete",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            expected_exit=6,
        )

        self.assertEqual(rejected["error"], "CONTINUATION_WORK_REMAINS")

    def test_gap_dispatch_rejects_empty_work_contract_fields(self) -> None:
        self.goal_init()
        scanned = self.scan(
            "scan-ready",
            "goal-initialized",
            [self.gap("gap-ready", "executable")],
        )

        rejected = self.run_cli(
            "dispatch-begin",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
            "--coordinator-id",
            "coord-a",
            "--work-item-id",
            "work-empty",
            "--attempt-id",
            "attempt-empty",
            "--worker-id",
            "writer-empty",
            "--task-handle",
            "task-empty",
            "--surface",
            "existing-task",
            "--input-version",
            "sha256:empty",
            "--effect-id",
            "effect-empty",
            "--cycle-id",
            "cycle-continuation",
            "--effect-class",
            "dispatch",
            "--gap-id",
            "gap-ready",
            "--deliverable",
            "",
            "--verification",
            "",
            "--claim",
            "",
            expected_exit=6,
        )

        self.assertEqual(rejected["error"], "WORK_CONTRACT_INCOMPLETE")
        shown = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )
        self.assertEqual(shown["state_version"], scanned["state_version"])

    def test_goal_complete_rejects_crossed_multi_work_identity(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        self.work_accept(1)
        self.scan(
            "scan-second",
            "work-accepted:effect-1",
            [self.gap("gap-2", "executable")],
        )
        self.dispatch(2, gap_id="gap-2")
        self.acknowledge(2)
        self.handback(2)
        self.work_accept(2)
        self.scan("scan-final", "work-accepted:effect-2", [])
        snapshot = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )["snapshot"]

        crossed_effects = deepcopy(snapshot)
        crossed_effects["external_effects"][0]["work_item_id"] = "work-2"
        crossed_effects["external_effects"][1]["work_item_id"] = "work-1"
        with self.assertRaises(TransitionError) as effect_error:
            complete_goal(crossed_effects)
        self.assertEqual(
            effect_error.exception.code,
            "WORK_IDENTITY_MISMATCH",
        )

        crossed_claims = deepcopy(snapshot)
        crossed_claims["claims"][0]["work_item_id"] = "work-2"
        crossed_claims["claims"][1]["work_item_id"] = "work-1"
        with self.assertRaises(TransitionError) as claim_error:
            complete_goal(crossed_claims)
        self.assertEqual(
            claim_error.exception.code,
            "WORK_IDENTITY_MISMATCH",
        )

        for field, value in (
            ("goal_id", "GOAL-OTHER"),
            ("worker_id", "writer-other"),
            ("task_handle", "task-other"),
            ("input_version", "sha256:other"),
        ):
            with self.subTest(effect_field=field):
                drifted = deepcopy(snapshot)
                drifted["external_effects"][0][field] = value
                with self.assertRaises(TransitionError) as drift_error:
                    complete_goal(drifted)
                self.assertEqual(
                    drift_error.exception.code,
                    "WORK_IDENTITY_MISMATCH",
                )

        wrong_owner = deepcopy(snapshot)
        wrong_owner["claims"][0]["owner_id"] = "writer-other"
        with self.assertRaises(TransitionError) as owner_error:
            complete_goal(wrong_owner)
        self.assertEqual(
            owner_error.exception.code,
            "WORK_IDENTITY_MISMATCH",
        )

    def test_work_accept_rejects_a_crossed_effect_before_mutation(self) -> None:
        self.goal_init()
        self.dispatch(1)
        self.acknowledge(1)
        self.handback(1)
        snapshot = self.run_cli(
            "show",
            "--scope-key",
            "repo:continuation",
            "--goal-id",
            "GOAL-CONTINUATION",
        )["snapshot"]

        second_work = deepcopy(snapshot["work_items"][0])
        second_work["work_item_id"] = "work-2"
        second_work["candidate_identity"] = "sha256:candidate-2"
        second_work["input_version"] = "sha256:input-2"
        snapshot["work_items"].append(second_work)

        second_attempt = deepcopy(snapshot["attempts"][0])
        second_attempt.update(
            {
                "attempt_id": "attempt-2",
                "work_item_id": "work-2",
                "worker_id": "writer-2",
                "task_handle": "task-2",
                "input_version": "sha256:input-2",
                "artifact_refs": ["candidate-2.txt"],
            }
        )
        snapshot["attempts"].append(second_attempt)

        second_effect = deepcopy(snapshot["external_effects"][0])
        second_effect.update(
            {
                "effect_id": "effect-2",
                "work_item_id": "work-2",
                "attempt_id": "attempt-2",
                "worker_id": "writer-2",
                "task_handle": "task-2",
                "input_version": "sha256:input-2",
            }
        )
        snapshot["external_effects"].append(second_effect)

        second_claim = deepcopy(snapshot["claims"][0])
        second_claim.update(
            {
                "claim_id": "attempt-2:claim:1",
                "work_item_id": "work-2",
                "attempt_id": "attempt-2",
                "owner_id": "writer-2",
                "scope": "scope-2/",
            }
        )
        second_work["write_and_resource_claims"] = ["scope-2/"]
        snapshot["claims"].append(second_claim)
        snapshot["external_effects"][0]["work_item_id"] = "work-2"
        original = deepcopy(snapshot)

        with self.assertRaises(TransitionError) as crossed:
            accept_work(
                snapshot,
                coordinator_id="coord-a",
                effect_id="effect-1",
                verification=["work-1 checks passed"],
                review_decision="approved",
                reviewer_surface="coordinator",
            )

        self.assertEqual(crossed.exception.code, "WORK_IDENTITY_MISMATCH")
        self.assertEqual(snapshot, original)


class ContinuationDocumentationTests(unittest.TestCase):
    def test_proposal_is_integrated_into_delivery_partner(self) -> None:
        skill = (REPO_ROOT / "delivery-partner" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        reference_path = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "continuation-discovery.md"
        )
        reference = reference_path.read_text(encoding="utf-8")
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertTrue(reference_path.is_file())
        self.assertIn("references/continuation-discovery.md", skill)
        self.assertIn("continuation-scan", reference)
        self.assertIn("wait-ready", reference)
        self.assertNotIn("## 设计计划", readme)
        self.assertFalse(
            (
                REPO_ROOT
                / "docs"
                / "plan"
                / "codex-task-orchestrator-autonomous-continuation.md"
            ).exists()
        )


if __name__ == "__main__":
    unittest.main()
