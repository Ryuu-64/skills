from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]


class EvaluationRepositoryContractTests(unittest.TestCase):
    def test_hashed_repository_text_types_are_pinned_to_lf(self) -> None:
        rules = {
            line.strip()
            for line in (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        required = {
            f"*.{extension} text eol=lf"
            for extension in (
                "go",
                "js",
                "json",
                "md",
                "ps1",
                "py",
                "sh",
                "ts",
                "txt",
                "yaml",
                "yml",
            )
        }

        self.assertTrue(required <= rules, sorted(required - rules))
        self.assertNotIn("* text", rules)
        self.assertNotIn("* text=auto", rules)


if __name__ == "__main__":
    unittest.main()
