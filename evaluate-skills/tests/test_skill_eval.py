from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "evaluate-skills" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evaluate import (  # noqa: E402
    behavior_report,
    main,
    parse_args,
    positive_number,
)
from repository_checks import (  # noqa: E402
    baseline_check,
    behavior_inventory,
    discover_skills,
    discover_test_files,
    program_check_report,
    structure_check,
)
from regression_check import (  # noqa: E402
    _regression_case_sets as regression_case_sets,
    regression_report,
)


def write_skill(
    root: Path,
    name: str,
    *,
    harbor: bool = False,
    cases: str = "cases: []\n",
) -> None:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: Demo.\n---\n", encoding="utf-8")
    eval_root = root / "evals" / name
    (eval_root / "baselines").mkdir(parents=True)
    (eval_root / "cases.yaml").write_text(cases, encoding="utf-8")
    (eval_root / "baselines" / "current.yaml").write_text("baseline: true\n", encoding="utf-8")
    if harbor:
        harbor_root = eval_root / "harbor"
        harbor_root.mkdir()
        (harbor_root / "job.yaml").write_text(
            "n_attempts: 1\nretry:\n  max_retries: 0\n",
            encoding="utf-8",
        )


def write_behavior_repository(root: Path) -> None:
    write_skill(
        root,
        "demo",
        harbor=True,
        cases="""schema_version: 1
suite: demo
skill: demo
visibility: hidden
cases:
  - id: routes-demo
    kind: routing
    critical: true
    prompt: Use demo.
    expected:
      activation: required
      assertions:
        - id: activates-demo
          statement: Demo activates.
          grader: deterministic
          critical: true
""",
    )
    (root / "evals" / "demo" / "harbor" / "job.yaml").write_text(
        "datasets:\n  - path: evals/demo/harbor/tasks\n",
        encoding="utf-8",
    )


