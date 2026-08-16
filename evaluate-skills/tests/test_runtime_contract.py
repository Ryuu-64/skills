from pathlib import Path
import sys
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import runtime_contract


class RuntimeContractTests(unittest.TestCase):
    def test_skill_package_owns_the_runtime_contract(self) -> None:
        skill = (REPO_ROOT / "evaluate-skills" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        portability = (
            REPO_ROOT / "evaluate-skills" / "references" / "portability.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Python 3.11+", skill)
        self.assertIn("Python 3.11", portability)

    def test_runtime_accepts_supported_python_releases(self) -> None:
        self.assertEqual(runtime_contract.MINIMUM_PYTHON, (3, 11))
        for observed in ((3, 11, 0), (3, 12, 13), (3, 14, 6), (3, 15, 0)):
            runtime_contract.require_python_runtime(observed)

        for observed in ((3, 9, 6), (3, 10, 99)):
            with self.subTest(observed=observed), self.assertRaisesRegex(
                SystemExit,
                rf"requires Python 3\.11\+; observed {observed[0]}\.{observed[1]}\.{observed[2]}",
            ):
                runtime_contract.require_python_runtime(observed)

    def test_every_public_entrypoint_enforces_the_runtime_contract(self) -> None:
        for name in (
            "harbor_adapter_runner.py",
            "harbor_response_only.py",
            "promote_baseline.py",
            "validate_baselines.py",
            "evaluate.py",
            "validate_skill.py",
        ):
            with self.subTest(name=name):
                text = (SCRIPTS / name).read_text(encoding="utf-8")
                self.assertIn("from runtime_contract import require_python_runtime", text)
                self.assertIn("require_python_runtime()", text)


if __name__ == "__main__":
    unittest.main()
