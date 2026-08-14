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
    def test_installable_package_contains_only_protocol_resources(self):
        root = REPO / "skill-writing"
        files = {
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        self.assertEqual(
            files,
            {
                "SKILL.md",
                "references/evaluation.md",
                "references/multilingual.md",
            },
        )

    def test_activation_uses_observed_skill_read(self):
        observed = steps("/root/.agents/skills/skill-writing/SKILL.md")
        self.assertTrue(contract.observed_path(observed, "/skills/skill-writing/SKILL.md"))
        self.assertTrue(contract.assertion_passes("activates-quality-protocol", True, True, observed))
        self.assertFalse(contract.assertion_passes("activates-quality-protocol", False, True, []))

    def test_reference_assertions_require_trace_evidence(self):
        multilingual = steps(
            "/root/.agents/skills/skill-writing/references/multilingual.md"
        )
        unrelated = steps("/root/.agents/skills/skill-writing/SKILL.md")
        self.assertTrue(
            contract.assertion_passes(
                "loads-multilingual-reference", True, True, multilingual
            )
        )
        self.assertFalse(
            contract.assertion_passes(
                "loads-multilingual-reference", True, True, unrelated
            )
        )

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

    def test_behavior_suite_stays_bounded(self):
        cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))["cases"]
        self.assertGreaterEqual(len(cases), 6)
        self.assertLessEqual(len(cases), 8)

if __name__ == "__main__":
    unittest.main()
