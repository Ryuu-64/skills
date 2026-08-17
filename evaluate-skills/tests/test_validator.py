from __future__ import annotations

import json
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


def write_evals(skill: Path, value: dict) -> Path:
    path = skill / "evals" / "evals.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


class ValidatorTests(unittest.TestCase):
    def test_minimal_skill_is_valid_without_evals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            report = target_check_report(skill)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["evals"]["status"], "not_found")
        self.assertEqual(report["behavior"]["status"], "not_run")

    def test_official_guide_evals_and_input_files_are_validated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            (skill / "evals" / "files").mkdir(parents=True)
            (skill / "evals" / "files" / "input.txt").write_text("input\n")
            write_evals(
                skill,
                {
                    "skill_name": "demo",
                    "evals": [
                        {
                            "id": 1,
                            "prompt": "Process evals/files/input.txt.",
                            "expected_output": "A useful result.",
                            "files": ["evals/files/input.txt"],
                            "assertions": ["The result uses the input."],
                        }
                    ],
                },
            )
            report = target_check_report(skill)

        self.assertEqual(report["status"], "pass", report["errors"])
        self.assertEqual(report["evals"]["status"], "valid")
        self.assertEqual(report["evals"]["case_count"], 1)

    def test_assertions_may_be_omitted_before_first_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            write_evals(
                skill,
                {
                    "skill_name": "demo",
                    "evals": [
                        {
                            "id": "first",
                            "prompt": "Try it.",
                            "expected_output": "A result.",
                        }
                    ],
                },
            )
            report = validator.validate(skill, common.yaml_module())

        self.assertEqual(report["status"], "pass", report["errors"])

    def test_invalid_frontmatter_reports_normative_fields(self) -> None:
        fixture = REPO_ROOT / "evaluate-skills/tests/fixtures/invalid-frontmatter"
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

    def test_invalid_evals_fail_closed_without_private_extensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            write_evals(
                skill,
                {
                    "skill_name": "wrong",
                    "evals": [
                        {
                            "id": "duplicate",
                            "prompt": "",
                            "expected_output": "Result.",
                            "files": ["../secret.txt"],
                            "assertions": [""],
                        },
                        {
                            "id": "duplicate",
                            "prompt": "Try.",
                            "expected_output": "Result.",
                        },
                    ],
                },
            )
            report = target_check_report(skill)

        codes = {finding["code"] for finding in report["errors"]}
        self.assertTrue(
            {
                "evals.skill_name",
                "evals.case.id",
                "evals.case.prompt",
                "evals.case.file_path",
                "evals.case.assertions",
            }
            <= codes
        )

    def test_explicit_missing_evals_path_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            report = target_check_report(skill, evals_path=skill / "missing.json")

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "evals.missing")

    def test_structure_only_check_does_not_bind_comparison_to_its_evals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill = write_skill(Path(tmp))
            write_evals(skill, {"skill_name": "wrong", "evals": []})
            report = target_check_report(skill, check_evals=False)

        self.assertEqual(report["status"], "pass", report["errors"])
        self.assertEqual(report["evals"]["status"], "not_run")


if __name__ == "__main__":
    unittest.main()
