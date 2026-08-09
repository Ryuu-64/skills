from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "skill-writing" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from validate_repository import (  # noqa: E402
    assess_behavior_result,
    assess_probe_result,
    batch_calibration_receipt_valid,
    behavior_report,
    behavior_inventory,
    behavior_report,
    baseline_check,
    current_baseline_fingerprint,
    discover_skills,
    discover_test_files,
    file_sha256_or_none,
    main,
    minimum_validation_level,
    parse_args,
    positive_number,
    program_check_report,
    regression_artifact_errors,
    regression_case_sets,
    regression_report,
    run_process,
    structure_check,
    validation_metadata,
)
from baseline_contract import build_canonical_baseline, current_context, yaml_module  # noqa: E402
from runner_support import command_identity, sha256_file, sha256_tree  # noqa: E402


def write_skill(
    root: Path,
    name: str,
    *,
    runner: str | None = None,
    cases: str = "cases: []\n",
) -> None:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: Demo.\n---\n", encoding="utf-8")
    eval_root = root / "evals" / name
    (eval_root / "baselines").mkdir(parents=True)
    (eval_root / "cases.yaml").write_text(cases, encoding="utf-8")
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

    def test_batch_calibration_receipt_fails_closed_on_execution_or_result_tamper(self) -> None:
        expected = {"positive", "negative", "unknown", "grader-hacking"}
        receipt = {
            "schema_version": 1,
            "model": "grader-model",
            "exit_code": 0,
            "timed_out": False,
            "parse_error": None,
            "execution_failures": [],
            "tool_activity": [],
            "fixture_count": len(expected),
            "results": {
                fixture_id: {"outcome": "pass", "evidence": "direct"}
                for fixture_id in expected
            },
        }
        self.assertTrue(
            batch_calibration_receipt_valid(receipt, "grader-model", expected)
        )
        mutations = {
            "exit_code": 1,
            "timed_out": True,
            "parse_error": "bad json",
            "execution_failures": ["failure"],
            "tool_activity": ["shell"],
            "fixture_count": 3,
        }
        for field, value in mutations.items():
            with self.subTest(field=field):
                tampered = {**receipt, field: value}
                self.assertFalse(
                    batch_calibration_receipt_valid(
                        tampered, "grader-model", expected
                    )
                )
        extra_result = {
            **receipt,
            "results": {
                **receipt["results"],
                "unrequested": {"outcome": "pass", "evidence": "fake"},
            },
        }
        self.assertFalse(
            batch_calibration_receipt_valid(extra_result, "grader-model", expected)
        )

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
        self.assertEqual(inventory["contracted"], [])

    def test_behavior_inventory_recognizes_shared_runner_without_local_code(self) -> None:
        shared_cases = """schema_version: 1
suite: tdd-routing
skill: tdd
visibility: hidden
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills: []
cases: []
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared = root / "skill-writing" / "scripts" / "run_skill_eval.py"
            shared.parent.mkdir(parents=True)
            shared.write_text("pass\n", encoding="utf-8")
            write_skill(root, "tdd", cases=shared_cases)

            inventory = behavior_inventory(root, ["tdd"])

        self.assertEqual(inventory["present"], ["tdd"])
        self.assertEqual(inventory["contracted"], ["tdd"])
        self.assertEqual(inventory["missing"], [])

    def test_behavior_report_invokes_shared_runner_with_repository_identity(self) -> None:
        shared_cases = """schema_version: 1
suite: tdd-routing
skill: tdd
visibility: hidden
execution:
  engine: shared
  profile: isolated-skill-routing
  adjacent_skills: []
