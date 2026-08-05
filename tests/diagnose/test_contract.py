from pathlib import Path
import unittest

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "diagnose" / "SKILL.md"


class DiagnoseContractTests(unittest.TestCase):
    def test_known_fix_routes_to_implementation_and_hypotheses_precede_root_cause(self):
        raw = SKILL.read_text(encoding="utf-8")
        frontmatter = yaml.safe_load(raw.split("---", 2)[1])
        description = frontmatter["description"]
        body = " ".join(raw.split("---", 2)[2].split())

        self.assertIn(
            "Do not use when the root cause and approved fix are already known",
            description,
        )
        self.assertIn("use normal implementation", description)
        self.assertIn(
            "命名根因前，先展示 3-5 个已排名、可证伪的假设",
            body,
        )
        self.assertIn("不得先给出根因结论、事后再补论证", body)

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
