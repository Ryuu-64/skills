import importlib.util
import tempfile
import tomllib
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
ADAPTER_PATH = REPO / "evals/delivery-partner/harbor/adapter/src/delivery_partner_harbor_adapter/adapter.py"
ADAPTER_SPEC = importlib.util.spec_from_file_location(
    "delivery_partner_harbor_adapter", ADAPTER_PATH
)
adapter = importlib.util.module_from_spec(ADAPTER_SPEC)
assert ADAPTER_SPEC.loader is not None
ADAPTER_SPEC.loader.exec_module(adapter)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class DeliveryPartnerHarborContractTests(unittest.TestCase):
    def test_adapter_generates_complete_deterministic_harbor_tasks(self):
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_root = Path(first)
            second_root = Path(second)
            first_counts = adapter.DeliveryPartnerHarborAdapter(CASES, first_root).run(
                overwrite=True
            )
            second_counts = adapter.DeliveryPartnerHarborAdapter(CASES, second_root).run(
                overwrite=True
            )

            self.assertEqual(first_counts, (len(cases), 0, len(cases)))
            self.assertEqual(second_counts, first_counts)
            self.assertEqual(
                adapter.tree_manifest(first_root), adapter.tree_manifest(second_root)
            )
            self.assertEqual(
                sorted(path.name for path in first_root.iterdir()),
                sorted(case["id"] for case in cases),
            )
            for task in first_root.iterdir():
                for relative in (
                    "case.yaml",
                    "instruction.md",
                    "task.toml",
                    "environment/Dockerfile",
                    "tests/Dockerfile",
                    "tests/test.sh",
                ):
                    self.assertTrue((task / relative).is_file(), task / relative)
                judge_path = task / "tests/semantic/judge.toml"
                if judge_path.is_file():
                    judge = tomllib.loads(judge_path.read_text(encoding="utf-8"))
                    self.assertEqual(judge["judge"]["judge"], "codex")
                    self.assertEqual(judge["judge"]["model"], "deepseek-v4-pro")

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
