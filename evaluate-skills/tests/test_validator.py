from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from skill_validation import common, validator  # noqa: E402
from target_checks import target_check_report  # noqa: E402


def write_skill(root: Path, name: str = "demo") -> Path:
    skill = root / name
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Use when testing {name}.\n---\n\n# {name}\n",
        encoding="utf-8",
    )
    return skill


class ValidatorTests(unittest.TestCase):
    def test_minimal_skill_is_structurally_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            report = target_check_report(skill)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["behavior"]["status"], "not_run")

    def test_invalid_frontmatter_reports_normative_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "invalid-frontmatter"
            fixture.mkdir()
            (fixture / "SKILL.md").write_text(
                """---
name: Bad_Name
description: Use when testing hard frontmatter failures.
compatibility: 42
metadata:
  version: 1
allowed-tools:
  - Read
unexpected: true
---

# Invalid Frontmatter
""",
                encoding="utf-8",
            )
            report = validator.validate(fixture, common.yaml_module())
        codes = {finding["code"] for finding in report["errors"]}
        self.assertTrue(
            {
                "frontmatter.unknown_key",
                "name.format",
                "compatibility.format",
                "metadata.type",
                "allowed_tools.type",
            }
            <= codes
        )

    def test_non_string_frontmatter_key_is_a_finding_not_a_tool_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            (skill / "SKILL.md").write_text(
                "---\nname: demo\ndescription: Test.\n1: invalid\n---\n\n# Demo\n"
            )
            report = target_check_report(skill)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "frontmatter.unknown_key")


if __name__ == "__main__":
    unittest.main()
