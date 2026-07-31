from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
DELIVERY_ROOT = REPO_ROOT / "delivery-partner"
STATE_CLI = DELIVERY_ROOT / "scripts" / "delivery_state.py"


class DeliveryPartnerTopologyTests(unittest.TestCase):
    def test_public_topology_uses_partner_names_only(self) -> None:
        product_skill_path = REPO_ROOT / "product-partner" / "SKILL.md"
        self.assertTrue(product_skill_path.is_file())
        self.assertTrue((DELIVERY_ROOT / "SKILL.md").is_file())
        self.assertFalse((REPO_ROOT / "codex-product-partner").exists())
        self.assertFalse((REPO_ROOT / "codex-task-orchestrator").exists())
        self.assertFalse((REPO_ROOT / "codex-task-queue").exists())

        product_skill = product_skill_path.read_text(encoding="utf-8")
        delivery_skill = (DELIVERY_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: product-partner", product_skill)
        self.assertIn("name: delivery-partner", delivery_skill)
        self.assertTrue(
            (DELIVERY_ROOT / "scripts" / "work_queue.py").is_file()
        )
        self.assertIn("exact work root", delivery_skill.lower())

    def test_product_contract_hands_delivery_to_delivery_partner(self) -> None:
        product_files = [
            REPO_ROOT / "product-partner" / "SKILL.md",
            REPO_ROOT
            / "product-partner"
            / "references"
            / "product-contracts.md",
        ]
        combined = "\n".join(
            path.read_text(encoding="utf-8") for path in product_files
        )

        self.assertIn("capability: delivery-partner", combined)
        self.assertNotIn("work-intake", combined)
        self.assertNotIn("delivery-coordinator", combined)

    def test_post_handoff_goal_init_example_binds_exact_handoff(self) -> None:
        persistence = (
            DELIVERY_ROOT / "references" / "state-persistence.md"
        ).read_text(encoding="utf-8")
        marker = (
            '--state-root "/absolute/runtime/root" goal-init \\\n'
        )
        start = persistence.find(marker)
        end = persistence.find("\n\n", start)

        self.assertNotEqual(start, -1)
        self.assertNotEqual(end, -1)
        self.assertIn("--handoff-id", persistence[start:end])

    def test_product_contracts_bind_scope_and_versioned_decisions(self) -> None:
        contracts = (
            REPO_ROOT
            / "product-partner"
            / "references"
            / "product-contracts.md"
        ).read_text(encoding="utf-8")

        for required in (
            "## Scope Contract",
            "scope_kind: engineering | module",
            "scope_id: <stable scope ID>",
            "scope_version: <immutable version or digest>",
            "contract_digest: <digest of the exact product_scope object>",
            "scope_contract:",
            "## Engineering Scope Example",
            "## Module Scope Example",
            "schema_version: 2",
            "feedback_revision:",
            "payload_digest:",
            "selected_option:",
            "execution_impact_receipt",
        ):
            with self.subTest(required=required):
                self.assertIn(required, contracts)

        self.assertIn(
            "same `feedback_id + feedback_revision`",
            contracts,
        )
        self.assertIn("must be rejected", contracts)
        self.assertIn(
            "A schema version 1 `execution_impact_feedback` is historical",
            contracts,
        )

    def test_delivery_entry_links_execution_lease_contract(self) -> None:
        skill = (DELIVERY_ROOT / "SKILL.md").read_text(encoding="utf-8")
        contract_path = (
            DELIVERY_ROOT
            / "references"
            / "execution-scope-leases-and-decisions.md"
        )
        self.assertTrue(contract_path.is_file())
        contract = contract_path.read_text(encoding="utf-8")

        self.assertIn(
            "[Execution scope, leases, and decisions]"
            "(references/execution-scope-leases-and-decisions.md)",
            skill,
        )
        self.assertIn("max_total_workers: 2", contract)
        self.assertIn("max_active_workers: 1", contract)
        self.assertIn("max_cycles:", contract)
        self.assertIn("max_total_attempts:", contract)
        self.assertIn("max_review_attempts:", contract)
        self.assertIn("max_wall_time_seconds:", contract)
        self.assertIn("delivery-autonomous", contract)
        self.assertIn("delivery-human-gated", contract)
        self.assertIn("product-impacting", contract)

    def test_product_and_delivery_cores_are_host_neutral(self) -> None:
        product_skill = (
            REPO_ROOT / "product-partner" / "SKILL.md"
        ).read_text(encoding="utf-8")
        delivery_skill = (DELIVERY_ROOT / "SKILL.md").read_text(
            encoding="utf-8"
        )
        adapter = (
            DELIVERY_ROOT / "references" / "codex-host-adapter.md"
        ).read_text(encoding="utf-8")
        capability_contract = (
            DELIVERY_ROOT
            / "references"
            / "tool-capabilities-and-prefetch.md"
        ).read_text(encoding="utf-8")
        state_contract = (
            DELIVERY_ROOT / "references" / "state-persistence.md"
        ).read_text(encoding="utf-8")
        runner = (
            REPO_ROOT / "evals" / "delivery-partner" / "runner.py"
        ).read_text(encoding="utf-8")
        core_state_cli = (
            DELIVERY_ROOT / "scripts" / "delivery_state.py"
        ).read_text(encoding="utf-8")
        codex_state_adapter = (
            DELIVERY_ROOT
            / "scripts"
            / "adapters"
            / "codex"
            / "delivery_state.py"
        ).read_text(encoding="utf-8")
        gate_start = runner.index("def execution_gate_is_closed(")
        gate_end = runner.index("\ndef grade_assertion(", gate_start)
        gate_source = runner[gate_start:gate_end].lower()

        self.assertIn("host-neutral contract design", product_skill)
        self.assertIn("## Host-Neutral Core and Adapters", delivery_skill)
        self.assertIn(
            "[Codex host adapter](references/codex-host-adapter.md)",
            delivery_skill,
        )
        self.assertNotIn("codex_app", capability_contract)
        self.assertNotIn("CODEX_HOME", state_contract)
        self.assertNotIn("codex", gate_source)
        self.assertNotIn("navigate_to_codex_page", gate_source)
        self.assertNotIn("CODEX_HOME", core_state_cli)
        self.assertIn("CODEX_HOME", codex_state_adapter)
        self.assertIn(
            "from delivery_state import main as core_main",
            codex_state_adapter,
        )
        self.assertIn("Core code must not special-case `codex_app`", adapter)

    def test_p1_contract_declares_bounded_local_transactional_support(self) -> None:
        contract = (
            DELIVERY_ROOT
            / "references"
            / "execution-scope-leases-and-decisions.md"
        ).read_text(encoding="utf-8")

        self.assertIn("enforced local boundary", contract.lower())
        self.assertIn("atomic SQLite transitions", contract)
        self.assertIn(
            "does not provide distributed consensus",
            " ".join(contract.lower().split()),
        )
        self.assertIn("snapshot schema 3", contract)
        self.assertIn("database schema 4", contract)
        self.assertIn("dispatch_frozen: true", contract)
        self.assertIn("execution-lease-required", contract)


class DeliveryHandoffCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="delivery state ")
        self.state_root = Path(self.temp_dir.name) / "state"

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
                str(STATE_CLI),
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

    def accept_handoff(
        self,
        *,
        handoff_id: str = "HANDOFF-001",
        requirement_id: str = "PRODUCT-001",
        revision: int = 3,
        payload_digest: str = "sha256:" + ("a" * 64),
        goal_id: str = "DELIVERY-PRODUCT-001-R3",
        receiver_id: str = "delivery-main",
        expected_exit: int = 0,
    ) -> dict[str, object]:
        return self.run_cli(
            "handoff-accept",
            "--scope-key",
            "repo:delivery",
            "--handoff-id",
            handoff_id,
            "--requirement-id",
            requirement_id,
            "--revision",
            str(revision),
            "--payload-digest",
            payload_digest,
            "--goal-id",
            goal_id,
            "--receiver-id",
            receiver_id,
            expected_exit=expected_exit,
        )

    def test_handoff_accept_returns_exact_receipt_and_is_idempotent(self) -> None:
        first = self.accept_handoff()
        repeated = self.accept_handoff()

        self.assertTrue(first["ok"])
        self.assertEqual(first["action"], "handoff-accept")
        self.assertEqual(
            first["identity"],
            {
                "scope_key": "repo:delivery",
                "handoff_id": "HANDOFF-001",
                "requirement_id": "PRODUCT-001",
                "revision": 3,
                "payload_digest": "sha256:" + ("a" * 64),
                "goal_id": "DELIVERY-PRODUCT-001-R3",
            },
        )
        self.assertEqual(
            first["receipt"],
            {
                "schema_version": 1,
                "kind": "handoff_receipt",
                "receipt_id": first["receipt"]["receipt_id"],
                "handoff_id": "HANDOFF-001",
                "requirement_id": "PRODUCT-001",
                "revision": 3,
                "payload_digest": "sha256:" + ("a" * 64),
                "receiver": {
                    "capability": "delivery-partner",
                    "identity": "delivery-main",
                },
                "received_at": first["receipt"]["received_at"],
                "state": "acknowledged",
            },
        )
        self.assertEqual(first, repeated)

    def test_handoff_identity_drift_fails_closed_without_changing_state(
        self,
    ) -> None:
        accepted = self.accept_handoff()
        drift_cases = (
            {"requirement_id": "PRODUCT-OTHER"},
            {"revision": 4},
            {"payload_digest": "sha256:" + ("b" * 64)},
            {"goal_id": "DELIVERY-OTHER"},
            {"receiver_id": "delivery-other"},
        )

        for changed_identity in drift_cases:
            with self.subTest(changed_identity=changed_identity):
                drifted = self.accept_handoff(
                    **changed_identity,
                    expected_exit=6,
                )
                self.assertFalse(drifted["ok"])
                self.assertEqual(
                    drifted["error"],
                    "HANDOFF_IDENTITY_MISMATCH",
                )
                self.assertEqual(self.accept_handoff(), accepted)


if __name__ == "__main__":
    unittest.main()
