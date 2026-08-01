from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "delivery-partner" / "SKILL.md"


class DeliveryContractTests(unittest.TestCase):
    def test_main_protocol_routes_every_reference_directly(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        for reference in (
            "references/delivery-protocol.md",
            "references/state-files.md",
            "references/work-roots.md",
            "references/runtime-and-portability.md",
            "references/codex-host-adapter.md",
        ):
            self.assertIn(reference, text)

    def test_main_protocol_keeps_minimal_invariants(self) -> None:
        text = " ".join(SKILL.read_text(encoding="utf-8").split())
        for required in (
            "accepted Product Partner handoff",
            "exact work root",
            "already accepted bounded goal",
            "non-overlapping",
            "read-only Researchers",
            "current conversation may be a",
            "A candidate change invalidates every review",
            "requested and effective configurations",
            "The coordinator is the only writer",
        ):
            self.assertIn(required, text)

    def test_removed_engine_references_are_not_installed(self) -> None:
        root = REPO_ROOT / "delivery-partner"
        removed = (
            "references/state-persistence.md",
            "references/topology-and-capacity.md",
            "references/task-contracts-and-state.md",
            "scripts/delivery_state.py",
            "scripts/orchestration_core.py",
            "scripts/bounded_execution.py",
            "scripts/work_queue.py",
            "scripts/delivery.py",
        )
        for relative in removed:
            self.assertFalse((root / relative).exists(), relative)

    def test_state_contract_is_file_only_and_candidate_bound(self) -> None:
        text = " ".join(
            (
                REPO_ROOT / "delivery-partner" / "references" / "state-files.md"
            ).read_text(encoding="utf-8").split()
        )
        for required in (
            "GOAL.md",
            "research/RES-NNN.md",
            "work/W-NNN.md",
            "reviews/<work>/<candidate>/R-NNN.md",
            "COMPLETE.md",
            "git:<full-oid>",
            "sha256:<digest>",
            "requested model",
            "effective model",
            "The coordinator is the only writer",
            "not change the candidate",
            "exact immutable locator",
            "digest without a locator",
            "Source task: none",
            "valid only for final integration",
        ):
            self.assertIn(required.lower(), text.lower())

    def test_reintegration_is_evidence_gated_and_review_bound(self) -> None:
        protocol = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "delivery-protocol.md"
        ).read_text(encoding="utf-8")
        state = (
            REPO_ROOT / "delivery-partner" / "references" / "state-files.md"
        ).read_text(encoding="utf-8")
        adapter = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "codex-host-adapter.md"
        ).read_text(encoding="utf-8")
        for required in (
            "Target-Base Advance and Reintegration",
            "rebuild-required",
            "evidence-gated",
            "old contributor reviews may be cited as provenance only",
            "database schema or migration changes",
        ):
            self.assertIn(required, protocol)
        for required in (
            "Reintegration policy",
            "Candidate lineage",
            "Original base",
            "Target base",
            "Reintegration evidence",
        ):
            self.assertIn(required, state)
        self.assertIn("Reintegration Evidence", adapter)
        self.assertIn("reviews of the accepted contributor remain", adapter)

    def test_portability_contract_requires_no_runtime(self) -> None:
        text = (
            REPO_ROOT
            / "delivery-partner"
            / "references"
            / "runtime-and-portability.md"
        ).read_text(encoding="utf-8")
        for required in (
            "does not require Python",
            "SQLite",
            "a shell",
            "write or replace one exact file atomically",
            "RES-NNN",
            "W-NNN",
            "R-NNN",
        ):
            self.assertIn(required, text)


if __name__ == "__main__":
    unittest.main()