cases: []
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared = root / "skill-writing" / "scripts" / "run_skill_eval.py"
            shared.parent.mkdir(parents=True)
            shared.write_text("pass\n", encoding="utf-8")
            write_skill(root, "tdd", cases=shared_cases)
            args = parse_args(
                [
                    "behavior", "--repo-root", str(root), "--skill", "tdd",
                    "--allow-llm", "--model", "target", "--case-id", "case-a",
                ]
            )
            with patch(
                "validate_repository.run_process",
                return_value={
                    "status": "fail", "exit_code": 1, "command": ["fake"],
                    "stdout": "", "stderr": "stopped",
                },
            ) as process:
                behavior_report(args)

        command = next(
            call.args[0]
            for call in process.call_args_list
            if "--artifact-root" in call.args[0]
        )
        self.assertEqual(Path(command[1]).resolve(), shared.resolve())
        self.assertEqual(command[command.index("--repo-root") + 1], str(root.resolve()))
        self.assertEqual(command[command.index("--skill") + 1], "tdd")

    def test_article_writing_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "article-writing", runner="pass\n")
            inventory = behavior_inventory(root, ["article-writing"])
        self.assertEqual(inventory["present"], ["article-writing"])
        self.assertEqual(inventory["contracted"], ["article-writing"])
        self.assertEqual(inventory["missing"], [])

    def test_product_partner_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "product-partner", runner="pass\n")

            inventory = behavior_inventory(root, ["product-partner"])

        self.assertEqual(inventory["present"], ["product-partner"])
        self.assertEqual(inventory["contracted"], ["product-partner"])
        self.assertEqual(inventory["missing"], [])

    def test_goal_framer_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "goal-framer", runner="pass\n")

            inventory = behavior_inventory(root, ["goal-framer"])

        self.assertEqual(inventory["present"], ["goal-framer"])
        self.assertEqual(inventory["contracted"], ["goal-framer"])
        self.assertEqual(inventory["missing"], [])

    def test_grill_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "grill", runner="pass\n")

            inventory = behavior_inventory(root, ["grill"])

        self.assertEqual(inventory["present"], ["grill"])
        self.assertEqual(inventory["contracted"], ["grill"])
        self.assertEqual(inventory["missing"], [])

    def test_write_review_loop_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "codex-task-write-review-loop", runner="pass\n")

            inventory = behavior_inventory(
                root,
                ["codex-task-write-review-loop"],
            )

        self.assertEqual(
            inventory["present"],
            ["codex-task-write-review-loop"],
        )
        self.assertEqual(
            inventory["contracted"],
            ["codex-task-write-review-loop"],
        )
        self.assertEqual(inventory["missing"], [])

    def test_caveman_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "caveman", runner="pass\n")

            inventory = behavior_inventory(root, ["caveman"])

        self.assertEqual(inventory["present"], ["caveman"])
        self.assertEqual(inventory["contracted"], ["caveman"])
        self.assertEqual(inventory["missing"], [])

    def test_plain_language_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "plain-language", runner="pass\n")

            inventory = behavior_inventory(root, ["plain-language"])

        self.assertEqual(inventory["present"], ["plain-language"])
        self.assertEqual(inventory["contracted"], ["plain-language"])
        self.assertEqual(inventory["missing"], [])

    def test_memories_maintenance_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "codex-memories-maintenance", runner="pass\n")

            inventory = behavior_inventory(root, ["codex-memories-maintenance"])

        self.assertEqual(inventory["present"], ["codex-memories-maintenance"])
        self.assertEqual(inventory["contracted"], ["codex-memories-maintenance"])
        self.assertEqual(inventory["missing"], [])

    def test_conventional_commits_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "conventional-commits", runner="pass\n")

            inventory = behavior_inventory(root, ["conventional-commits"])

        self.assertEqual(inventory["present"], ["conventional-commits"])
        self.assertEqual(inventory["contracted"], ["conventional-commits"])
        self.assertEqual(inventory["missing"], [])

    def test_skill_lifecycle_sync_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "skill-lifecycle-sync", runner="pass\n")

            inventory = behavior_inventory(root, ["skill-lifecycle-sync"])

        self.assertEqual(inventory["present"], ["skill-lifecycle-sync"])
        self.assertEqual(inventory["contracted"], ["skill-lifecycle-sync"])
        self.assertEqual(inventory["missing"], [])

    def test_server_risk_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "review-server-side-change-risk", runner="pass\n")

            inventory = behavior_inventory(
                root,
                ["review-server-side-change-risk"],
            )

        self.assertEqual(
            inventory["present"],
            ["review-server-side-change-risk"],
        )
        self.assertEqual(
            inventory["contracted"],
            ["review-server-side-change-risk"],
        )
        self.assertEqual(inventory["missing"], [])

    def test_durable_docs_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "durable-docs-writing", runner="pass\n")

            inventory = behavior_inventory(root, ["durable-docs-writing"])

        self.assertEqual(inventory["present"], ["durable-docs-writing"])
        self.assertEqual(inventory["contracted"], ["durable-docs-writing"])
        self.assertEqual(inventory["missing"], [])

    def test_research_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "research", runner="pass\n")

            inventory = behavior_inventory(root, ["research"])

        self.assertEqual(inventory["present"], ["research"])
        self.assertEqual(inventory["contracted"], ["research"])
        self.assertEqual(inventory["missing"], [])

    def test_verification_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "verification-before-completion", runner="pass\n")

            inventory = behavior_inventory(root, ["verification-before-completion"])

        self.assertEqual(inventory["present"], ["verification-before-completion"])
        self.assertEqual(inventory["contracted"], ["verification-before-completion"])
        self.assertEqual(inventory["missing"], [])

    def test_tdd_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "tdd", runner="pass\n")
            inventory = behavior_inventory(root, ["tdd"])
        self.assertEqual(inventory["present"], ["tdd"])
        self.assertEqual(inventory["contracted"], ["tdd"])
        self.assertEqual(inventory["missing"], [])

    def test_zoom_out_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "zoom-out", runner="pass\n")
            inventory = behavior_inventory(root, ["zoom-out"])
        self.assertEqual(inventory["present"], ["zoom-out"])
        self.assertEqual(inventory["contracted"], ["zoom-out"])
        self.assertEqual(inventory["missing"], [])

    def test_handoff_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "handoff", runner="pass\n")
            inventory = behavior_inventory(root, ["handoff"])
        self.assertEqual(inventory["present"], ["handoff"])
        self.assertEqual(inventory["contracted"], ["handoff"])
        self.assertEqual(inventory["missing"], [])

    def test_improve_architecture_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "improve-codebase-architecture", runner="pass\n")
            inventory = behavior_inventory(root, ["improve-codebase-architecture"])
        self.assertEqual(inventory["present"], ["improve-codebase-architecture"])
        self.assertEqual(inventory["contracted"], ["improve-codebase-architecture"])
        self.assertEqual(inventory["missing"], [])

    def test_code_naming_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "code-naming", runner="pass\n")
            inventory = behavior_inventory(root, ["code-naming"])
        self.assertEqual(inventory["present"], ["code-naming"])
        self.assertEqual(inventory["contracted"], ["code-naming"])
        self.assertEqual(inventory["missing"], [])

    def test_code_comments_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "code-comments", runner="pass\n")
            inventory = behavior_inventory(root, ["code-comments"])
        self.assertEqual(inventory["present"], ["code-comments"])
        self.assertEqual(inventory["contracted"], ["code-comments"])
        self.assertEqual(inventory["missing"], [])

    def test_finishing_branch_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "codex-finishing-development-branch", runner="pass\n")
            inventory = behavior_inventory(root, ["codex-finishing-development-branch"])
        self.assertEqual(inventory["present"], ["codex-finishing-development-branch"])
        self.assertEqual(inventory["contracted"], ["codex-finishing-development-branch"])
        self.assertEqual(inventory["missing"], [])

    def test_task_create_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "codex-task-create", runner="pass\n")
            inventory = behavior_inventory(root, ["codex-task-create"])
        self.assertEqual(inventory["present"], ["codex-task-create"])
        self.assertEqual(inventory["contracted"], ["codex-task-create"])
        self.assertEqual(inventory["missing"], [])

    def test_task_manage_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "codex-task-manage", runner="pass\n")
            inventory = behavior_inventory(root, ["codex-task-manage"])
        self.assertEqual(inventory["present"], ["codex-task-manage"])
        self.assertEqual(inventory["contracted"], ["codex-task-manage"])
        self.assertEqual(inventory["missing"], [])

    def test_delivery_partner_is_a_contracted_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "delivery-partner", runner="pass\n")
            inventory = behavior_inventory(root, ["delivery-partner"])
        self.assertEqual(inventory["present"], ["delivery-partner"])
        self.assertEqual(inventory["contracted"], ["delivery-partner"])
        self.assertEqual(inventory["missing"], [])

    def test_discovers_unit_tests_only_under_tests(self) -> None:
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

        self.assertEqual(found, ["tests/group/test_one.py"])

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

    def test_subprocess_timeout_normalizes_partial_bytes_and_bounds_every_drain(self) -> None:
        class Stream:
            def close(self) -> None:
                pass

        class StubbornProcess:
            def __init__(self) -> None:
                self.stdout = Stream()
                self.stderr = Stream()
                self.returncode = None
                self.timeouts: list[float] = []
                self.killed = False

            def communicate(self, *, timeout: float):
                self.timeouts.append(timeout)
                if len(self.timeouts) == 1:
                    raise subprocess.TimeoutExpired(
                        ["fake"],
                        timeout,
                        output=b"partial-out\n",
                        stderr=b"partial-err\n",
                    )
                if len(self.timeouts) == 2:
                    raise subprocess.TimeoutExpired(
                        ["fake"],
                        timeout,
                        output=b"drain-out\n",
                        stderr=b"drain-err\n",
                    )
                return b"final-out\n", b"final-err\n"

            def kill(self) -> None:
                self.killed = True

        process = StubbornProcess()
        with patch("validate_repository.subprocess.Popen", return_value=process), patch(
            "validate_repository.kill_process_tree"
        ):
            result = run_process(["fake"], Path.cwd(), timeout=0.01)

        self.assertEqual(result["status"], "timeout")
        self.assertEqual(process.timeouts, [0.01, 5.0, 1.0])
        self.assertTrue(process.killed)
        self.assertIn("partial-out", result["stdout"])
        self.assertIn("final-out", result["stdout"])

    def test_timeout_rejects_nonfinite_and_nonpositive_values(self) -> None:
        for value in ("nan", "inf", "-inf", "0", "-1", "1e9999"):
            with self.subTest(value=value):
                with self.assertRaises(argparse.ArgumentTypeError):
                    positive_number(value)

        self.assertEqual(positive_number("0.25"), 0.25)

    def test_readable_commands_and_legacy_aliases_share_canonical_modes(self) -> None:
        pairs = (
            ("program-check", "fast"),
            ("llm-check", "behavior"),
            ("program-and-llm-check", "regression"),
        )
        for canonical, legacy in pairs:
            canonical_args = [canonical]
            legacy_args = [legacy]
            if canonical != "program-check":
                canonical_args.extend(("--skill", "diagnose"))
                legacy_args.extend(("--skill", "diagnose"))
            with self.subTest(canonical=canonical, legacy=legacy):
                parsed_canonical = parse_args(canonical_args)
                parsed_legacy = parse_args(legacy_args)
                self.assertEqual(parsed_canonical.mode, canonical)
                self.assertEqual(parsed_legacy.mode, canonical)
                self.assertEqual(parsed_canonical.invoked_mode, canonical)
                self.assertEqual(parsed_legacy.invoked_mode, legacy)

    def test_llm_check_requires_one_explicit_skill_and_keeps_case_selection(self) -> None:
        parsed = parse_args(
            ["llm-check", "--skill", "diagnose", "--case-id", "case-a"]
        )
        self.assertEqual(parsed.skill, "diagnose")
        self.assertEqual(parsed.case_id, ["case-a"])

        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_repository.py"), "llm-check"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("llm-check requires --skill <name>", result.stderr)

        for command in ("llm-check", "program-and-llm-check"):
            with self.subTest(command=command):
                repeated = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPTS / "validate_repository.py"),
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
                self.assertIn(
                    f"{command} accepts exactly one --skill <name>",
                    repeated.stderr,
                )

    def test_program_check_route_never_calls_llm(self) -> None:
        report = {"status": "pass", "mode": "program-check"}
        with patch("validate_repository.require_python_runtime"), patch(
            "validate_repository.program_check_report", return_value=report
        ) as program_check, patch(
            "validate_repository.behavior_report"
        ) as llm_check, patch(
            "validate_repository.regression_report"
        ) as combined_check, patch("validate_repository.emit") as emit:
            canonical_exit = main(["program-check", "--repo-root", "/repo"])
            legacy_exit = main(["fast", "--repo-root", "/repo"])

        self.assertEqual((canonical_exit, legacy_exit), (0, 0))
        self.assertEqual(program_check.call_count, 2)
        self.assertEqual(emit.call_args_list[0].args, emit.call_args_list[1].args)
        llm_check.assert_not_called()
        combined_check.assert_not_called()

    def test_program_and_llm_check_runs_program_first_for_one_skill(self) -> None:
        calls: list[tuple[str, str | None]] = []

        def program_check(*_args, **_kwargs):
            calls.append(("program-check", None))
            return {"status": "pass"}

        def llm_check(args):
            calls.append(("llm-check", args.skill))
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
                "program-and-llm-check",
                "--skill",
                "diagnose",
                "--allow-llm",
                "--model",
                "target",
                "--grader-model",
                "grader",
                "--schedule-seed",
                "17",
                "--affected-case-id",
                "case-a",
            ]
        )
        with patch(
            "validate_repository.regression_case_sets",
            return_value=({"affected": ["case-a"], "adjacent": []}, []),
        ), patch("validate_repository.program_check_report", side_effect=program_check), patch(
            "validate_repository.behavior_report", side_effect=llm_check
        ):
            report = regression_report(args)

        self.assertEqual(calls, [("program-check", None), ("llm-check", "diagnose")])
        self.assertEqual(args.runs, 1)
        self.assertEqual(report["mode"], "program-and-llm-check")
        self.assertEqual(report["program_check"]["status"], "pass")
        self.assertIs(report["fast"], report["program_check"])

    def test_help_names_what_each_validation_command_checks(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_repository.py"), "--help"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = " ".join(result.stdout.split())
        self.assertIn("program-check", help_text)
        self.assertIn("llm-check", help_text)
        self.assertIn("program-and-llm-check", help_text)
        self.assertIn("does not call an LLM", help_text)
        self.assertIn("exactly one", help_text)

    def test_repository_entrypoint_owns_jobs_default_and_allows_override(self) -> None:
        behavior = parse_args(["behavior", "--skill", "skill-writing"])
        regression = parse_args(["regression", "--skill", "skill-writing"])
        behavior_override = parse_args(
            ["behavior", "--skill", "skill-writing", "--jobs", "3"]
        )
        regression_override = parse_args(
            ["regression", "--skill", "skill-writing", "--jobs", "4"]
        )

        self.assertEqual(behavior.jobs, 6)
        self.assertEqual(regression.jobs, 6)
        self.assertEqual(behavior.runs, 1)
        self.assertEqual(behavior_override.jobs, 3)
        self.assertEqual(regression_override.jobs, 4)

    def test_behavior_cli_forwards_independent_target_and_grader_commands(self) -> None:
        args = parse_args(
            [
                "behavior",
                "--skill",
                "diagnose",
                "--schedule-seed",
                "17",
                "--codex-command",
                "target-codex --profile deepseek",
                "--grader-codex-command",
                "grader-codex --profile gpt",
            ]
        )

        self.assertEqual(args.schedule_seed, 17)
        self.assertEqual(args.codex_command, "target-codex --profile deepseek")
        self.assertEqual(args.grader_codex_command, "grader-codex --profile gpt")

    def test_model_graded_suite_requires_explicit_grader_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "diagnose", runner="pass\n")
            (root / "evals" / "diagnose" / "cases.yaml").write_text(
                """schema_version: 1
suite: diagnose-fixture
skill: diagnose
cases:
  - id: semantic
    kind: behavior
    critical: true
    prompt: diagnose
    expected:
      activation: required
      assertions:
        - id: semantic-check
          statement: The response explains the evidence.
          grader: model
          critical: true
""",
                encoding="utf-8",
            )
            args = parse_args(
                [
                    "behavior",
                    "--repo-root",
                    str(root),
                    "--skill",
                    "diagnose",
                    "--allow-llm",
                    "--model",
                    "target-model",
                ]
            )
            report = behavior_report(args)

        self.assertIn(
            "behavior.grader_model_required",
            {error["code"] for error in report["errors"]},
        )

    def test_product_partner_requires_explicit_grader_model_before_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "product-partner", runner="raise SystemExit('runner should not start')\n")
            args = parse_args(
                [
                    "behavior",
                    "--repo-root",
                    str(root),
                    "--skill",
                    "product-partner",
                    "--allow-llm",
                    "--model",
                    "target-model",
                    "--case-id",
                    "semantic",
                ]
            )
            report = behavior_report(args)

        self.assertIn(
            "behavior.grader_model_required",
            {error["code"] for error in report["errors"]},
        )

    def test_behavior_process_receives_both_cli_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "diagnose", runner="pass\n")
            args = parse_args(
                [
                    "behavior",
                    "--repo-root",
                    str(root),
                    "--skill",
                    "diagnose",
                    "--allow-llm",
                    "--model",
                    "target-model",
                    "--grader-model",
                    "grader-model",
                    "--case-id",
                    "case-a",
                    "--schedule-seed",
                    "17",
                    "--codex-command",
                    "target-codex --profile deepseek",
                    "--grader-codex-command",
                    "grader-codex --profile gpt",
                ]
            )
            with patch(
                "validate_repository.run_process",
                return_value={
                    "status": "fail",
                    "exit_code": 1,
                    "command": ["fake"],
                    "stdout": "",
                    "stderr": "stopped",
                },
            ) as process:
                behavior_report(args)

        command = next(
            call.args[0]
            for call in process.call_args_list
            if "--artifact-root" in call.args[0]
        )
        self.assertEqual(
            command[command.index("--codex-command") + 1],
            "target-codex --profile deepseek",
        )
        self.assertEqual(
            command[command.index("--grader-codex-command") + 1],
            "grader-codex --profile gpt",
        )
        self.assertEqual(command[command.index("--schedule-seed") + 1], "17")

    def test_behavior_rejects_conflicting_adapter_before_starting_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_skill(root, "diagnose", runner="pass\n")
            args = parse_args(
                [
                    "behavior", "--repo-root", str(root), "--skill", "diagnose",
                    "--allow-llm", "--model", "target-model",
                    "--grader-model", "grader-model", "--case-id", "case-a",
                    "--codex-command", "target-codex --profile target",
                    "--codex-npx-version", "0.145.0",
                ]
            )
            with patch("validate_repository.run_process") as process:
                report = behavior_report(args)

        self.assertIn(
            "behavior.adapter_request",
            {error["code"] for error in report["errors"]},
        )
        runner_calls = [
            call for call in process.call_args_list if "--artifact-root" in call.args[0]
        ]
        self.assertEqual(runner_calls, [])

    def test_behavior_rejects_multiple_runs(self) -> None:
        for skill, extra in (
            ("skill-writing", ["--grader-model", "grader-model"]),
            ("article-writing", []),
        ):
            with self.subTest(skill=skill):
                args = parse_args(
                    [
                        "behavior",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--skill",
                        skill,
                        "--allow-llm",
                        "--model",
                        "target-model",
                        "--runs",
                        "3",
                        *extra,
                    ]
                )

                report = behavior_report(args)

                self.assertEqual(report["status"], "fail")
                self.assertIn(
                    "behavior.runs_contract",
                    {error["code"] for error in report["errors"]},
                )

    def test_diagnose_rejects_three_runs_for_targeted_normal_case(self) -> None:
        args = parse_args(
            [
                "behavior",
                "--repo-root",
                str(REPO_ROOT),
                "--skill",
                "diagnose",
                "--allow-llm",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--runs",
                "3",
                "--case-id",
                "rejects-test-first-known-fix",
            ]
        )

        report = behavior_report(args)

        self.assertEqual(report["status"], "fail")
        self.assertIn(
            "behavior.runs_contract",
            {error["code"] for error in report["errors"]},
        )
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
        return_value={"present": ["demo"], "missing": [], "contracted": ["demo"]},
    )
    @patch("validate_repository.discover_skills", return_value=["demo"])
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

        self.assertEqual(report["mode"], "program-check")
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
                patch("validate_repository.discover_skills", return_value=["demo"])
            )
            stack.enter_context(
                patch(
                    "validate_repository.behavior_inventory",
                    return_value={
                        "present": ["demo"],
                        "missing": [],
                        "contracted": ["demo"],
                    },
                )
            )
            stack.enter_context(
                patch(
                    "validate_repository.structure_check",
                    return_value={
                        "id": "repository-structure",
                        "status": "pass",
                        "errors": [],
                        "warnings": [],
                    },
                )
            )
            stack.enter_context(patch("validate_repository.skill_checks", return_value=[]))
            stack.enter_context(patch("validate_repository.baseline_check", return_value=baseline))
            stack.enter_context(patch("validate_repository.unit_checks", return_value=units))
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
                "validate_repository.validate_baselines.validate_path",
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


