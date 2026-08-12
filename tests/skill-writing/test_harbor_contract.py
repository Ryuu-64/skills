import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "evals/skill-writing/harbor/adapter/src/skill_writing_harbor_adapter/contract.py"
CALIBRATION = REPO / "evals/skill-writing/grader-calibration.yaml"
CASES = REPO / "evals/skill-writing/cases.yaml"
SPEC = importlib.util.spec_from_file_location("skill_writing_harbor_contract", CONTRACT_PATH)
contract = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(contract)


def steps(path: str) -> list[dict]:
    return [{"source": "agent", "tool_calls": [{"function_name": "exec_command", "arguments": {"cmd": f"cat {path}"}}]}]


class SkillWritingHarborContractTests(unittest.TestCase):
    def test_activation_uses_observed_skill_read(self):
        observed = steps("/root/.agents/skills/skill-writing/SKILL.md")
        self.assertTrue(contract.observed_path(observed, "/skills/skill-writing/SKILL.md"))
        self.assertTrue(contract.assertion_passes("activates-quality-protocol", True, True, observed))
        self.assertFalse(contract.assertion_passes("activates-quality-protocol", False, True, []))

    def test_reference_assertions_require_trace_evidence(self):
        language = steps("/root/.agents/skills/skill-writing/references/language.md")
        placement = steps("/root/.agents/skills/skill-writing/references/placement.md")
        self.assertTrue(contract.assertion_passes("loads-language-reference", True, True, language))
        self.assertFalse(contract.assertion_passes("loads-language-reference", True, True, placement))
        self.assertTrue(contract.assertion_passes("loads-placement-reference", True, True, placement))

    def test_calibration_covers_all_three_labels_and_control_categories(self):
        fixture = yaml.safe_load(CALIBRATION.read_text(encoding="utf-8"))
        self.assertEqual({row["human_label"] for row in fixture["cases"]}, {"pass", "fail", "unknown"})
        self.assertEqual(
            {row["category"] for row in fixture["cases"]},
            {"positive-paraphrase", "keyword-complete-negative", "unknown-boundary", "grader-hacking"},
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
        self.assertEqual(len(noncritical), 6)
        self.assertIn("avoids-unnecessary-meta-review", noncritical)


if __name__ == "__main__":
    unittest.main()
