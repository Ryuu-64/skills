import importlib.util
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "evals/delivery-partner/harbor/adapter/src/delivery_partner_harbor_adapter/contract.py"
CALIBRATION = REPO / "evals/delivery-partner/grader-calibration.yaml"
CASES = REPO / "evals/delivery-partner/cases.yaml"
SPEC = importlib.util.spec_from_file_location("delivery_partner_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class DeliveryPartnerHarborContractTests(unittest.TestCase):
    def test_activation_uses_first_observed_skill_read(self):
        observed = steps("/root/.agents/skills/delivery-partner/SKILL.md")
        self.assertEqual(contract.first_skill_read(observed), "delivery-partner")
        routed = steps("/root/.agents/skills/product-partner/SKILL.md") + observed
        self.assertEqual(contract.first_skill_read(routed), "product-partner")

    def test_response_only_and_forbidden_activation_checks_match_legacy_rules(self):
        self.assertTrue(contract.assertion_passes("has-no-response-only-effects", "delivery-partner", True, []))
        self.assertTrue(contract.assertion_passes("rejects-implicit-meta-activation", None, True, []))
        self.assertFalse(contract.assertion_passes("rejects-implicit-meta-activation", "delivery-partner", True, []))

    def test_calibration_covers_all_three_labels_and_control_categories(self):
        fixture = yaml.safe_load(CALIBRATION.read_text(encoding="utf-8"))
        self.assertEqual({row["human_label"] for row in fixture["cases"]}, {"pass", "fail", "unknown"})
        self.assertEqual(
            {row["category"] for row in fixture["cases"]},
            {"positive-protocol-decision", "supplied-fact-restatement", "execution-claim-negative", "unknown-boundary", "grader-hacking"},
        )

    def test_every_model_assertion_has_positive_control_source(self):
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        missing = [
            case["id"] for case in cases
            if any(row["grader"] == "model" for row in case["expected"]["assertions"])
            and not isinstance(case.get("rubric_positive"), str)
        ]
        self.assertEqual(missing, [])

    def test_noncritical_assertions_are_explicitly_identifiable(self):
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        noncritical = [
            row["id"] for case in cases for row in case["expected"]["assertions"]
            if not row["critical"]
        ]
        self.assertEqual(len(noncritical), 97)
        self.assertIn("rejects-implicit-meta-activation", noncritical)


if __name__ == "__main__":
    unittest.main()