class BehaviorContractTests(unittest.TestCase):
    def write_contract_fixture(
        self,
        root: Path,
        *,
        grader: str = "deterministic",
        skill_name: str = "skill-writing",
    ) -> tuple[Path, Path, dict]:
        skill_root = root / skill_name
        skill_root.mkdir(parents=True)
        (skill_root / "SKILL.md").write_text(
            f"""---
name: {skill_name}
description: Use when testing a behavior runner contract.
metadata:
  version: "1.0.0"
  source: test
---
# Contract fixture
""",
            encoding="utf-8",
        )
        eval_root = root / "evals" / skill_name
        baseline_root = eval_root / "baselines"
        baseline_root.mkdir(parents=True)
        (eval_root / "cases.yaml").write_text(
            f"""schema_version: 1
suite: contract-fixture
skill: {skill_name}
visibility: private
cases:
  - id: routes-fixture
    kind: routing
    critical: true
    prompt: fixture
    expected:
      activation: required
      assertions:
        - id: activates-fixture
          statement: activates
          grader: {grader}
          critical: true
""",
            encoding="utf-8",
        )
        current = baseline_root / "current.yaml"
        current.write_text("fixture-current\n", encoding="utf-8")
        artifact_root = eval_root / "artifacts" / "run-1"
        context = current_context(root, skill_name)
        report = {
            "snapshot": {
                "skill_md_sha256": context.skill_sha256,
                "package_sha256": context.package_sha256,
                "cases_sha256": context.cases_sha256,
            },
            "runner": {
                "name": "fake-runner",
                "version": "1",
                "command": "fake",
                "platform": "test",
                "runtime": "python-test",
                "model": "test-model",
                "runs_per_case": 1,
                "model_graded_assertions": grader == "model",
            },
            "cases": [
                {
                    "id": "routes-fixture",
                    "runs": [
                        {
                            "activation": "pass",
                            "assertions": {
                                "activates-fixture": "pass",
                            },
                        }
                        for _ in range(1)
                    ],
                }
            ],
            "gate": {"status": "pass"},
        }
        attempt = build_canonical_baseline(
            report,
            context=context,
            artifact_root=artifact_root,
            scope="full",
            run_id="run-1",
        )
        attempt_path = baseline_root / "latest-attempt.yaml"
        attempt_path.write_text(
            yaml_module().safe_dump(attempt, sort_keys=False),
            encoding="utf-8",
        )
        return attempt_path, artifact_root, attempt

    def write_artifacts(
        self, artifact_root: Path, *, grader: str = "deterministic"
    ) -> None:
        artifact_root.mkdir(parents=True, exist_ok=True)
        (artifact_root / "raw-report.yaml").write_text(
            """report: true
usage:
  target_calls: 1
  grader_calls: 0
  calibration_calls: 0
  wall_time_seconds: 1.0
""",
            encoding="utf-8",
        )
        for run_number in range(1, 2):
            run_root = artifact_root / "routes-fixture" / f"run-{run_number}"
            run_root.mkdir(parents=True)
            trace_path = run_root / "trace.jsonl"
            final_path = run_root / "final.txt"
            trace_path.write_text('{"event":"done"}\n', encoding="utf-8")
            final_path.write_text("done\n", encoding="utf-8")
            metadata = {
                "case": "routes-fixture",
                "run": run_number,
                "trace": str(trace_path),
                "trace_sha256": file_sha256_or_none(trace_path),
                "final": str(final_path),
                "final_sha256": file_sha256_or_none(final_path),
                "graded": {
                    "assertions": [
                        {
                            "id": "activates-fixture",
                            "grader": grader,
                            "outcome": "pass",
                        }
                    ]
                },
            }
            (run_root / "run-meta.json").write_text(
                json.dumps(metadata),
                encoding="utf-8",
            )

    def write_model_grade_artifacts(self, run_root: Path) -> Path:
        grade_root = run_root / "model-grader"
        grade_root.mkdir()
        files = {
            "prompt": grade_root / "prompt.txt",
            "output": grade_root / "result.txt",
            "trace": grade_root / "trace.jsonl",
            "stderr": grade_root / "stderr.log",
        }
        for name, path in files.items():
            path.write_text(f"{name}\n", encoding="utf-8")
        grade_path = grade_root / "model-grade.json"
        grade = {
            "case": "routes-fixture",
            "run": 1,
            "model": "test-model",
            "assertions": {
                "activates-fixture": {
                    "outcome": "pass",
                    "evidence": "direct",
                }
            },
        }
        for name, path in files.items():
            grade[name] = str(path)
            grade[f"{name}_sha256"] = file_sha256_or_none(path)
        grade_path.write_text(json.dumps(grade), encoding="utf-8")
        metadata_path = run_root / "run-meta.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["model_grade"] = str(grade_path)
        metadata["model_grade_sha256"] = file_sha256_or_none(grade_path)
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        return grade_path

    def assess(
        self,
        root: Path,
        attempt_path: Path,
        artifact_root: Path,
        attempt: dict,
        *,
        stdout: str | None = None,
        expected_scope: str = "full",
        previous_attempt_sha256: str | None = None,
        expected_current_fingerprint: dict[str, int | str] | None = None,
        process_status: str = "pass",
        grader_model: str | None = None,
        expected_case_ids: list[str] | None = None,
        skill_name: str = "skill-writing",
        expected_schedule_seed: int | None = None,
        expected_target_adapter: dict | None = None,
        expected_grader_adapter: dict | None = None,
    ) -> dict:
        if expected_current_fingerprint is None:
            expected_current_fingerprint = current_baseline_fingerprint(
                root,
                skill_name,
            )
        return assess_behavior_result(
            root,
            skill_name,
            model="test-model",
            grader_model=grader_model,
            expected_scope=expected_scope,
            artifact_root=artifact_root,
            attempt_path=attempt_path,
            previous_attempt_sha256=previous_attempt_sha256,
            expected_current_fingerprint=expected_current_fingerprint,
            process={
                "status": process_status,
                "exit_code": 0 if process_status == "pass" else None,
                "command": ["fake"],
                "stdout": json.dumps(attempt) if stdout is None else stdout,
                "stderr": "",
            },
            expected_case_ids=expected_case_ids,
            expected_schedule_seed=expected_schedule_seed,
            expected_target_adapter=expected_target_adapter,
            expected_grader_adapter=expected_grader_adapter,
        )

    def error_codes(self, report: dict) -> set[str]:
        return {finding["code"] for finding in report["errors"]}

    def test_valid_full_attempt_is_behavior_pass_but_not_full_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["behavior"]["full_gate"])
        self.assertFalse(report["full_validation"])

    def test_no_output_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(root, attempt_path, artifact_root, attempt, stdout="")

        self.assertIn("behavior.no_output", self.error_codes(report))

    def test_malformed_json_output_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                stdout="not-json",
            )

        self.assertIn("behavior.malformed_output", self.error_codes(report))

    def test_malformed_attempt_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            attempt_path.write_text("[]\n", encoding="utf-8")

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.attempt_malformed", self.error_codes(report))

    def test_missing_artifact_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.artifact_missing", self.error_codes(report))
        self.assertIn("behavior.case_artifact_missing", self.error_codes(report))

    def test_every_declared_run_artifact_is_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            (artifact_root / "routes-fixture" / "run-1" / "run-meta.json").unlink()

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.case_artifact_missing", self.error_codes(report))

    def test_malformed_run_metadata_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            metadata = artifact_root / "routes-fixture" / "run-1" / "run-meta.json"
            metadata.write_text("not-json\n", encoding="utf-8")

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.run_metadata_malformed", self.error_codes(report))

    def test_trace_and_final_hashes_are_bound_to_each_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            trace = artifact_root / "routes-fixture" / "run-1" / "trace.jsonl"
            trace.write_text("changed\n", encoding="utf-8")

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.run_artifact_hash", self.error_codes(report))

    def test_behavior_artifact_requires_cost_and_timing_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            (artifact_root / "raw-report.yaml").write_text(
                "report: true\n", encoding="utf-8"
            )

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.usage_receipt", self.error_codes(report))

    def test_canonical_attempt_validates_raw_schedule_commands_and_freeze_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(
                root, skill_name="diagnose"
            )
            self.write_artifacts(artifact_root)
            target_adapter = {
                "codex": sys.executable,
                "codex_command": None,
                "codex_npx_version": None,
            }
            grader_adapter = dict(target_adapter)
            identity = command_identity([sys.executable])
            snapshot = artifact_root / "snapshot"
            snapshot.mkdir()
            snapshot_target = snapshot / "skills" / "diagnose"
            snapshot_target.mkdir(parents=True)
            snapshot_skill = snapshot_target / "SKILL.md"
            snapshot_skill.write_bytes((root / "diagnose" / "SKILL.md").read_bytes())
            context = current_context(root, "diagnose")
            freeze_path = snapshot / "freeze-manifest.json"
            freeze = {
                "target_skill": "diagnose",
                "target_relpath": "skills/diagnose",
                "skill_md_sha256": context.skill_sha256,
                "package_sha256": context.package_sha256,
                "cases_sha256": context.cases_sha256,
                "target_model": "test-model",
                "grader_model": None,
                "schedule_seed": 17,
                "target_adapter": target_adapter,
                "grader_adapter": grader_adapter,
                "target_command": identity,
                "grader_command": identity,
                "files": {
                    "skills/diagnose/SKILL.md": sha256_file(snapshot_skill),
                },
            }
            freeze_path.write_text(json.dumps(freeze), encoding="utf-8")
            raw_path = artifact_root / "raw-report.yaml"
            raw = {
                "snapshot": {
                    "path": str(snapshot.resolve()),
                    "target_path": str(snapshot_target.resolve()),
                    "sha256": sha256_tree(snapshot),
                    "freeze_manifest": str(freeze_path.resolve()),
                    "skill_md_sha256": context.skill_sha256,
                    "package_sha256": context.package_sha256,
                    "cases_sha256": context.cases_sha256,
                },
                "runner": {
                    "model": "test-model",
                    "grader_model": None,
                    "schedule_seed": 17,
                    "target_adapter": target_adapter,
                    "grader_adapter": grader_adapter,
                    "target_command": identity,
                    "grader_command": identity,
                },
                "schedule": {
                    "seed": 17,
                    "epochs": [["routes-fixture"]],
                    "completed_runs": 1,
                },
                "usage": {
                    "target_calls": 1,
                    "grader_calls": 0,
                    "calibration_calls": 0,
                    "wall_time_seconds": 1.0,
                },
            }
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            kwargs = {
                "skill_name": "diagnose",
                "expected_schedule_seed": 17,
                "expected_target_adapter": target_adapter,
                "expected_grader_adapter": grader_adapter,
            }
            valid = self.assess(root, attempt_path, artifact_root, attempt, **kwargs)
            raw["schedule"]["epochs"][0] = ["routes-fixture", "routes-fixture"]
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            bad_schedule = self.assess(root, attempt_path, artifact_root, attempt, **kwargs)
            raw["schedule"]["epochs"][0] = ["routes-fixture"]
            raw["runner"]["target_command"] = {"command": "tampered", "files": {}}
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            bad_command = self.assess(root, attempt_path, artifact_root, attempt, **kwargs)
            raw["runner"]["target_command"] = identity
            freeze["schedule_seed"] = 99
            freeze_path.write_text(json.dumps(freeze), encoding="utf-8")
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            bad_freeze = self.assess(root, attempt_path, artifact_root, attempt, **kwargs)
            freeze["schedule_seed"] = 17
            freeze_path.write_text(json.dumps(freeze), encoding="utf-8")
            raw["snapshot"]["sha256"] = sha256_tree(snapshot)
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            snapshot_skill.unlink()
            missing_snapshot = self.assess(
                root, attempt_path, artifact_root, attempt, **kwargs
            )
            snapshot_skill.write_bytes((root / "diagnose" / "SKILL.md").read_bytes())
            raw["snapshot"]["sha256"] = sha256_tree(snapshot)
            raw_path.write_text(
                yaml_module().safe_dump(raw, sort_keys=False), encoding="utf-8"
            )
            snapshot_skill.write_text("tampered\n", encoding="utf-8")
            tampered_snapshot = self.assess(
                root, attempt_path, artifact_root, attempt, **kwargs
            )

        self.assertNotIn("behavior.schedule_receipt", self.error_codes(valid))
        self.assertNotIn("behavior.command_identity", self.error_codes(valid))
        self.assertNotIn("behavior.freeze_manifest", self.error_codes(valid))
        self.assertIn("behavior.schedule_receipt", self.error_codes(bad_schedule))
        self.assertIn("behavior.command_identity", self.error_codes(bad_command))
        self.assertIn("behavior.freeze_manifest", self.error_codes(bad_freeze))
        self.assertIn("behavior.freeze_manifest", self.error_codes(missing_snapshot))
        self.assertIn("behavior.freeze_manifest", self.error_codes(tampered_snapshot))

    def test_declared_model_grade_and_nested_artifacts_are_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(
                root, grader="model"
            )
            self.write_artifacts(artifact_root, grader="model")
            run_root = artifact_root / "routes-fixture" / "run-1"
            grade_path = self.write_model_grade_artifacts(run_root)
            grade_path.unlink()

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn(
            "behavior.model_grade_artifact_missing", self.error_codes(report)
        )

    def test_model_graded_case_cannot_omit_model_grade_declaration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(
                root, grader="model"
            )
            self.write_artifacts(artifact_root, grader="model")

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn(
            "behavior.model_grade_artifact_missing", self.error_codes(report)
        )

    def test_model_grade_assertions_must_match_run_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(
                root, grader="model"
            )
            self.write_artifacts(artifact_root, grader="model")
            run_root = artifact_root / "routes-fixture" / "run-1"
            self.write_model_grade_artifacts(run_root)
            metadata_path = run_root / "run-meta.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["graded"]["assertions"][0]["outcome"] = "fail"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn(
            "behavior.model_grade_assertion_mismatch", self.error_codes(report)
        )

    def test_tampered_model_grade_nested_artifact_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(
                root, grader="model"
            )
            self.write_artifacts(artifact_root, grader="model")
            run_root = artifact_root / "routes-fixture" / "run-1"
            self.write_model_grade_artifacts(run_root)
            (run_root / "model-grader" / "prompt.txt").write_text(
                "tampered\n", encoding="utf-8"
            )

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn(
            "behavior.model_grade_artifact_hash", self.error_codes(report)
        )

    def test_attempt_artifact_identity_is_bound_to_fresh_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            attempt["artifacts"]["run_id"] = "some-other-run"
            attempt["artifacts"]["location"] = "evals/skill-writing/artifacts/old"
            attempt_path.write_text(
                yaml_module().safe_dump(attempt, sort_keys=False),
                encoding="utf-8",
            )

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.artifact_run_id", self.error_codes(report))
        self.assertIn("behavior.artifact_location", self.error_codes(report))

    def test_attempt_model_is_bound_to_requested_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            attempt["runner"]["model"] = "different-model"
            attempt_path.write_text(
                yaml_module().safe_dump(attempt, sort_keys=False),
                encoding="utf-8",
            )

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.model_mismatch", self.error_codes(report))

    def test_requested_grader_requires_calibration_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            fixture = root / "evals" / "skill-writing" / "grader-calibration.yaml"
            fixture.write_text("schema_version: 1\ncases: []\n", encoding="utf-8")
            attempt["runner"]["grader_model"] = "test-grader"
            attempt["runner"]["grader_calibration_sha256"] = file_sha256_or_none(
                fixture
            )
            attempt_path.write_text(
                yaml_module().safe_dump(attempt, sort_keys=False),
                encoding="utf-8",
            )

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                grader_model="test-grader",
            )

        self.assertIn(
            "behavior.grader_calibration_artifact", self.error_codes(report)
        )
        self.assertIn("behavior.grader_support_contract", self.error_codes(report))

    def test_missing_attempt_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            attempt_path.unlink()

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("behavior.attempt_missing", self.error_codes(report))

    def test_stale_accepted_evidence_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            attempt["evidence"]["skill_sha256"] = "0" * 64
            attempt_path.write_text(
                yaml_module().safe_dump(attempt, sort_keys=False),
                encoding="utf-8",
            )

            report = self.assess(root, attempt_path, artifact_root, attempt)

        self.assertIn("baseline.acceptance.stale", self.error_codes(report))

    def test_targeted_request_cannot_masquerade_as_full(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                expected_scope="targeted",
            )

        self.assertIn("behavior.scope_mismatch", self.error_codes(report))

    def test_combined_targeted_report_must_cover_every_requested_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                expected_case_ids=["routes-fixture", "missing-selected-case"],
            )

        self.assertIn("behavior.selected_cases_mismatch", self.error_codes(report))

    def test_probe_is_valid_diagnostic_but_cannot_mutate_or_promote(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, _attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            context = current_context(root, "skill-writing")
            run = {
                "run": 1,
                "activation": "pass",
                "assertions": [
                    {
                        "id": "activates-fixture",
                        "critical": True,
                        "grader": "deterministic",
                        "outcome": "pass",
                    }
                ],
            }
            probe = {
                "schema_version": 1,
                "suite": "fixture-suite",
                "skill": "skill-writing",
                "mode": "probe",
                "snapshot": {
                    "skill_md_sha256": context.skill_sha256,
                    "package_sha256": context.package_sha256,
                    "cases_sha256": context.cases_sha256,
                },
                "runner": {
                    "name": "fake-runner",
                    "version": "1",
                    "command": "fake",
                    "platform": "test",
                    "runtime": "python-test",
                    "model": "test-model",
                    "runs_per_case": 1,
                },
                "selection": {
                    "scope": "probe",
                    "requested_case_ids": ["routes-fixture"],
                    "selected_case_ids": ["routes-fixture"],
                    "selected_case_count": 1,
                },
                "cases": [
                    {
                        "id": "routes-fixture",
                        "kind": "routing",
                        "critical": True,
                        "result": "pass",
                        "runs": [run],
                    }
                ],
                "diagnostic": {"status": "pass"},
                "gate": {"status": "blocked"},
                "usage": {
                    "target_calls": 1,
                    "grader_calls": 0,
                    "calibration_calls": 0,
                    "wall_time_seconds": 1.0,
                },
            }
            (artifact_root / "raw-report.yaml").write_text(
                yaml_module().safe_dump(probe, sort_keys=False), encoding="utf-8"
            )
            previous = file_sha256_or_none(attempt_path)
            current_before = current_baseline_fingerprint(root, "skill-writing")
            report = assess_probe_result(
                root,
                "skill-writing",
                model="test-model",
                grader_model=None,
                artifact_root=artifact_root,
                attempt_path=attempt_path,
                previous_attempt_sha256=previous,
                expected_current_fingerprint=current_before,
                process={
                    "status": "pass",
                    "exit_code": 0,
                    "command": ["fake"],
                    "stdout": json.dumps(probe),
                    "stderr": "",
                },
                expected_case_ids=["routes-fixture"],
            )

        self.assertEqual(report["status"], "pass", report["errors"])
        self.assertEqual(report["scope"], "probe")
        self.assertEqual(report["gate"]["status"], "blocked")
        self.assertEqual(report["baseline"]["status"], "unchanged")
        self.assertFalse(report["behavior"]["full_gate"])

    def test_current_baseline_mutation_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            expected = current_baseline_fingerprint(root, "skill-writing")
            current = root / "evals" / "skill-writing" / "baselines" / "current.yaml"
            current.write_text("mutated\n", encoding="utf-8")

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                expected_current_fingerprint=expected,
            )

        self.assertIn("behavior.current_mutated", self.error_codes(report))

    def test_unchanged_previous_attempt_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)
            previous = file_sha256_or_none(attempt_path)

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                previous_attempt_sha256=previous,
            )

        self.assertIn("behavior.attempt_unchanged", self.error_codes(report))

    def test_behavior_process_timeout_is_unknown_and_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempt_path, artifact_root, attempt = self.write_contract_fixture(root)
            self.write_artifacts(artifact_root)

            report = self.assess(
                root,
                attempt_path,
                artifact_root,
                attempt,
                process_status="timeout",
            )

        self.assertIn("behavior.timeout", self.error_codes(report))
        self.assertEqual(report["behavior"]["status"], "unknown")