class SkillEvalTests(unittest.TestCase):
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

    def test_structure_check_accepts_a_skill_owned_smoke_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "demo"
            (skill / "evals").mkdir(parents=True)
            (skill / "SKILL.md").write_text("demo\n", encoding="utf-8")
            (skill / "evals" / "smoke.yaml").write_text("cases: []\n", encoding="utf-8")

            report = structure_check(root, ["demo"])

        self.assertNotIn(
            "coverage.cases_missing",
            {error["code"] for error in report["errors"]},
        )
        self.assertIn(
            "coverage.baseline_missing",
            {error["code"] for error in report["errors"]},
        )

    def test_behavior_inventory_only_reports_presence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "present", harbor=True)
            write_skill(root, "missing")

            inventory = behavior_inventory(root, ["missing", "present"])

        self.assertEqual(inventory["present"], ["present"])
        self.assertEqual(inventory["missing"], ["missing"])

    def test_behavior_report_rejects_a_suite_without_harbor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "demo")
            args = parse_args(
                [
                    "run", "--repo-root", str(root), "--skill", "demo",
                    "--allow-llm", "--case-id", "case-a",
                ]
            )
            report = behavior_report(args)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["errors"][0]["code"], "harbor.required")

    def test_discovers_unit_tests_only_under_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            owned_skill = root / "demo"
            owned_skill.mkdir()
            (owned_skill / "SKILL.md").write_text("demo\n", encoding="utf-8")
            for relative in ("tests/group/test_one.py", "evals/demo/test_two.py"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("pass\n", encoding="utf-8")
            owned_test = owned_skill / "tests" / "test_owned.py"
            owned_test.parent.mkdir()
            owned_test.write_text("pass\n", encoding="utf-8")
            (root / "tests" / "not_a_test.py").write_text("pass\n", encoding="utf-8")
            artifact_test = (
                root / "evals" / "demo" / "artifacts" / "test_third_party.py"
            )
            artifact_test.parent.mkdir(parents=True)
            artifact_test.write_text("raise RuntimeError('must not run')\n", encoding="utf-8")

            found = [path.relative_to(root).as_posix() for path in discover_test_files(root)]

        self.assertEqual(
            found,
            ["demo/tests/test_owned.py", "tests/group/test_one.py"],
        )
    def test_timeout_rejects_nonfinite_and_nonpositive_values(self) -> None:
        for value in ("nan", "inf", "-inf", "0", "-1", "1e9999"):
            with self.subTest(value=value):
                with self.assertRaises(argparse.ArgumentTypeError):
                    positive_number(value)

        self.assertEqual(positive_number("0.25"), 0.25)

    def test_llm_check_requires_one_explicit_skill_and_keeps_case_selection(self) -> None:
        parsed = parse_args(
            ["run", "--skill", "diagnose", "--case-id", "case-a"]
        )
        self.assertEqual(parsed.skill, "diagnose")
        self.assertEqual(parsed.case_id, ["case-a"])

        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "evaluate.py"), "run"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "run requires exactly one of --skill-path or --skill",
            result.stderr,
        )

        for command in ("run", "check-and-run"):
            with self.subTest(command=command):
                repeated = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPTS / "evaluate.py"),
                        command,
                        "--skill",
                        "diagnose",
                        "--skill",
                        "delivery-partner",
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(repeated.returncode, 2)
                verb = "requires" if command == "check-and-run" else "accepts"
                self.assertIn(
                    f"{command} {verb} exactly one --skill <name>",
                    repeated.stderr,
                )

    def test_program_check_route_never_calls_llm(self) -> None:
        report = {"status": "pass", "mode": "check"}
        with patch("evaluate.require_python_runtime"), patch(
            "repository_checks.program_check_report", return_value=report
        ) as program_check, patch(
            "evaluate.behavior_report"
        ) as llm_check, patch(
            "evaluate.regression_report"
        ) as combined_check, patch("evaluate.emit") as emit:
            exit_code = main(["check", "--repo-root", "/repo"])

        self.assertEqual(exit_code, 0)
        program_check.assert_called_once()
        emit.assert_called_once()
        llm_check.assert_not_called()
        combined_check.assert_not_called()

    def test_program_and_llm_check_runs_program_first_for_one_skill(self) -> None:
        calls: list[tuple[str, str | None]] = []

        def program_check(*_args, **_kwargs):
            calls.append(("check", None))
            return {"status": "pass"}

        def llm_check(args):
            calls.append(("run", args.skill))
            return {
                "status": "fail",
                "tool_execution": {"status": "not_run"},
                "gate": {"status": "blocked"},
                "baseline": {"acceptance": "none", "attempt": None},
                "artifact": None,
                "behavior": {"status": "not_run"},
                "errors": [],
            }

        args = parse_args(
            [
                "check-and-run",
                "--skill",
                "diagnose",
                "--allow-llm",
                "--affected-case-id",
                "case-a",
            ]
        )
        with patch(
            "regression_check._regression_case_sets",
            return_value=({"affected": ["case-a"], "adjacent": []}, []),
        ), patch("repository_checks.program_check_report", side_effect=program_check), patch(
            "regression_check.behavior_report", side_effect=llm_check
        ):
            report = regression_report(args)

        self.assertEqual(calls, [("check", None), ("run", "diagnose")])
        self.assertEqual(report["mode"], "check-and-run")
        self.assertEqual(report["program_check"]["status"], "pass")
        self.assertIs(report["fast"], report["program_check"])

    def test_help_names_what_each_validation_command_checks(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "evaluate.py"), "--help"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = " ".join(result.stdout.split())
        self.assertIn("check", help_text)
        self.assertIn("run", help_text)
        self.assertIn("check-and-run", help_text)
        self.assertIn("does not call an LLM", help_text)
        self.assertIn("exactly one", help_text)

    def test_cli_requires_an_explicit_mode(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "evaluate.py")],
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("the following arguments are required: mode", result.stderr)

    def test_behavior_invokes_harbor_job_for_selected_case(self) -> None:
        completed = {
            "status": "pass",
            "exit_code": 0,
            "command": ["fake-calibration"],
            "stdout": "",
            "stderr": "",
        }
        stopped = {
            "status": "fail",
            "exit_code": 1,
            "command": ["fake-harbor"],
            "stdout": "",
            "stderr": "stopped",
        }
        git_head = {
            "status": "pass",
            "exit_code": 0,
            "command": ["git", "rev-parse", "HEAD"],
            "stdout": "a" * 40 + "\n",
            "stderr": "",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_behavior_repository(root)
            args = parse_args(
                [
                    "run", "--repo-root", str(root), "--skill", "demo",
                    "--allow-llm", "--case-id", "routes-demo",
                ]
            )
            with patch.dict(
                "harbor_behavior.os.environ", {"DEMO_KEY": "test"}, clear=False
            ), patch(
                "harbor_behavior.validate_harbor_tasks", return_value=[]
            ), patch(
                "harbor_behavior.harbor_calibration_spec",
                return_value={"required_env": ["DEMO_KEY"]},
            ), patch(
                "harbor_behavior.harbor_calibration_command",
                return_value=(
                    ["docker", "run", "--rm", "--env", "DEMO_KEY"],
                    root / "evals" / "demo" / "artifacts" / "calibration",
                ),
            ), patch(
                "harbor_behavior.run_process", side_effect=[completed, stopped]
            ) as process, patch(
                "harbor_behavior.read_harbor_version", return_value="0.21.0"
            ), patch(
                "receipt_context.run_process", return_value=git_head
            ):
                behavior_report(args)

            calibration_command = process.call_args_list[0].args[0]
            self.assertEqual(calibration_command[:3], ["docker", "run", "--rm"])
            self.assertIn("DEMO_KEY", calibration_command)

            command = process.call_args_list[1].args[0]
            self.assertEqual(command[:2], ["harbor", "run"])
            self.assertIn("-c", command)
            self.assertIn("--path", command)
            self.assertIn("--include-task-name", command)
            include_index = command.index("--include-task-name")
            self.assertEqual(command[include_index + 1], "routes-demo")
            self.assertNotIn("--artifact-root", command)
            self.assertNotIn("--codex-command", command)
            self.assertNotIn("--grader-codex-command", command)
            self.assertEqual(
                process.call_args_list[1].kwargs["environment"]["PYTHONUTF8"], "1"
            )
            self.assertEqual(
                process.call_args_list[1].kwargs["output_encoding"], "utf-8"
            )

    def test_behavior_calibration_failure_stops_before_harbor(self) -> None:
        failed = {
            "status": "fail",
            "exit_code": 1,
            "command": ["fake-calibration"],
            "stdout": "",
            "stderr": "calibration failed",
        }
        git_head = {
            "status": "pass",
            "exit_code": 0,
            "command": ["git", "rev-parse", "HEAD"],
            "stdout": "a" * 40 + "\n",
            "stderr": "",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_behavior_repository(root)
            args = parse_args(
                [
                    "run", "--repo-root", str(root), "--skill", "demo",
                    "--allow-llm", "--case-id", "routes-demo",
                ]
            )
            with patch.dict(
                "harbor_behavior.os.environ", {"DEMO_KEY": "test"}, clear=False
            ), patch(
                "harbor_behavior.validate_harbor_tasks", return_value=[]
            ), patch(
                "harbor_behavior.harbor_calibration_spec",
                return_value={"required_env": ["DEMO_KEY"]},
            ), patch(
                "harbor_behavior.harbor_calibration_command",
                return_value=(
                    ["docker", "run", "--rm", "--env", "DEMO_KEY"],
                    root / "evals" / "demo" / "artifacts" / "calibration",
                ),
            ), patch(
                "harbor_behavior.run_process", return_value=failed
            ) as process, patch(
                "harbor_behavior.read_harbor_version", return_value="0.21.0"
            ), patch(
                "receipt_context.run_process", return_value=git_head
            ):
                report = behavior_report(args)

            self.assertEqual(report["errors"][0]["code"], "harbor.calibration_fail")
            self.assertEqual(process.call_count, 1)
            self.assertEqual(
                process.call_args_list[0].args[0][:3], ["docker", "run", "--rm"]
            )


    @patch("repository_checks.unit_checks", return_value=[])
    @patch(
        "repository_checks.baseline_check",
        return_value={
            "id": "current-baselines",
            "status": "pass",
            "errors": [],
            "warnings": [],
        },
    )
    @patch("repository_checks.skill_checks", return_value=[])
    @patch(
        "repository_checks.structure_check",
        return_value={
            "id": "repository-structure",
            "status": "pass",
            "errors": [],
            "warnings": [],
        },
    )
    @patch(
        "repository_checks.behavior_inventory",
        return_value={"present": ["demo"], "missing": []},
    )
    @patch("repository_checks.discover_skills", return_value=["demo"])
    def test_program_check_receipt_never_claims_behavior_or_full_validation(
        self,
        _discover_skills,
        _behavior_inventory,
        _structure_check,
        _skill_checks,
        _baseline_check,
        _unit_checks,
    ) -> None:
        report = program_check_report(Path("/repo"), unit_timeout=5)

        self.assertEqual(report["mode"], "check")
        self.assertEqual(report["validation_scope"], "deterministic")
        self.assertFalse(report["full_validation"])
        self.assertEqual(report["behavior"]["status"], "not_run")

    def program_check_fixture_report(
        self,
        *,
        baseline: dict,
        units: list[dict],
    ) -> dict:
        with ExitStack() as stack:
            stack.enter_context(
                patch("repository_checks.discover_skills", return_value=["demo"])
            )
            stack.enter_context(
                patch(
                    "repository_checks.behavior_inventory",
                    return_value={
                        "present": ["demo"],
                        "missing": [],
                    },
                )
            )
            stack.enter_context(
                patch(
                    "repository_checks.structure_check",
                    return_value={
                        "id": "repository-structure",
                        "status": "pass",
                        "errors": [],
                        "warnings": [],
                    },
                )
            )
            stack.enter_context(patch("repository_checks.skill_checks", return_value=[]))
            stack.enter_context(
                patch("repository_checks.baseline_check", return_value=baseline)
            )
            stack.enter_context(patch("repository_checks.unit_checks", return_value=units))
            return program_check_report(Path("/repo"), unit_timeout=5)

    def test_program_check_receipt_keeps_unit_failure_separate_from_baseline(self) -> None:
        report = self.program_check_fixture_report(
            baseline={
                "id": "current-baselines",
                "status": "pass",
                "checked": 1,
                "errors": [],
                "warnings": [],
            },
            units=[
                {
                    "id": "unit:test_demo.py",
                    "status": "fail",
                    "errors": [{"code": "unit.failed"}],
                    "warnings": [],
                }
            ],
        )

        self.assertEqual(report["tool_execution"]["status"], "pass")
        self.assertEqual(report["gate"]["status"], "fail")
        self.assertEqual(report["baseline"], {
            "status": "pass",
            "checked": 1,
            "errors": [],
            "warnings": [],
        })

    def test_program_check_receipt_reports_missing_baseline_without_tool_failure(self) -> None:
        report = self.program_check_fixture_report(
            baseline={
                "id": "current-baselines",
                "status": "fail",
                "checked": 0,
                "errors": [{"code": "baseline.missing"}],
                "warnings": [],
            },
            units=[],
        )

        self.assertEqual(report["tool_execution"]["status"], "pass")
        self.assertEqual(report["gate"]["status"], "fail")
        self.assertEqual(report["baseline"]["status"], "fail")
        self.assertEqual(report["baseline"]["checked"], 0)

    def test_program_check_receipt_allows_stale_baseline_without_hiding_it(self) -> None:
        stale = {
            "code": "baseline.current.mismatch",
            "message": "current.skill_sha256 does not match the repository",
        }
        report = self.program_check_fixture_report(
            baseline={
                "id": "current-baselines",
                "status": "stale",
                "checked": 1,
                "errors": [],
                "warnings": [stale],
            },
            units=[],
        )

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["gate"]["status"], "pass")
        self.assertEqual(report["baseline"]["status"], "stale")
        self.assertEqual(report["baseline"]["warnings"], [stale])

    def test_baseline_check_separates_stale_from_contract_errors(self) -> None:
        def report_issues(_path, *, repo_root, errors, warnings):
            del repo_root, warnings
            errors.extend(
                [
                    {"code": "baseline.current.mismatch", "message": "stale"},
                    {"code": "baseline.current.unknown_key", "message": "broken"},
                ]
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = root / "evals" / "demo" / "baselines" / "current.yaml"
            current.parent.mkdir(parents=True)
            current.write_text("schema_version: 1\n", encoding="utf-8")
            with patch(
                "repository_checks.validate_baselines.validate_path",
                side_effect=report_issues,
            ):
                report = baseline_check(root, ["demo"])

        self.assertEqual(report["status"], "fail")
        self.assertEqual(
            [error["code"] for error in report["errors"]],
            ["baseline.current.unknown_key"],
        )
        self.assertEqual(
            [warning["code"] for warning in report["warnings"]],
            ["baseline.current.mismatch"],
        )

    def test_program_check_receipt_reports_tool_error_without_corrupting_baseline(self) -> None:
        report = self.program_check_fixture_report(
            baseline={
                "id": "current-baselines",
                "status": "pass",
                "checked": 1,
                "errors": [],
                "warnings": [],
            },
            units=[
                {
                    "id": "unit:test_demo.py",
                    "status": "tool_error",
                    "errors": [{"code": "unit.failed"}],
                    "warnings": [],
                }
            ],
        )

        self.assertEqual(report["tool_execution"]["status"], "tool_error")
        self.assertEqual(report["gate"]["status"], "fail")
        self.assertEqual(report["baseline"]["status"], "pass")
class RegressionContractTests(unittest.TestCase):
    def write_cases(self, root: Path) -> None:
        skill_root = root / "skill-writing"
        skill_root.mkdir(parents=True)
        (skill_root / "SKILL.md").write_text(
            """---
name: skill-writing
description: Regression test fixture.
metadata:
  version: "1.0.0"
  source: test
---
""",
            encoding="utf-8",
        )
        eval_root = root / "evals" / "skill-writing"
        eval_root.mkdir(parents=True)
        (eval_root / "cases.yaml").write_text(
            """schema_version: 1
suite: regression-fixture
skill: skill-writing
visibility: private
cases:
  - id: affected
    kind: behavior
    critical: true
    prompt: affected
    expected:
      activation: required
      assertions: []
  - id: adjacent
    kind: routing
    critical: false
    prompt: adjacent
    expected:
      activation: forbidden
      assertions: []
""",
            encoding="utf-8",
        )
        harbor_root = eval_root / "harbor"
        harbor_root.mkdir()
        (harbor_root / "job.yaml").write_text(
            "n_attempts: 1\nretry:\n  max_retries: 0\n",
            encoding="utf-8",
        )

    def regression_args(self, root: Path) -> argparse.Namespace:
        return argparse.Namespace(
            repo_root=root,
            skill="skill-writing",
            allow_llm=True,
            affected_case_id=["affected"],
            adjacent_case_id=["adjacent"],
            harbor_command="harbor",
            process_timeout=60.0,
            json=True,
        )

    def test_regression_cli_accepts_only_explicit_case_sets(self) -> None:
        args = parse_args(
            [
                "check-and-run",
                "--skill",
                "skill-writing",
                "--allow-llm",
                "--affected-case-id",
                "affected",
                "--adjacent-case-id",
                "adjacent",
            ]
        )

        self.assertEqual(args.mode, "check-and-run")
        self.assertEqual(args.affected_case_id, ["affected"])
        self.assertEqual(args.adjacent_case_id, ["adjacent"])

    def test_regression_receipt_uses_v3_and_empty_impact_requires_v4(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            args = self.regression_args(root)
            args.affected_case_id = []
            args.adjacent_case_id = []
            report = regression_report(args)

        self.assertEqual(report["validation_level"], "full-validated")
        self.assertEqual(report["validation_conclusion"], "blocked")
        self.assertIn(
            "regression.case_set_empty",
            {error["code"] for error in report["errors"]},
        )

    def test_regression_case_sets_fail_closed_for_empty_duplicate_and_unknown_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)

            _, errors = regression_case_sets(root, "skill-writing", [], [])
            self.assertIn("regression.case_set_empty", {error["code"] for error in errors})

            _, errors = regression_case_sets(
                root, "skill-writing", ["affected", "affected"], ["missing"]
            )
            codes = {error["code"] for error in errors}
            self.assertIn("regression.case_duplicate", codes)
            self.assertIn("regression.case_unknown", codes)


    def test_regression_requires_harbor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            (root / "evals" / "skill-writing" / "harbor" / "job.yaml").unlink()
            report = regression_report(self.regression_args(root))

        self.assertFalse(report["regression_checked"])
        self.assertIn(
            "harbor.required",
            {error["code"] for error in report["errors"]},
        )

    def test_regression_program_check_failure_blocks_before_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            (root / "evals" / "skill-writing" / "runner.py").write_text(
                "raise SystemExit('must not run')\n", encoding="utf-8"
            )
            with patch(
                "repository_checks.program_check_report",
                return_value={
                    "status": "fail",
                    "checks": [{"id": "check", "status": "fail"}],
                },
            ):
                report = regression_report(self.regression_args(root))

        self.assertEqual(report["validation_scope"], "regression")
        self.assertFalse(report["regression_checked"])
        self.assertFalse(report["full_validation"])
        self.assertEqual(report["program_check"]["status"], "fail")
        self.assertIs(report["fast"], report["program_check"])
        self.assertIn(
            "regression.fast_failed",
            {error["code"] for error in report["errors"]},
        )

    def test_regression_target_failure_or_unknown_cannot_be_checked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            behavior = {
                "status": "fail",
                "tool_execution": {"status": "timeout"},
                "baseline": {"acceptance": "candidate", "attempt": None},
                "artifact": None,
                "behavior": {"status": "unknown"},
                "errors": [{"code": "behavior.timeout", "message": "target timed out"}],
            }
            with patch(
                "repository_checks.program_check_report", return_value={"status": "pass"}
            ), patch("regression_check.behavior_report", return_value=behavior):
                report = regression_report(self.regression_args(root))

        self.assertFalse(report["regression_checked"])
        self.assertIn(
            "regression.targeted_behavior_failed",
            {error["code"] for error in report["errors"]},
        )


if __name__ == "__main__":
    unittest.main()
