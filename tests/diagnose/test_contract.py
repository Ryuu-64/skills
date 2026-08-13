from pathlib import Path
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "diagnose" / "SKILL.md"
WORKFLOW = REPO_ROOT / "diagnose" / "references" / "diagnosis-workflow.md"


class DiagnoseContractTests(unittest.TestCase):
    def test_known_fix_routes_to_implementation_and_hypotheses_precede_root_cause(self):
        raw = SKILL.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(raw.split("---", 2)[1])
        description = frontmatter["description"]
        body = " ".join(WORKFLOW.read_text(encoding="utf-8").split())

        self.assertIn(
            "Do not use when the root cause and approved fix are already known",
            description,
        )
        self.assertIn("use normal implementation", description)
        self.assertIn("references/diagnosis-workflow.md", raw)
        self.assertIn("generate 3–5 ranked hypotheses", body)
        self.assertIn("Enter Phase 5 only when probe results narrow the root cause", body)

        cases = yaml.safe_load(
            (REPO_ROOT / "evals" / "diagnose" / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )["cases"]
        ids = {case["id"] for case in cases}
        self.assertIn("rejects-known-implementation", ids)
        self.assertIn("builds-evidence-led-report", ids)


if __name__ == "__main__":
    unittest.main()
