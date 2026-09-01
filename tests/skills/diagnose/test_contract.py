from pathlib import Path
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL = REPO_ROOT / "diagnose" / "SKILL.md"
WORKFLOW = REPO_ROOT / "diagnose" / "references" / "diagnosis-workflow.md"


class DiagnoseContractTests(unittest.TestCase):
    def test_unknown_cause_scope_and_hypotheses_precede_root_cause(self):
        raw = SKILL.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(raw.split("---", 2)[1])
        description = frontmatter["description"]
        body = " ".join(WORKFLOW.read_text(encoding="utf-8").split())

        self.assertIn("unknown or disputed cause", description)
        self.assertIn("references/diagnosis-workflow.md", raw)
        self.assertIn("generate 3–5 ranked hypotheses", body)
        self.assertIn("Enter Phase 5 only when probe results narrow the root cause", body)

        tasks = REPO_ROOT / "evals" / "harbor" / "cases" / "diagnose"
        ids = {path.parent.name for path in tasks.glob("*/task.toml")}
        self.assertIn("rejects-known-implementation", ids)
        self.assertIn("builds-evidence-led-report", ids)


if __name__ == "__main__":
    unittest.main()
