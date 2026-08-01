from __future__ import annotations

import argparse
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from validate_repository import (  # noqa: E402
    behavior_inventory,
    discover_skills,
    discover_test_files,
    fast_report,
    positive_number,
    run_process,
    structure_check,
)


def write_skill(root: Path, name: str, *, runner: str | None = None) -> None:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: Demo.\n---\n", encoding="utf-8")
    eval_root = root / "evals" / name
    (eval_root / "baselines").mkdir(parents=True)
    (eval_root / "cases.yaml").write_text("cases: []\n", encoding="utf-8")
    (eval_root / "baselines" / "current.yaml").write_text("baseline: true\n", encoding="utf-8")
    if runner is not None:
        (eval_root / "runner.py").write_text(runner, encoding="utf-8")


class RepositoryValidatorTests(unittest.TestCase):
    def test_discovers_only_root_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "beta")
            write_skill(root, "alpha")
            nested = root / "group" / "nested"
            nested.mkdir(parents=True)
            (nested / "SKILL.md").write_text("nested\n", encoding="utf-8")

            self.assertEqual(discover_skills(root), ["alpha", "beta"])

    def test_structure_check_fails_closed_for_missing_cases_and_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo").mkdir()
            (root / "demo" / "SKILL.md").write_text("demo\n", encoding="utf-8")

            report = structure_check(root, ["demo"])

        self.assertEqual(report["status"], "fail")
        self.assertEqual(
            {error["code"] for error in report["errors"]},
            {"coverage.cases_missing", "coverage.baseline_missing"},
        )

    def test_behavior_inventory_only_reports_presence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "present", runner="raise SystemExit('do not run')\n")
            write_skill(root, "missing")

            inventory = behavior_inventory(root, ["missing", "present"])

        self.assertEqual(inventory["present"], ["present"])
        self.assertEqual(inventory["missing"], ["missing"])

    def test_discovers_unit_tests_in_tests_and_evals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative in ("tests/group/test_one.py", "evals/demo/test_two.py"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("pass\n", encoding="utf-8")
            (root / "tests" / "not_a_test.py").write_text("pass\n", encoding="utf-8")
            artifact_test = (
                root / "evals" / "demo" / "artifacts" / "test_third_party.py"
            )
            artifact_test.parent.mkdir(parents=True)
            artifact_test.write_text("raise RuntimeError('must not run')\n", encoding="utf-8")

            found = [path.relative_to(root).as_posix() for path in discover_test_files(root)]

        self.assertEqual(found, ["evals/demo/test_two.py", "tests/group/test_one.py"])

    def test_subprocess_failure_is_preserved_in_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_process(
                [sys.executable, "-c", "import sys; print('broken'); sys.exit(7)"],
                Path(tmp),
                timeout=5,
            )

        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["exit_code"], 7)
        self.assertIn("broken", result["stdout"])

    def test_subprocess_timeout_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_process(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                Path(tmp),
                timeout=0.01,
            )

        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["exit_code"])

    def test_timeout_rejects_nonfinite_and_nonpositive_values(self) -> None:
        for value in ("nan", "inf", "-inf", "0", "-1", "1e9999"):
            with self.subTest(value=value):
                with self.assertRaises(argparse.ArgumentTypeError):
                    positive_number(value)

        self.assertEqual(positive_number("0.25"), 0.25)

    @patch("validate_repository.unit_checks", return_value=[])
    @patch(
        "validate_repository.baseline_check",
        return_value={
            "id": "current-baselines",
            "status": "pass",
            "errors": [],
            "warnings": [],
        },
    )
    @patch("validate_repository.skill_checks", return_value=[])
    @patch(
        "validate_repository.structure_check",
        return_value={
            "id": "repository-structure",
            "status": "pass",
            "errors": [],
            "warnings": [],
        },
    )
    @patch(
        "validate_repository.behavior_inventory",
        return_value={"present": ["demo"], "missing": []},
    )
    @patch("validate_repository.discover_skills", return_value=["demo"])
    def test_fast_receipt_never_claims_behavior_or_full_validation(
        self,
        _discover_skills,
        _behavior_inventory,
        _structure_check,
        _skill_checks,
        _baseline_check,
        _unit_checks,
    ) -> None:
        report = fast_report(Path("/repo"), unit_timeout=5)

        self.assertEqual(report["mode"], "fast")
        self.assertEqual(report["validation_scope"], "deterministic")
        self.assertFalse(report["full_validation"])
        self.assertEqual(report["behavior"]["status"], "not_run")


if __name__ == "__main__":
    unittest.main()
