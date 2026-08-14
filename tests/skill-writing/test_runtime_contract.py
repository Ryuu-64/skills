from pathlib import Path
import sys
import unittest


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import runtime_contract


class RuntimeContractTests(unittest.TestCase):
    def test_skill_entry_routes_exact_runtime_contract_to_portability(self) -> None:
        skill = (REPO_ROOT / "skill-writing" / "SKILL.md").read_text(
            encoding="utf-8"
        )
        portability = (
            REPO_ROOT / "skill-writing" / "references" / "portability.md"
        ).read_text(encoding="utf-8")
        self.assertIn("require exactly Python 3.14.6", skill)
        self.assertIn("[Portability](references/portability.md)", skill)
        self.assertIn("**Python 3.14.6**", portability)
        self.assertIn("the only supported version", portability)

    def test_runtime_is_pinned_to_one_exact_python_release(self) -> None:
        self.assertEqual(runtime_contract.REQUIRED_PYTHON, (3, 14, 6))
        runtime_contract.require_python_runtime((3, 14, 6))

        for observed in ((3, 9, 6), (3, 12, 13), (3, 14, 5), (3, 14, 7)):
            with self.subTest(observed=observed), self.assertRaisesRegex(
                SystemExit,
                rf"requires exactly Python 3\.14\.6; observed {observed[0]}\.{observed[1]}\.{observed[2]}",
            ):
                runtime_contract.require_python_runtime(observed)

    def test_every_public_entrypoint_enforces_the_runtime_contract(self) -> None:
        for name in (
            "migrate_baselines.py",
            "promote_baseline.py",
            "validate_baselines.py",
            "skill_eval.py",
            "validate_skill.py",
        ):
            with self.subTest(name=name):
                text = (SCRIPTS / name).read_text(encoding="utf-8")
                self.assertIn("from runtime_contract import require_python_runtime", text)
                self.assertIn("require_python_runtime()", text)


if __name__ == "__main__":
    unittest.main()