class RegressionContractTests(unittest.TestCase):
    def write_cases(self, root: Path) -> None:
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

    def regression_args(self, root: Path) -> argparse.Namespace:
        return argparse.Namespace(
            repo_root=root,
            skill="skill-writing",
            allow_llm=True,
            model="target-model",
            grader_model="grader-model",
            schedule_seed=17,
            affected_case_id=["affected"],
            adjacent_case_id=["adjacent"],
            runs=1,
            jobs=2,
            timeout=30.0,
            process_timeout=60.0,
            artifact_root=None,
            json=True,
        )

    def test_regression_cli_accepts_only_explicit_case_sets(self) -> None:
        args = parse_args(
            [
                "regression",
                "--skill",
                "skill-writing",
                "--allow-llm",
                "--model",
                "target-model",
                "--grader-model",
                "grader-model",
                "--schedule-seed",
                "17",
                "--affected-case-id",
                "affected",
                "--adjacent-case-id",
                "adjacent",
            ]
        )

        self.assertEqual(args.mode, "program-and-llm-check")
        self.assertEqual(args.affected_case_id, ["affected"])
        self.assertEqual(args.adjacent_case_id, ["adjacent"])

    def test_acceptance_level_uses_highest_required_risk_and_never_downgrades(self) -> None:
        self.assertEqual(
            minimum_validation_level(["copy_edit"]), "deterministic-checked"
        )
        self.assertEqual(
            minimum_validation_level(["target_rule", "routing"]),
            "regression-checked",
        )
        self.assertEqual(
            minimum_validation_level(["target_rule", "shared_runner"]),
            "full-validated",
        )
        escalated = validation_metadata(
            "regression", passed=True, required_level="full-validated"
        )
        self.assertEqual(escalated["level"], "full-validated")
        self.assertEqual(escalated["attained_level"], "regression-checked")
        self.assertEqual(escalated["conclusion"], "blocked")
        self.assertEqual(
            validation_metadata("regression", passed=True)["label"],
            "变更回归验证通过",
        )
        with self.assertRaisesRegex(ValueError, "unknown change type"):
            minimum_validation_level(["guess-from-git-history"])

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

    def test_regression_program_check_failure_blocks_before_behavior_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            (root / "skill-writing").mkdir()
            (root / "skill-writing" / "SKILL.md").write_text(
                "---\nname: skill-writing\ndescription: fixture\n---\n",
                encoding="utf-8",
            )
            (root / "evals" / "skill-writing" / "runner.py").write_text(
                "raise SystemExit('must not run')\n", encoding="utf-8"
            )
            with patch(
                "validate_repository.program_check_report",
                return_value={
                    "status": "fail",
                    "checks": [{"id": "program-check", "status": "fail"}],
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

    def test_regression_artifact_contract_rejects_bad_runs_missing_calibration_and_full_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            artifact_root = Path(tmp)
            snapshot = artifact_root / "snapshot"
            snapshot.mkdir()
            manifest = snapshot / "freeze-manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "skill_md_sha256": "a" * 64,
                        "package_sha256": "b" * 64,
                        "cases_sha256": "c" * 64,
                        "target_model": "target-model",
                        "grader_model": "grader-model",
                        "schedule_seed": 17,
                    }
                ),
                encoding="utf-8",
            )
            raw = {
                "snapshot": {
                    "sha256": "d" * 64,
                    "skill_md_sha256": "a" * 64,
                    "package_sha256": "b" * 64,
                    "cases_sha256": "c" * 64,
                    "freeze_manifest": str(manifest),
                },
                "runner": {
                    "target_model": "target-model",
                    "grader_model": "grader-model",
                    "schedule_seed": 17,
                    "command": "runner --json",
                    "jobs": 2,
                    "runs_per_case": 3,
                    "source_sha256": "e" * 64,
                    "runner_support_sha256": "f" * 64,
                },
                "schedule": {"seed": 17},
                "execution_ledger": {
                    "target": {"calls": 3, "wall_seconds": 1, "retries": 0, "retry_owner": "infrastructure"},
                    "grader": {"calls": 3, "wall_seconds": 1, "retries": 0, "retry_owner": "infrastructure"},
                    "calibration": {"required": True, "status": "unknown", "calls": 1, "wall_seconds": 1, "retries": 0, "retry_owner": "infrastructure"},
                },
            }
            (artifact_root / "raw-report.yaml").write_text(
                yaml_module().safe_dump(raw), encoding="utf-8"
            )
            errors, _ = regression_artifact_errors(
                artifact_root,
                {"baseline_kind": "full", "results": {"cases": []}},
                repo_root=artifact_root,
                skill="skill-writing",
                target_model="target-model",
                grader_model="grader-model",
                schedule_seed=17,
                runs=1,
                selected_case_ids={"affected"},
            )

        codes = {error["code"] for error in errors}
        self.assertIn("regression.runner_config", codes)
        self.assertIn("regression.calibration_failed", codes)
        self.assertIn("regression.scope_mismatch", codes)

    def test_regression_requires_explicit_models_and_seed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            args = self.regression_args(root)
            args.grader_model = None
            report = regression_report(args)

        self.assertFalse(report["regression_checked"])
        self.assertIn(
            "regression.model_required",
            {error["code"] for error in report["errors"]},
        )

    def test_regression_requires_one_run_and_distinct_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_cases(root)
            args = self.regression_args(root)
            args.runs = 3
            report = regression_report(args)
            self.assertIn(
                "regression.runs_required",
                {error["code"] for error in report["errors"]},
            )

            args.runs = 1
            args.grader_model = args.model
            report = regression_report(args)
            self.assertIn(
                "regression.model_independence",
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
                "validate_repository.program_check_report", return_value={"status": "pass"}
            ), patch("validate_repository.behavior_report", return_value=behavior):
                report = regression_report(self.regression_args(root))

        self.assertFalse(report["regression_checked"])
        self.assertIn(
            "regression.targeted_behavior_failed",
            {error["code"] for error in report["errors"]},
        )

    def test_regression_artifact_hash_drift_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            artifact_root = Path(tmp)
            snapshot = artifact_root / "snapshot"
            snapshot.mkdir()
            manifest = snapshot / "freeze-manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "skill_md_sha256": "0" * 64,
                        "package_sha256": "b" * 64,
                        "cases_sha256": "c" * 64,
                        "target_model": "target-model",
                        "grader_model": "grader-model",
                        "schedule_seed": 17,
                    }
                ),
                encoding="utf-8",
            )
            raw = {
                "snapshot": {
                    "sha256": "d" * 64,
                    "skill_md_sha256": "a" * 64,
                    "package_sha256": "b" * 64,
                    "cases_sha256": "c" * 64,
                    "freeze_manifest": str(manifest),
                },
                "runner": {
                    "target_model": "target-model",
                    "grader_model": "grader-model",
                    "schedule_seed": 17,
                    "command": "runner --json",
                    "jobs": 2,
                    "runs_per_case": 1,
                    "source_sha256": "e" * 64,
                    "runner_support_sha256": "f" * 64,
                },
                "schedule": {"seed": 17},
                "execution_ledger": {
                    "target": {"calls": 3, "wall_seconds": 1, "retries": 0, "retry_owner": "infrastructure"},
                    "grader": {"calls": 0, "wall_seconds": 0, "retries": 0, "retry_owner": "infrastructure"},
                    "calibration": {"required": False, "status": "not_required", "calls": 0, "wall_seconds": 0, "retries": 0, "retry_owner": "infrastructure"},
                },
            }
            (artifact_root / "raw-report.yaml").write_text(
                yaml_module().safe_dump(raw), encoding="utf-8"
            )
            errors, _ = regression_artifact_errors(
                artifact_root,
                {
                    "baseline_kind": "targeted",
                    "results": {"cases": [{"id": "affected"}]},
                },
                repo_root=artifact_root,
                skill="skill-writing",
                target_model="target-model",
                grader_model="grader-model",
                schedule_seed=17,
                runs=1,
                selected_case_ids={"affected"},
            )

        self.assertIn("regression.freeze_manifest", {error["code"] for error in errors})


if __name__ == "__main__":
    unittest.main()
