from pathlib import Path
import unittest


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


if __name__ == "__main__":
    unittest.main()
