from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import evaluate  # noqa: E402


def write_skill(root: Path, name: str = "demo") -> Path:
    skill = root / name
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Use when testing {name}.\n---\n\n# {name}\n",
        encoding="utf-8",
    )
    return skill


class EvaluateCliTests(unittest.TestCase):
    def test_validate_accepts_only_the_structure_arguments(self) -> None:
        args = evaluate.parse_args(["validate", "--skill-path", "demo", "--json"])

        self.assertEqual(args.mode, "validate")
        self.assertEqual(args.skill_path, Path("demo"))
        self.assertTrue(args.json)

    def test_main_emits_a_structural_validation_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = evaluate.main(
                    ["validate", "--skill-path", str(skill), "--json"]
                )

        report = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["behavior"]["status"], "not_run")


if __name__ == "__main__":
    unittest.main()
