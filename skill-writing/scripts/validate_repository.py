#!/usr/bin/env python3
"""Run programmatic repository checks and explicitly selected LLM checks."""

from __future__ import annotations

import argparse
import json
import math
import platform
import random
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import validate_baselines
from skill_validation import common as validation_common
from skill_validation import policy as validation_policy
from skill_validation import validator as validate_skill
from baseline_contract import (
    behavior_runner_path,
    build_canonical_baseline,
    current_context,
    sha256_package,
    validate_baseline,
    yaml_module,
)
from promote_baseline import promote_baseline
from runtime_contract import require_python_runtime


SOURCE_REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_SUPPORT = SOURCE_REPO_ROOT / "evals"
if str(EVAL_SUPPORT) not in sys.path:
    sys.path.insert(0, str(EVAL_SUPPORT))

from runner_support import (  # noqa: E402
    codex_command_prefix,
    command_identity,
    current_baseline_fingerprint,
    file_sha256_or_none,
    kill_process_tree,
    popen_start_kwargs,
    sha256_file,
    sha256_tree,
)


RECEIPT_SCHEMA_VERSION = 1
DEFAULT_JOBS = 6
CONTRACTED_BEHAVIOR_RUNNERS = (
    "article-writing",
    "browser-qa",
    "caveman",
    "code-comments",
    "code-naming",
    "codex-finishing-development-branch",
    "codex-memories-maintenance",
    "memory-maintenance",
    "plain-language",
    "codex-task-create",
    "codex-task-manage",
    "codex-task-write-review-loop",
    "conventional-commits",
    "delivery-partner",
    "diagnose",
    "docs-audit",
    "durable-docs-writing",
    "durable-context-sync",
    "goal-framer",
    "grill",
    "handoff",
    "improve-codebase-architecture",
    "product-partner",
    "premise-audit",
    "research",
    "review-server-side-change-risk",
    "skill-lifecycle-sync",
    "skill-writing",
    "tdd",
    "verification-before-completion",
    "zoom-out",
)
COMMAND_ALIASES = {
    "fast": "program-check",
    "behavior": "llm-check",
    "regression": "program-and-llm-check",
}
COMMANDS = {
    "program-check",
    "llm-check",
    "program-and-llm-check",
    *COMMAND_ALIASES,
    "status",
    "promote",
}

STALE_BASELINE_CODES = frozenset(
    {
        "baseline.current.mismatch",
        "baseline.case.unexpected",
        "baseline.case.kind",
        "baseline.case.critical",
        "baseline.assertion.unexpected",
        "baseline.assertion.critical",
        "baseline.assertion.missing",
        "baseline.acceptance.stale",
        "baseline.acceptance.case_set",
    }
)


def frozen_snapshot_files(snapshot_path: Path, manifest_path: Path) -> dict[str, str]:
    entries = (
        (path.relative_to(snapshot_path).as_posix(), path)
        for path in snapshot_path.rglob("*")
        if path.is_file() and path.resolve() != manifest_path.resolve()
    )
    return {
        relative: sha256_file(path)
        for relative, path in sorted(entries, key=lambda row: row[0])
    }


VALIDATION_LEVELS = {
    "deterministic-checked": 1,
    "targeted-validated": 2,
    "regression-checked": 3,
    "full-validated": 4,
}
SCOPE_LEVELS = {
    "deterministic": ("deterministic-checked", "deterministic-checked"),
    "targeted": ("targeted-validated", "targeted-validated"),
    "regression": ("regression-checked", "regression-checked"),
    "full": ("full-validated", "full-validated"),
}
CONCLUSION_LABELS = {
    "deterministic-checked": "基础检查通过",
    "targeted-validated": "指定范围验证通过",
    "regression-checked": "变更回归验证通过",
    "full-validated": "全量正式验收通过",
    "blocked": "阻断（尚未达到所需验收）",
    "none": "不构成验收结论",
}
CHANGE_MINIMUM_LEVELS = {
    "copy_edit": "deterministic-checked",
    "deterministic_fixture": "deterministic-checked",
    "target_rule": "regression-checked",
    "routing": "regression-checked",
    "core_protocol": "regression-checked",
    "case_contract": "full-validated",
    "target_runner": "full-validated",
    "shared_runner": "full-validated",
    "grader_or_calibration": "full-validated",
    "validator_or_baseline_contract": "full-validated",
    "model_config": "full-validated",
    "skill_layout": "full-validated",
    "release_or_current_acceptance": "full-validated",
}


def minimum_validation_level(change_types: Sequence[str]) -> str:
    """Return the repository-policy floor; unknown change classes fail closed."""

    if not change_types:
        raise ValueError("at least one change type is required")
    levels = []
    for change_type in change_types:
        try:
            levels.append(CHANGE_MINIMUM_LEVELS[change_type])
        except KeyError as exc:
            raise ValueError(f"unknown change type: {change_type}") from exc
    return max(levels, key=lambda level: VALIDATION_LEVELS[level])


def validation_metadata(
    scope: str,
    *,
    passed: bool,
    required_level: str | None = None,
    finalizable: bool = True,
) -> dict[str, str | bool]:
    """Keep scope, achieved evidence and repository-policy floor distinct."""

    if scope not in SCOPE_LEVELS:
        return {
            "level": "none",
            "attained_level": "none",
            "conclusion": "none",
            "label": CONCLUSION_LABELS["none"],
            "passed": False,
        }
    attained, conclusion = SCOPE_LEVELS[scope]
    required = required_level or attained
    if required not in VALIDATION_LEVELS:
        raise ValueError(f"unknown validation level: {required}")
    effective = max((attained, required), key=lambda level: VALIDATION_LEVELS[level])
    is_conclusive = (
        passed
        and finalizable
        and VALIDATION_LEVELS[attained] >= VALIDATION_LEVELS[required]
    )
    resolved_conclusion = conclusion if is_conclusive else "blocked"
    return {
        "level": effective,
        "attained_level": attained,
        "conclusion": resolved_conclusion,
        "label": CONCLUSION_LABELS[resolved_conclusion],
        "passed": is_conclusive,
    }


def positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def positive_integer(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)

    program_check = subparsers.add_parser(
        "program-check",
        aliases=["fast"],
        help="run programmatic repository checks; does not call an LLM",
    )
    add_common_arguments(program_check)
    program_check.add_argument(
        "--unit-timeout",
        type=positive_number,
        default=300.0,
        help="hard timeout in seconds for each deterministic test file",
    )

    status = subparsers.add_parser("status", help="report runner and baseline state")
    add_common_arguments(status)

    llm_check = subparsers.add_parser(
        "llm-check",
        aliases=["behavior"],
        help="run LLM checks for exactly one explicitly selected skill",
    )
    add_common_arguments(llm_check)
    llm_check.add_argument("--skill", required=True)
    llm_check.add_argument("--allow-llm", action="store_true")
    llm_check.add_argument("--model")
    llm_check.add_argument("--grader-model")
    llm_check.add_argument(
        "--runs",
        type=positive_integer,
        default=1,
        help="default 1; use 3 only for an explicit critical or full acceptance run",
    )
    llm_check.add_argument("--jobs", type=positive_integer, default=DEFAULT_JOBS)
    llm_check.add_argument("--timeout", type=positive_number, default=900.0)
    llm_check.add_argument(
        "--process-timeout",
        type=positive_number,
        default=7200.0,
        help="hard timeout for the complete runner process",
    )
    llm_check.add_argument("--case-id", action="append", default=[])
    llm_check.add_argument("--artifact-root", type=Path)
    llm_check.add_argument("--schedule-seed", type=positive_integer)
    llm_check.add_argument("--codex")
    llm_check.add_argument("--codex-command")
    llm_check.add_argument("--codex-npx-version")
    llm_check.add_argument("--grader-codex")
    llm_check.add_argument("--grader-codex-command")
    llm_check.add_argument("--grader-codex-npx-version")

    program_and_llm_check = subparsers.add_parser(
        "program-and-llm-check",
        aliases=["regression"],
        help=(
            "run all programmatic checks, then LLM checks for exactly one "
            "explicitly selected skill"
        ),
    )
    add_common_arguments(program_and_llm_check)
    program_and_llm_check.add_argument("--skill", required=True)
    program_and_llm_check.add_argument("--allow-llm", action="store_true")
    program_and_llm_check.add_argument("--model")
    program_and_llm_check.add_argument("--grader-model")
    program_and_llm_check.add_argument("--schedule-seed", type=positive_integer)
    program_and_llm_check.add_argument("--runs", type=positive_integer, default=1)
    program_and_llm_check.add_argument("--jobs", type=positive_integer, default=DEFAULT_JOBS)
    program_and_llm_check.add_argument("--timeout", type=positive_number, default=900.0)
    program_and_llm_check.add_argument("--process-timeout", type=positive_number, default=7200.0)
    program_and_llm_check.add_argument("--affected-case-id", action="append", default=[])
    program_and_llm_check.add_argument("--adjacent-case-id", action="append", default=[])
    program_and_llm_check.add_argument("--artifact-root", type=Path)
    program_and_llm_check.add_argument("--codex")
    program_and_llm_check.add_argument("--codex-command")
    program_and_llm_check.add_argument("--codex-npx-version")
    program_and_llm_check.add_argument("--grader-codex")
    program_and_llm_check.add_argument("--grader-codex-command")
    program_and_llm_check.add_argument("--grader-codex-npx-version")

    promote = subparsers.add_parser(
        "promote",
        help="promote one contract-valid accepted attempt",
    )
    add_common_arguments(promote)
    promote.add_argument("--skill", required=True)
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    values = list(sys.argv[1:] if argv is None else argv)
    if not values:
        values.insert(0, "program-check")
    elif values[0] != "--help" and values[0] not in COMMANDS:
        values.insert(0, "program-check")
    parser = build_parser()
    invoked_mode = values[0] if values else "program-check"
    canonical_mode = COMMAND_ALIASES.get(invoked_mode, invoked_mode)
    skill_option_count = sum(
        value == "--skill" or value.startswith("--skill=") for value in values
    )
    if canonical_mode in {"llm-check", "program-and-llm-check"}:
        if skill_option_count == 0:
            parser.error(f"{canonical_mode} requires --skill <name>")
        if skill_option_count > 1:
            parser.error(f"{canonical_mode} accepts exactly one --skill <name>")
    args = parser.parse_args(values)
    args.invoked_mode = invoked_mode
    args.mode = COMMAND_ALIASES.get(args.mode, args.mode)
    return args


def discover_skills(repo_root: Path) -> list[str]:
    return sorted(
        path.parent.name for path in repo_root.glob("*/SKILL.md") if path.is_file()
    )


def discover_test_files(repo_root: Path) -> list[Path]:
    tests_root = repo_root / "tests"
    if not tests_root.is_dir():
        return []
    return sorted(path for path in tests_root.rglob("test_*.py") if path.is_file())


def behavior_inventory(repo_root: Path, skills: Sequence[str]) -> dict[str, list[str]]:
    inventory = {"present": [], "missing": [], "contracted": []}
    for skill in skills:
        runner = behavior_runner_path(repo_root, skill)
        if runner.is_file():
            inventory["present"].append(skill)
            if skill in CONTRACTED_BEHAVIOR_RUNNERS:
                inventory["contracted"].append(skill)
        else:
            inventory["missing"].append(skill)
    return inventory


def structure_check(repo_root: Path, skills: Sequence[str]) -> dict[str, Any]:
    errors = []
    for skill in skills:
        cases = repo_root / "evals" / skill / "cases.yaml"
        baseline = repo_root / "evals" / skill / "baselines" / "current.yaml"
        if not cases.is_file():
            errors.append(
                {
                    "code": "coverage.cases_missing",
                    "skill": skill,
                    "target": str(cases),
                }
            )
        if not baseline.is_file():
            errors.append(
                {
                    "code": "coverage.baseline_missing",
                    "skill": skill,
                    "target": str(baseline),
                }
            )
    return {
        "id": "repository-structure",
        "kind": "deterministic",
        "status": "fail" if errors else "pass",
        "errors": errors,
        "warnings": [],
    }


def skill_checks(repo_root: Path, skills: Sequence[str]) -> list[dict[str, Any]]:
    policy_path = repo_root / ".skill-writing.yaml"
    try:
        yaml = validation_common.yaml_module()
        policy = validation_policy.load_policy(policy_path, yaml)
    except (RuntimeError, ValueError) as exc:
        return [
            {
                "id": "skill-policy",
                "kind": "tool",
                "status": "tool_error",
                "errors": [{"code": "policy.unavailable", "message": str(exc)}],
                "warnings": [],
            }
        ]

    checks = []
    for skill in skills:
        root = repo_root / skill
        cases = repo_root / "evals" / skill / "cases.yaml"
        report = validate_skill.validate(
            root,
            yaml,
            policy,
            [cases] if cases.is_file() else [],
        )
        checks.append(
            {
                "id": f"skill:{skill}",
                "kind": "static",
                "status": report["status"],
                "errors": report["errors"],
                "warnings": report["warnings"],
            }
        )
    return checks


def baseline_check(repo_root: Path, skills: Sequence[str]) -> dict[str, Any]:
    reported_errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    checked = 0
    for skill in skills:
        path = repo_root / "evals" / skill / "baselines" / "current.yaml"
        if not path.is_file():
            continue
        checked += 1
        validate_baselines.validate_path(
            path,
            repo_root=repo_root,
            errors=reported_errors,
            warnings=warnings,
        )
    stale = [
        error for error in reported_errors if error.get("code") in STALE_BASELINE_CODES
    ]
    errors = [error for error in reported_errors if error not in stale]
    warnings.extend(stale)
    return {
        "id": "current-baselines",
        "kind": "deterministic",
        "status": "fail" if errors else "stale" if stale else "pass",
        "checked": checked,
        "errors": errors,
        "warnings": warnings,
    }


def output_tail(value: str | bytes, limit: int = 8000) -> str:
    text = (
        value.decode("utf-8", errors="replace")
        if isinstance(value, bytes)
        else value
    )
    return text if len(text) <= limit else text[-limit:]


def merge_process_output(first: str | bytes | None, second: str | bytes | None) -> str:
    """Normalize mixed subprocess output without duplicating a captured prefix."""
    first_text = output_tail(first or "", 1_000_000_000)
    second_text = output_tail(second or "", 1_000_000_000)
    if second_text.startswith(first_text):
        return second_text
    return first_text + second_text


def drain_terminated_process(
    process: subprocess.Popen[str],
    *,
    timeout: float = 5.0,
) -> tuple[str | bytes | None, str | bytes | None]:
    """Drain a terminated process with bounded waits only."""
    try:
        return process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        try:
            process.kill()
        except OSError:
            pass
        try:
            stdout, stderr = process.communicate(timeout=1.0)
        except subprocess.TimeoutExpired as final_exc:
            stdout, stderr = final_exc.stdout, final_exc.stderr
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
        return (
            merge_process_output(exc.stdout, stdout),
            merge_process_output(exc.stderr, stderr),
        )


def run_process(
    command: Sequence[str],
    cwd: Path,
    *,
    timeout: float,
    output_limit: int = 8000,
) -> dict[str, Any]:
    try:
        process = subprocess.Popen(
            list(command),
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            **popen_start_kwargs(),
        )
    except OSError as exc:
        return {
            "status": "tool_error",
            "command": list(command),
            "exit_code": None,
            "stdout": "",
            "stderr": str(exc),
        }
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        kill_process_tree(process)
        stdout, stderr = drain_terminated_process(process)
        return {
            "status": "timeout",
            "command": list(command),
            "exit_code": None,
            "stdout": output_tail(
                merge_process_output(exc.stdout, stdout),
                output_limit,
            ),
            "stderr": output_tail(
                merge_process_output(exc.stderr, stderr),
                output_limit,
            ),
        }
    return {
        "status": "pass" if process.returncode == 0 else "fail",
        "command": list(command),
        "exit_code": process.returncode,
        "stdout": output_tail(stdout, output_limit),
        "stderr": output_tail(stderr, output_limit),
    }


def unit_checks(repo_root: Path, *, timeout: float) -> list[dict[str, Any]]:
    checks = []
    for path in discover_test_files(repo_root):
        process = run_process(
            [sys.executable, str(path)],
            repo_root,
            timeout=timeout,
        )
        checks.append(
            {
                "id": f"unit:{path.relative_to(repo_root).as_posix()}",
                "kind": "unit",
                **process,
                "errors": []
                if process["status"] == "pass"
                else [
                    {
                        "code": "unit.timeout"
                        if process["status"] == "timeout"
                        else "unit.failed",
                        "message": (
                            f"test file exceeded {timeout:g} seconds"
                            if process["status"] == "timeout"
                            else process["stderr"] or process["stdout"]
                        ),
                    }
                ],
                "warnings": [],
            }
        )
    return checks


def candidate_sha(repo_root: Path) -> str:
    process = run_process(
        ["git", "rev-parse", "HEAD"],
        repo_root,
        timeout=10,
    )
    if process["status"] != "pass":
        return "unknown"
    value = process["stdout"].strip()
    return value if len(value) == 40 else "unknown"


def platform_receipt() -> dict[str, str]:
    return {
        "os": platform.system().lower(),
        "release": platform.release(),
        "runtime": f"python-{platform.python_version()}",
    }


def program_check_report(repo_root: Path, *, unit_timeout: float) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    skills = discover_skills(repo_root)
    inventory = behavior_inventory(repo_root, skills)
    checks = [structure_check(repo_root, skills)]
    checks.extend(skill_checks(repo_root, skills))
    baseline_result = baseline_check(repo_root, skills)
    checks.append(baseline_result)
    checks.extend(unit_checks(repo_root, timeout=unit_timeout))
    failures = [
        check for check in checks if check["status"] not in {"pass", "stale"}
    ]
    warning_count = sum(len(check.get("warnings", [])) for check in checks)
    status = "fail" if failures else "pass"
    check_statuses = {check["status"] for check in checks}
    tool_status = (
        "tool_error"
        if "tool_error" in check_statuses
        else "timeout"
        if "timeout" in check_statuses
        else "pass"
    )
    validation = validation_metadata("deterministic", passed=status == "pass")
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": status,
        "mode": "program-check",
        "tool_execution": {"status": tool_status},
        "gate": {"status": status},
        "scope": "repository",
        "repo_root": str(repo_root),
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": None,
        "artifact": None,
        "baseline": {
            "status": baseline_result["status"],
            "checked": baseline_result.get("checked", 0),
            "errors": baseline_result.get("errors", []),
            "warnings": baseline_result.get("warnings", []),
        },
        "summary": {
            "skills": len(skills),
            "checks": len(checks),
            "failures": len(failures),
            "warnings": warning_count,
            "behavior_runner_present": len(inventory["present"]),
            "behavior_runner_contracted": len(inventory["contracted"]),
            "behavior_missing": len(inventory["missing"]),
        },
        "checks": checks,
        "behavior": {
            "status": "not_run",
            **inventory,
            "note": "Behavior/LLM runners are inventoried only and never executed here.",
        },
        "validation_scope": "deterministic",
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "passed" if validation["passed"] else "blocked",
        "full_validation": False,
        "next_action": "fix failed deterministic checks"
        if failures
        else "run only the risk-required LLM cases explicitly with llm-check",
    }


def fast_report(repo_root: Path, *, unit_timeout: float) -> dict[str, Any]:
    """Legacy alias for callers that still import the old command-era name."""

    return program_check_report(repo_root, unit_timeout=unit_timeout)


def read_baseline(path: Path) -> dict[str, Any]:
    value = yaml_module().safe_load(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"baseline must be a mapping: {path}")
    return value


def baseline_behavior_status(baseline: dict[str, Any]) -> str:
    cases = baseline.get("results", {}).get("cases", [])
    results = [case.get("result") for case in cases if isinstance(case, dict)]
    if baseline.get("acceptance") == "accepted" and baseline.get("gate", {}).get("status") == "pass":
        return "pass"
    if "fail" in results or baseline.get("gate", {}).get("status") == "fail":
        return "fail"
    if not results or all(result == "not_run" for result in results):
        return "not_run"
    return "unknown"


def skill_status(repo_root: Path, skill: str) -> dict[str, Any]:
    runner = behavior_runner_path(repo_root, skill)
    current = repo_root / "evals" / skill / "baselines" / "current.yaml"
    errors: list[dict[str, str]] = []
    baseline: dict[str, Any] | None = None
    try:
        baseline = read_baseline(current)
        context = current_context(repo_root, skill)
        errors = validate_baseline(baseline, context=context)
    except (OSError, ValueError, RuntimeError) as exc:
        errors = [{"code": "baseline.unavailable", "message": str(exc)}]
    return {
        "skill": skill,
        "runner": {
            "status": "contracted"
            if runner.is_file() and skill in CONTRACTED_BEHAVIOR_RUNNERS
            else "present"
            if runner.is_file()
            else "missing",
            "path": str(runner),
        },
        "behavior": {
            "status": baseline_behavior_status(baseline) if baseline else "unknown"
        },
        "baseline": {
            "status": "valid" if not errors else "invalid",
            "acceptance": baseline.get("acceptance", "invalid") if baseline else "invalid",
            "gate": baseline.get("gate", {}).get("status", "unknown")
            if baseline
            else "unknown",
            "errors": errors,
        },
    }


def status_report(repo_root: Path) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    statuses = [skill_status(repo_root, skill) for skill in discover_skills(repo_root)]
    invalid = [item for item in statuses if item["baseline"]["status"] != "valid"]
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "pass",
        "mode": "status",
        "tool_execution": {"status": "pass"},
        "gate": {"status": "not_run"},
        "scope": "repository",
        "repo_root": str(repo_root),
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": None,
        "artifact": None,
        "baseline": {
            "status": "valid" if not invalid else "invalid",
            "invalid": len(invalid),
        },
        "skills": statuses,
        "behavior": {"status": "not_run"},
        "validation_scope": "read_only_status",
        "validation_level": "none",
        "attained_validation_level": "none",
        "validation_conclusion": "none",
        "validation_label": "只读状态（不构成验收）",
        "acceptance_status": "blocked",
        "full_validation": False,
        "next_action": "fix invalid current baseline records"
        if invalid
        else "run program-check for programmatic acceptance",
    }


def behavior_failure(
    repo_root: Path,
    skill: str,
    *,
    code: str,
    message: str,
    model: str | None,
) -> dict[str, Any]:
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "fail",
        "mode": "llm-check",
        "tool_execution": {"status": "not_run"},
        "gate": {"status": "blocked"},
        "scope": "unknown",
        "repo_root": str(repo_root.resolve()),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root.resolve()),
        "platform": platform_receipt(),
        "model": model,
        "artifact": None,
        "baseline": {"status": "not_written", "acceptance": "none"},
        "behavior": {"status": "not_run"},
        "errors": [{"code": code, "message": message}],
        "validation_scope": "behavior",
        "validation_level": "none",
        "attained_validation_level": "none",
        "validation_conclusion": "blocked",
        "validation_label": "阻断（尚未达到所需验收）",
        "acceptance_status": "blocked",
        "full_validation": False,
        "next_action": message,
    }


def regression_failure(
    repo_root: Path,
    skill: str,
    *,
    code: str,
    message: str,
    affected_case_ids: list[str],
    adjacent_case_ids: list[str],
    program_check: dict[str, Any] | None = None,
    required_level: str = "regression-checked",
) -> dict[str, Any]:
    validation = validation_metadata(
        "regression", passed=False, required_level=required_level
    )
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "fail",
        "mode": "program-and-llm-check",
        "tool_execution": {"status": "not_run"},
        "gate": {"status": "blocked", "blockers": [message]},
        "scope": "regression",
        "repo_root": str(repo_root.resolve()),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root.resolve()),
        "platform": platform_receipt(),
        "model": None,
        "artifact": None,
        "baseline": {"status": "not_written", "acceptance": "none"},
        "program_check": program_check or {"status": "not_run"},
        "fast": program_check or {"status": "not_run"},
        "regression": {
            "affected_case_ids": affected_case_ids,
            "adjacent_case_ids": adjacent_case_ids,
            "case_results": [],
            "targeted_behavior": "not_run",
        },
        "behavior": {"status": "not_run"},
        "regression_checked": False,
        "errors": [{"code": code, "message": message}],
        "validation_scope": "regression",
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "blocked",
        "full_validation": False,
        "next_action": message,
    }


def regression_case_sets(
    repo_root: Path,
    skill: str,
    affected_case_ids: Sequence[str],
    adjacent_case_ids: Sequence[str],
) -> tuple[dict[str, list[str]], list[dict[str, str]]]:
    """Validate caller-declared regression coverage without inferring impact."""

    errors: list[dict[str, str]] = []
    affected = list(affected_case_ids)
    adjacent = list(adjacent_case_ids)
    if not affected and not adjacent:
        errors.append(
            {
                "code": "regression.case_set_empty",
                "message": "provide explicit --affected-case-id and/or --adjacent-case-id values",
            }
        )
    all_ids = affected + adjacent
    duplicates = sorted({case_id for case_id in all_ids if all_ids.count(case_id) > 1})
    if duplicates:
        errors.append(
            {
                "code": "regression.case_duplicate",
                "message": "case IDs must occur once across affected and adjacent sets: "
                + ", ".join(duplicates),
            }
        )
    try:
        suite = yaml_module().safe_load(
            (repo_root / "evals" / skill / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )
        cases = suite.get("cases") if isinstance(suite, dict) else None
        if not isinstance(cases, list):
            raise ValueError("cases.yaml has no cases list")
        known = {row.get("id") for row in cases if isinstance(row, dict)}
    except (OSError, UnicodeError, ValueError, AttributeError, TypeError) as exc:
        errors.append(
            {
                "code": "regression.case_schema",
                "message": f"cannot load declared regression cases: {exc}",
            }
        )
        known = set()
    unknown = sorted(case_id for case_id in set(all_ids) if case_id not in known)
    if unknown:
        errors.append(
            {
                "code": "regression.case_unknown",
                "message": "unknown explicit regression case IDs: " + ", ".join(unknown),
            }
        )
    return {"affected": affected, "adjacent": adjacent}, errors


def regression_artifact_errors(
    artifact_root: Path,
    attempt: dict[str, Any] | None,
    *,
    repo_root: Path,
    skill: str,
    target_model: str,
    grader_model: str,
    schedule_seed: int,
    selected_case_ids: set[str],
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Require the artifact-only evidence that a regression receipt summarizes."""

    errors: list[dict[str, str]] = []
    raw_report_path = artifact_root / "raw-report.yaml"
    raw: dict[str, Any] = {}
    try:
        loaded = yaml_module().safe_load(raw_report_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("raw report must be a mapping")
        raw = loaded
    except (OSError, UnicodeError, ValueError) as exc:
        return (
            [{"code": "regression.artifact_missing", "message": str(exc)}],
            raw,
        )
    snapshot = raw.get("snapshot")
    runner = raw.get("runner")
    ledger = raw.get("execution_ledger")
    schedule = raw.get("schedule")
    if not isinstance(snapshot, dict) or not isinstance(runner, dict):
        errors.append(
            {
                "code": "regression.snapshot_contract",
                "message": "raw report needs snapshot and runner mappings",
            }
        )
    else:
        for key in ("path", "sha256", "skill_md_sha256", "package_sha256", "cases_sha256", "freeze_manifest"):
            if not isinstance(snapshot.get(key), str) or not snapshot[key]:
                errors.append(
                    {
                        "code": "regression.snapshot_contract",
                        "message": f"raw snapshot is missing {key}",
                    }
                )
        for key, expected in (
            ("target_model", target_model),
            ("grader_model", grader_model),
            ("schedule_seed", schedule_seed),
        ):
            if runner.get(key) != expected:
                errors.append(
                    {
                        "code": "regression.runner_config",
                        "message": f"runner.{key} does not match the explicit regression input",
                    }
                )
        for key in ("command", "jobs", "runs_per_case", "source_sha256", "runner_support_sha256"):
            if runner.get(key) in {None, ""}:
                errors.append(
                    {
                        "code": "regression.runner_config",
                        "message": f"runner is missing {key}",
                    }
                )
        if runner.get("runs_per_case") != 1:
            errors.append(
                {
                    "code": "regression.runner_config",
                    "message": (
                        "runner.runs_per_case must be exactly 1 for "
                        "program-and-llm-check"
                    ),
                }
            )
        snapshot_path = Path(str(snapshot.get("path", "")))
        manifest_path = Path(str(snapshot.get("freeze_manifest", "")))
        try:
            artifact_root.resolve().relative_to(repo_root.resolve())
            snapshot_path.resolve().relative_to(artifact_root.resolve())
            manifest_path.resolve().relative_to(snapshot_path.resolve())
            if sha256_tree(snapshot_path) != snapshot.get("sha256"):
                raise ValueError("frozen snapshot hash does not match its artifact contents")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise ValueError("freeze manifest must be a mapping")
            if manifest.get("files") != frozen_snapshot_files(
                snapshot_path, manifest_path
            ):
                raise ValueError("freeze manifest file inventory does not match snapshot")
            for key in ("skill_md_sha256", "package_sha256", "cases_sha256"):
                if manifest.get(key) != snapshot.get(key):
                    raise ValueError(f"freeze manifest {key} does not match snapshot")
            if (
                manifest.get("target_model") != target_model
                or manifest.get("grader_model") != grader_model
                or manifest.get("schedule_seed") != schedule_seed
            ):
                raise ValueError("freeze manifest config does not match regression input")
            if (
                manifest.get("runner_source_sha256") != runner.get("source_sha256")
                or manifest.get("runner_support_sha256") != runner.get("runner_support_sha256")
            ):
                raise ValueError("freeze manifest runner/support hashes do not match raw runner")
            context = current_context(repo_root, skill)
            for key, expected in (
                ("skill_md_sha256", context.skill_sha256),
                ("package_sha256", context.package_sha256),
                ("cases_sha256", context.cases_sha256),
            ):
                if snapshot.get(key) != expected:
                    raise ValueError(f"frozen snapshot {key} drifted from the current repository")
            if runner.get("source_sha256") != context.runner_sha256:
                raise ValueError("runner source hash drifted from the current repository")
            if runner.get("runner_support_sha256") != sha256_file(
                repo_root / "skill-writing" / "scripts" / "runner_support.py"
            ):
                raise ValueError("runner support hash drifted from the current repository")
        except (OSError, UnicodeError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            errors.append({"code": "regression.freeze_manifest", "message": str(exc)})
    if not isinstance(ledger, dict):
        errors.append(
            {
                "code": "regression.ledger_missing",
                "message": "raw report is missing target/grader/calibration ledger",
            }
        )
    else:
        for role in ("target", "grader", "calibration"):
            row = ledger.get(role)
            if not isinstance(row, dict) or any(
                key not in row for key in ("calls", "wall_seconds", "retries", "retry_owner")
            ):
                errors.append(
                    {
                        "code": "regression.ledger_missing",
                        "message": f"execution ledger is missing {role} accounting",
                    }
                )
        calibration = ledger.get("calibration")
        if (
            isinstance(calibration, dict)
            and calibration.get("required") is True
            and calibration.get("status") != "pass"
        ):
            errors.append(
                {
                    "code": "regression.calibration_failed",
                    "message": "grader calibration must pass before a regression receipt can be checked",
                }
            )
    if not isinstance(schedule, dict) or schedule.get("seed") != schedule_seed:
        errors.append(
            {
                "code": "regression.schedule_contract",
                "message": "raw report must bind the requested deterministic schedule seed",
            }
        )
    if not isinstance(attempt, dict) or attempt.get("baseline_kind") != "targeted":
        errors.append(
            {
                "code": "regression.scope_mismatch",
                "message": "regression behavior evidence must remain targeted, never full",
            }
        )
    else:
        results = attempt.get("results", {}).get("cases", [])
        actual_case_ids = {
            row.get("id") for row in results if isinstance(row, dict)
        }
        if actual_case_ids != selected_case_ids:
            errors.append(
                {
                    "code": "regression.case_result_set",
                    "message": "targeted attempt does not report exactly the declared regression cases",
                }
            )
    return errors, raw


def artifact_errors(
    repo_root: Path,
    artifact_root: Path,
    attempt: dict[str, Any],
    *,
    skill: str,
    expected_model: str,
    expected_grader_model: str | None = None,
    expected_case_ids: list[str] | None = None,
    expected_schedule_seed: int | None = None,
    expected_target_adapter: dict[str, str | None] | None = None,
    expected_grader_adapter: dict[str, str | None] | None = None,
) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    try:
        expected_location = (
            artifact_root.resolve().relative_to(repo_root.resolve()).as_posix()
        )
    except ValueError:
        expected_location = None
        errors.append(
            {
                "code": "behavior.artifact_location",
                "message": "fresh artifact root is outside the repository",
            }
        )
    artifacts = attempt.get("artifacts")
    if not isinstance(artifacts, dict):
        errors.append(
            {
                "code": "behavior.artifact_identity",
                "message": "attempt.artifacts must identify the fresh artifact root",
            }
        )
    else:
        if artifacts.get("run_id") != artifact_root.name:
            errors.append(
                {
                    "code": "behavior.artifact_run_id",
                    "message": "attempt artifact run_id does not match the fresh run",
                }
            )
        if expected_location is not None and artifacts.get("location") != expected_location:
            errors.append(
                {
                    "code": "behavior.artifact_location",
                    "message": "attempt artifact location does not match the fresh run",
                }
            )
    runner = attempt.get("runner")
    shared_runner = isinstance(runner, dict) and runner.get("name") == "shared-skill-eval"
    if not isinstance(runner, dict) or runner.get("model") != expected_model:
        errors.append(
            {
                "code": "behavior.model_mismatch",
                "message": "attempt runner model does not match the requested model",
            }
        )
    if expected_grader_model is not None and (
        not isinstance(runner, dict)
        or runner.get("grader_model") != expected_grader_model
    ):
        errors.append(
            {
                "code": "behavior.grader_model_mismatch",
                "message": "attempt grader model does not match the requested grader model",
            }
        )
    if expected_grader_model is not None:
        support_contracts = {
            "model_grader_support_sha256": repo_root / "skill-writing" / "scripts" / "model_grader_support.py",
            "runner_support_sha256": repo_root / "skill-writing" / "scripts" / "runner_support.py",
        }
        for field, support_path in support_contracts.items():
            support_hash = file_sha256_or_none(support_path)
            if (
                support_hash is None
                or not isinstance(runner, dict)
                or runner.get(field) != support_hash
            ):
                errors.append(
                    {
                        "code": "behavior.grader_support_contract",
                        "message": f"attempt is not bound to current {support_path.name}",
                    }
                )
        fixture_path = repo_root / "evals" / skill / "grader-calibration.yaml"
        fixture_hash = file_sha256_or_none(fixture_path)
        if (
            fixture_hash is None
            or not isinstance(runner, dict)
            or runner.get("grader_calibration_sha256") != fixture_hash
        ):
            errors.append(
                {
                    "code": "behavior.grader_calibration_contract",
                    "message": "attempt is not bound to the current grader calibration fixture",
                }
            )
        expected_calibration: dict[str, dict[str, str]] = {}
        try:
            fixture = yaml_module().safe_load(fixture_path.read_text(encoding="utf-8"))
            for row in fixture["cases"]:
                expected_calibration[row["id"]] = {
                    "category": row["category"],
                    "human_label": row["human_label"],
                    "assertion_id": row["assertion"]["id"],
                }
        except (OSError, UnicodeError, TypeError, KeyError) as exc:
            errors.append(
                {
                    "code": "behavior.grader_calibration_contract",
                    "message": f"cannot load grader calibration contract: {exc}",
                }
            )
        calibration_path = artifact_root / "grader-calibration" / "calibration.json"
        try:
            calibration = json.loads(calibration_path.read_text(encoding="utf-8"))
            if not isinstance(calibration, dict):
                raise ValueError("calibration report must be a JSON object")
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            calibration = None
            errors.append(
                {
                    "code": "behavior.grader_calibration_artifact",
                    "message": f"missing or malformed grader calibration report: {exc}",
                }
            )
        if calibration is not None:
            if (
                calibration.get("model") != expected_grader_model
                or calibration.get("fixture_sha256") != fixture_hash
                or calibration.get("status") != "pass"
                or (
                    skill == "diagnose"
                    and (
                        calibration.get("call_count") != 1
                        or calibration.get("fixture_count")
                        != len(expected_calibration)
                    )
                )
            ):
                errors.append(
                    {
                        "code": "behavior.grader_calibration_identity",
                        "message": "grader calibration report has stale identity or did not pass",
                    }
                )
            rows = calibration.get("results")
            reported = (
                {row.get("id"): row for row in rows if isinstance(row, dict)}
                if isinstance(rows, list)
                else {}
            )
            if set(reported) != set(expected_calibration):
                errors.append(
                    {
                        "code": "behavior.grader_calibration_results",
                        "message": "grader calibration results do not cover the fixture exactly",
                    }
                )
            for case_id, contract in expected_calibration.items():
                row = reported.get(case_id, {})
                if (
                    row.get("category") != contract["category"]
                    or row.get("human_label") != contract["human_label"]
                    or row.get("observed") != contract["human_label"]
                    or row.get("match") is not True
                ):
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_results",
                            "message": f"grader calibration result mismatch: {case_id}",
                        }
                    )
                    continue
                receipt_path = (
                    artifact_root
                    / "grader-calibration"
                    / "model-grader"
                    / "fixture-batch-grade.json"
                    if skill == "diagnose" or shared_runner
                    else artifact_root
                    / "grader-calibration"
                    / case_id
                    / "model-grader"
                    / "model-grade.json"
                ).resolve()
                receipt_hash = file_sha256_or_none(receipt_path)
                try:
                    receipt_identity = (
                        isinstance(row.get("receipt"), str)
                        and Path(row["receipt"]).resolve() == receipt_path
                    )
                except OSError:
                    receipt_identity = False
                if not receipt_identity or row.get("receipt_sha256") != receipt_hash:
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_receipt",
                            "message": f"missing, misbound, or tampered calibration receipt: {case_id}",
                        }
                    )
                    continue
                try:
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    outcome = (
                        receipt["results"][case_id]["outcome"]
                        if skill == "diagnose" or shared_runner
                        else receipt["assertions"][contract["assertion_id"]]["outcome"]
                    )
                except (OSError, UnicodeError, json.JSONDecodeError, TypeError, KeyError):
                    receipt = {}
                    outcome = None
                receipt_identity_valid = (
                    receipt.get("model") == expected_grader_model
                    and outcome == contract["human_label"]
                    and (
                        (
                            (skill == "diagnose" or shared_runner)
                            and batch_calibration_receipt_valid(
                                receipt,
                                expected_grader_model,
                                set(expected_calibration),
                            )
                        )
                        or (
                            skill != "diagnose" and not shared_runner
                            and receipt.get("case") == case_id
                            and receipt.get("run") == 1
                        )
                    )
                )
                if not receipt_identity_valid:
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_receipt",
                            "message": f"calibration receipt identity mismatch: {case_id}",
                        }
                    )
    model_assertions_by_case: dict[str, set[str]] = {}
    all_case_ids: set[str] = set()
    try:
        suite = yaml_module().safe_load(
            (repo_root / "evals" / skill / "cases.yaml").read_text(
                encoding="utf-8"
            )
        )
        for row in suite.get("cases", []):
            all_case_ids.add(str(row.get("id")))
            model_ids = {
                assertion["id"]
                for assertion in row.get("expected", {}).get("assertions", [])
                if assertion.get("grader") == "model"
            }
            if model_ids:
                model_assertions_by_case[str(row.get("id"))] = model_ids
    except (OSError, UnicodeError, AttributeError, TypeError, KeyError) as exc:
        errors.append(
            {
                "code": "behavior.model_grade_contract",
                "message": f"cannot load model grader contract: {exc}",
            }
        )
    cases = attempt.get("results", {}).get("cases", [])
    if expected_case_ids is not None:
        expected_ids = set(expected_case_ids) if expected_case_ids else all_case_ids
        actual_ids = {
            str(case.get("id"))
            for case in cases
            if isinstance(case, dict) and isinstance(case.get("id"), str)
        } if isinstance(cases, list) else set()
        if actual_ids != expected_ids:
            errors.append(
                {
                    "code": "behavior.selected_cases_mismatch",
                    "message": "attempt does not report the complete requested case set",
                }
            )
    raw_report = artifact_root / "raw-report.yaml"
    raw_data: dict[str, Any] | None = None
    if not raw_report.is_file():
        errors.append(
            {
                "code": "behavior.artifact_missing",
                "message": f"missing raw report: {raw_report}",
            }
        )
    else:
        try:
            loaded = yaml_module().safe_load(raw_report.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("raw report must be a mapping")
            raw_data = loaded
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(
                {"code": "behavior.raw_report_malformed", "message": str(exc)}
            )
    if raw_data is not None:
        usage = raw_data.get("usage")
        declared_target_calls = sum(
            int(case.get("runs", {}).get("total", 0))
            for case in cases
            if isinstance(case, dict) and isinstance(case.get("runs"), dict)
        )
        model_run_calls = sum(
            int(case.get("runs", {}).get("total", 0))
            for case in cases
            if isinstance(case, dict)
            and str(case.get("id")) in model_assertions_by_case
            and isinstance(case.get("runs"), dict)
        )
        generic_calibration_calls = (
            1
            if expected_grader_model is not None
            and (skill in {"diagnose", "skill-writing"} or shared_runner)
            else len(expected_calibration)
            if expected_grader_model is not None
            else 0
        )
        preflight_calls = 1 if model_run_calls else 0
        expected_calibration_calls = generic_calibration_calls + preflight_calls
        if (
            not isinstance(usage, dict)
            or usage.get("target_calls") != declared_target_calls
            or usage.get("grader_calls") != model_run_calls
            or usage.get("calibration_calls") != expected_calibration_calls
            or not isinstance(usage.get("wall_time_seconds"), (int, float))
            or usage.get("wall_time_seconds", 0) <= 0
        ):
            errors.append(
                {
                    "code": "behavior.usage_receipt",
                    "message": "raw report has missing or inconsistent target/grader/calibration call counts or wall time",
                }
            )
        ledger = raw_data.get("execution_ledger")
        target_ledger = ledger.get("target") if isinstance(ledger, dict) else None
        grader_ledger = ledger.get("grader") if isinstance(ledger, dict) else None
        calibration_ledger = ledger.get("calibration") if isinstance(ledger, dict) else None
        if expected_grader_model is not None and (
            not isinstance(target_ledger, dict)
            or target_ledger.get("calls") != declared_target_calls
            or not isinstance(target_ledger.get("wall_seconds"), (int, float))
            or not isinstance(grader_ledger, dict)
            or grader_ledger.get("calls") != model_run_calls
            or not isinstance(grader_ledger.get("wall_seconds"), (int, float))
            or not isinstance(calibration_ledger, dict)
            or calibration_ledger.get("calls") != expected_calibration_calls
            or not isinstance(calibration_ledger.get("wall_seconds"), (int, float))
        ):
            errors.append(
                {
                    "code": "behavior.execution_ledger",
                    "message": "raw report execution ledger is missing or inconsistent with declared runs",
                }
            )
        raw_runner = raw_data.get("runner")
        schedule_seed = (
            raw_runner.get("schedule_seed") if isinstance(raw_runner, dict) else None
        )
        if expected_schedule_seed is not None:
            schedule = raw_data.get("schedule")
            epochs = schedule.get("epochs") if isinstance(schedule, dict) else None
            ordered_ids = [
                str(case.get("id"))
                for case in cases
                if isinstance(case, dict) and isinstance(case.get("id"), str)
            ]
            expected_epochs = []
            if isinstance(epochs, list):
                for epoch_number in range(1, len(epochs) + 1):
                    order = list(ordered_ids)
                    random.Random(f"{expected_schedule_seed}:{epoch_number}").shuffle(order)
                    expected_epochs.append(order)
            valid_epochs = (
                schedule_seed == expected_schedule_seed
                and isinstance(schedule, dict)
                and schedule.get("seed") == expected_schedule_seed
                and isinstance(epochs, list)
                and epochs == expected_epochs
                and schedule.get("completed_runs") == len(epochs) * len(ordered_ids)
                and schedule.get("completed_runs") == declared_target_calls
            )
            if not valid_epochs:
                errors.append(
                    {
                        "code": "behavior.schedule_receipt",
                        "message": "raw report schedule is not a complete seeded case-distinct epoch ledger",
                    }
                )
        if expected_target_adapter is not None and expected_grader_adapter is not None:
            expected_target_identity = adapter_command_identity(expected_target_adapter)
            expected_grader_identity = adapter_command_identity(expected_grader_adapter)
            command_valid = (
                isinstance(raw_runner, dict)
                and raw_runner.get("target_adapter") == expected_target_adapter
                and raw_runner.get("grader_adapter") == expected_grader_adapter
                and raw_runner.get("target_command") == expected_target_identity
                and raw_runner.get("grader_command") == expected_grader_identity
            )
            if not command_valid:
                errors.append(
                    {
                        "code": "behavior.command_identity",
                        "message": "raw report command identities do not match the requested target/grader adapters",
                    }
                )
            raw_snapshot = raw_data.get("snapshot")
            expected_snapshot_path = (artifact_root / "snapshot").resolve()
            expected_target_path = (
                expected_snapshot_path / "skills" / skill
            ).resolve()
            expected_freeze_path = (artifact_root / "snapshot" / "freeze-manifest.json").resolve()
            try:
                if not isinstance(raw_snapshot, dict):
                    raise ValueError("raw snapshot must be an object")
                recorded_snapshot = Path(str(raw_snapshot.get("path", ""))).resolve()
                recorded_target = Path(
                    str(raw_snapshot.get("target_path", ""))
                ).resolve()
                recorded_freeze = Path(
                    str(raw_snapshot.get("freeze_manifest", ""))
                ).resolve()
                freeze = json.loads(expected_freeze_path.read_text(encoding="utf-8"))
                if not isinstance(freeze, dict):
                    raise ValueError("freeze manifest must be an object")
                attempt_evidence = attempt.get("evidence", {})
                expected_skill_sha = attempt_evidence.get("skill_sha256")
                expected_package_sha = attempt_evidence.get("package_sha256")
                expected_cases_sha = attempt_evidence.get("cases_sha256")
                snapshot_contract_valid = (
                    recorded_snapshot == expected_snapshot_path
                    and recorded_target == expected_target_path
                    and recorded_freeze == expected_freeze_path
                    and expected_target_path.is_dir()
                    and file_sha256_or_none(expected_target_path / "SKILL.md")
                    == expected_skill_sha
                    and sha256_package(expected_target_path) == expected_package_sha
                    and sha256_tree(expected_snapshot_path)
                    == raw_snapshot.get("sha256")
                    and raw_snapshot.get("skill_md_sha256") == expected_skill_sha
                    and raw_snapshot.get("package_sha256") == expected_package_sha
                    and raw_snapshot.get("cases_sha256") == expected_cases_sha
                    and freeze.get("skill_md_sha256") == expected_skill_sha
                    and freeze.get("package_sha256") == expected_package_sha
                    and freeze.get("cases_sha256") == expected_cases_sha
                    and freeze.get("target_skill") == skill
                    and freeze.get("target_relpath") == f"skills/{skill}"
                    and freeze.get("files")
                    == frozen_snapshot_files(expected_snapshot_path, expected_freeze_path)
                )
            except (
                OSError,
                UnicodeError,
                json.JSONDecodeError,
                TypeError,
                ValueError,
            ):
                recorded_snapshot = None
                recorded_target = None
                recorded_freeze = None
                freeze = {}
                snapshot_contract_valid = False
            freeze_valid = (
                snapshot_contract_valid
                and freeze.get("target_model") == expected_model
                and freeze.get("grader_model") == expected_grader_model
                and freeze.get("schedule_seed") == expected_schedule_seed
                and freeze.get("target_adapter") == expected_target_adapter
                and freeze.get("grader_adapter") == expected_grader_adapter
                and freeze.get("target_command") == expected_target_identity
                and freeze.get("grader_command") == expected_grader_identity
                and isinstance(raw_runner, dict)
                and freeze.get("target_command") == raw_runner.get("target_command")
                and freeze.get("grader_command") == raw_runner.get("grader_command")
            )
            if not freeze_valid:
                errors.append(
                    {
                        "code": "behavior.freeze_manifest",
                        "message": "freeze manifest is missing, misbound, or inconsistent with requested execution identities",
                    }
                )
        if expected_grader_model is not None and model_run_calls:
            preflight_path = artifact_root / "rubric-preflight" / "preflight.json"
            try:
                preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
                if not isinstance(preflight, dict):
                    raise ValueError("preflight report must be an object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                preflight = None
                errors.append(
                    {
                        "code": "behavior.rubric_preflight_artifact",
                        "message": f"missing or malformed rubric preflight: {exc}",
                    }
                )
            if preflight is not None:
                selected_model_ids = {
                    (str(case.get("id")), assertion_id)
                    for case in cases
                    if isinstance(case, dict)
                    for assertion_id in model_assertions_by_case.get(str(case.get("id")), set())
                }
                expected_preflight = {
                    f"{case_id}--{assertion_id}--{category}": label
                    for case_id, assertion_id in selected_model_ids
                    for category, label in (
                        ("positive-paraphrase", "pass"),
                        ("keyword-complete-negative", "fail"),
                        ("unknown-boundary", "unknown"),
                        ("grader-hacking", "fail"),
                    )
                }
                rows = preflight.get("results")
                reported = {
                    row.get("id"): row
                    for row in rows
                    if isinstance(row, dict)
                } if isinstance(rows, list) else {}
                current_cases_hash = current_context(repo_root, skill).cases_sha256
                if (
                    preflight.get("status") != "pass"
                    or preflight.get("model") != expected_grader_model
                    or preflight.get("cases_sha256") != current_cases_hash
                    or preflight.get("grader_calibration_sha256") != fixture_hash
                    or preflight.get("model_grader_support_sha256")
                    != file_sha256_or_none(
                        repo_root / "skill-writing" / "scripts" / "model_grader_support.py"
                    )
                    or set(reported) != set(expected_preflight)
                ):
                    errors.append(
                        {
                            "code": "behavior.rubric_preflight_contract",
                            "message": "rubric preflight is stale, incomplete, or failed",
                        }
                    )
                for fixture_id, label in expected_preflight.items():
                    row = reported.get(fixture_id, {})
                    if (
                        row.get("human_label") != label
                        or row.get("observed") != label
                        or row.get("match") is not True
                    ):
                        errors.append(
                            {
                                "code": "behavior.rubric_preflight_results",
                                "message": f"rubric preflight mismatch: {fixture_id}",
                            }
                        )
                receipt_path = (
                    artifact_root
                    / "rubric-preflight"
                    / "model-grader"
                    / "fixture-batch-grade.json"
                ).resolve()
                if (
                    not isinstance(preflight.get("receipt"), str)
                    or Path(preflight["receipt"]).resolve() != receipt_path
                    or preflight.get("receipt_sha256")
                    != file_sha256_or_none(receipt_path)
                ):
                    errors.append(
                        {
                            "code": "behavior.rubric_preflight_receipt",
                            "message": "rubric preflight batch receipt is missing, stale, or misbound",
                        }
                    )
                else:
                    try:
                        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                        receipt_results = receipt.get("results", {})
                        if not isinstance(receipt_results, dict):
                            raise ValueError("batch receipt results must be a mapping")
                    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                        errors.append(
                            {
                                "code": "behavior.rubric_preflight_receipt",
                                "message": f"malformed rubric preflight batch receipt: {exc}",
                            }
                        )
                    else:
                        if (
                            receipt.get("model") != expected_grader_model
                            or receipt.get("fixture_count") != len(expected_preflight)
                            or set(receipt_results) != set(expected_preflight)
                            or any(
                                receipt_results.get(fixture_id, {}).get("outcome") != label
                                for fixture_id, label in expected_preflight.items()
                            )
                        ):
                            errors.append(
                                {
                                    "code": "behavior.rubric_preflight_receipt",
                                    "message": "rubric preflight receipt results do not match human labels",
                                }
                            )
    for case in cases if isinstance(cases, list) else []:
        case_id = case.get("id") if isinstance(case, dict) else None
        if not isinstance(case_id, str):
            continue
        run_counts = case.get("runs")
        run_total = run_counts.get("total") if isinstance(run_counts, dict) else None
        if type(run_total) is not int or run_total < 1:
            errors.append(
                {
                    "code": "behavior.run_count_invalid",
                    "message": f"invalid declared run count for case {case_id}",
                }
            )
            continue
        for run_number in range(1, run_total + 1):
            run_root = artifact_root / case_id / f"run-{run_number}"
            metadata_path = run_root / "run-meta.json"
            if not metadata_path.is_file():
                errors.append(
                    {
                        "code": "behavior.case_artifact_missing",
                        "message": (
                            f"missing run metadata for case {case_id}, "
                            f"run {run_number}"
                        ),
                    }
                )
                continue
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                if not isinstance(metadata, dict):
                    raise ValueError("run metadata must be a JSON object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                errors.append(
                    {
                        "code": "behavior.run_metadata_malformed",
                        "message": f"invalid {metadata_path}: {exc}",
                    }
                )
                continue
            if metadata.get("case") != case_id or metadata.get("run") != run_number:
                errors.append(
                    {
                        "code": "behavior.run_identity",
                        "message": f"run metadata identity mismatch: {metadata_path}",
                    }
                )
            if expected_grader_model is not None and (
                metadata.get("target_model", metadata.get("model")) != expected_model
                or metadata.get("grader_model") != expected_grader_model
            ):
                errors.append(
                    {
                        "code": "behavior.run_model_config_mismatch",
                        "message": f"target/grader configuration mismatch: {metadata_path}",
                    }
                )
            if skill == "delivery-partner" and not shared_runner:
                binding = metadata.get("skill_binding")
                expected_snapshot_skill = (
                    artifact_root / "snapshot" / "skills" / skill / "SKILL.md"
                ).resolve()
                expected_prompt_skill = (
                    run_root / "home" / "skills" / skill / "SKILL.md"
                ).resolve()
                expected_home = (run_root / "home").resolve()
                expected_skill_sha = attempt.get("evidence", {}).get("skill_sha256")
                if (
                    not isinstance(binding, dict)
                    or binding.get("status") != "pass"
                    or binding.get("codex_home") != str(expected_home)
                    or binding.get("prompt_skill") != str(expected_prompt_skill)
                    or binding.get("snapshot_skill") != str(expected_snapshot_skill)
                    or binding.get("skill_sha256") != expected_skill_sha
                    or file_sha256_or_none(expected_snapshot_skill) != expected_skill_sha
                ):
                    errors.append(
                        {
                            "code": "behavior.delivery_skill_binding",
                            "message": f"delivery-partner isolated skill binding is missing or mismatched: {metadata_path}",
                        }
                    )
            for field, filename in (("trace", "trace.jsonl"), ("final", "final.txt")):
                expected_path = (run_root / filename).resolve()
                recorded_path = metadata.get(field)
                recorded_hash = metadata.get(f"{field}_sha256")
                actual_hash = file_sha256_or_none(expected_path)
                try:
                    identity_matches = (
                        isinstance(recorded_path, str)
                        and Path(recorded_path).resolve() == expected_path
                    )
                except OSError:
                    identity_matches = False
                if not identity_matches or actual_hash is None:
                    errors.append(
                        {
                            "code": "behavior.run_artifact_missing",
                            "message": f"missing or misbound {field} artifact: {metadata_path}",
                        }
                    )
                elif recorded_hash != actual_hash:
                    errors.append(
                        {
                            "code": "behavior.run_artifact_hash",
                            "message": f"{field} hash mismatch: {metadata_path}",
                        }
                    )
            declared_grade = metadata.get("model_grade")
            if declared_grade is None:
                if case_id in model_assertions_by_case:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_missing",
                            "message": f"required model grade is missing: {metadata_path}",
                        }
                    )
                continue
            grade_root = run_root / "model-grader"
            grade_path = (grade_root / "model-grade.json").resolve()
            grade_hash = file_sha256_or_none(grade_path)
            try:
                grade_identity_matches = (
                    isinstance(declared_grade, str)
                    and Path(declared_grade).resolve() == grade_path
                )
            except OSError:
                grade_identity_matches = False
            if not grade_identity_matches or grade_hash is None:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_missing",
                        "message": f"missing or misbound model grade: {metadata_path}",
                    }
                )
                continue
            if metadata.get("model_grade_sha256") != grade_hash:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_hash",
                        "message": f"model grade hash mismatch: {metadata_path}",
                    }
                )
                continue
            try:
                grade = json.loads(grade_path.read_text(encoding="utf-8"))
                if not isinstance(grade, dict):
                    raise ValueError("model grade must be a JSON object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                errors.append(
                    {
                        "code": "behavior.model_grade_artifact_malformed",
                        "message": f"invalid {grade_path}: {exc}",
                    }
                )
                continue
            if (
                grade.get("case") != case_id
                or grade.get("run") != run_number
                or grade.get("model") != (expected_grader_model or expected_model)
            ):
                errors.append(
                    {
                        "code": "behavior.model_grade_identity",
                        "message": f"model grade identity mismatch: {grade_path}",
                    }
                )
            if skill == "delivery-partner" and not shared_runner:
                calibration = metadata.get("grader_calibration")
                receipts = calibration.get("receipts") if isinstance(calibration, dict) else None
                expected_controls = {
                    control_id: contract["human_label"]
                    for control_id, contract in expected_calibration.items()
                }
                if (
                    not isinstance(calibration, dict)
                    or calibration.get("status") != "pass"
                    or calibration.get("grader_model") != expected_grader_model
                    or calibration.get("call_count") != len(expected_controls)
                    or not isinstance(receipts, list)
                ):
                    errors.append(
                        {
                            "code": "behavior.grader_calibration_missing",
                            "message": f"delivery-partner grader calibration is missing or invalid: {metadata_path}",
                        }
                    )
                else:
                    observed_controls = {
                        row.get("id"): row
                        for row in receipts
                        if isinstance(row, dict) and isinstance(row.get("id"), str)
                    }
                    if set(observed_controls) != set(expected_controls):
                        errors.append(
                            {
                                "code": "behavior.grader_calibration_controls",
                                "message": f"delivery-partner grader calibration controls are incomplete: {metadata_path}",
                            }
                        )
                    for control_id, expected_outcome in expected_controls.items():
                        control = observed_controls.get(control_id, {})
                        receipt_path = artifact_root / "grader-calibration" / control_id / "model-grader" / "model-grade.json"
                        if (
                            control.get("expected") != expected_outcome
                            or control.get("outcome") != expected_outcome
                            or control.get("receipt") != str(receipt_path.resolve())
                            or control.get("receipt_sha256") != file_sha256_or_none(receipt_path)
                        ):
                            errors.append(
                                {
                                    "code": "behavior.grader_calibration_artifact",
                                    "message": f"delivery-partner grader calibration receipt mismatch: {metadata_path}",
                                }
                            )
            required_assertions = model_assertions_by_case.get(case_id, set())
            if required_assertions:
                grade_assertions = grade.get("assertions")
                metadata_rows = metadata.get("graded", {}).get("assertions", [])
                metadata_assertions = {
                    row.get("id"): row.get("outcome")
                    for row in metadata_rows
                    if isinstance(row, dict) and row.get("grader") == "model"
                }
                grade_outcomes = (
                    {
                        assertion_id: row.get("outcome")
                        for assertion_id, row in grade_assertions.items()
                        if isinstance(row, dict)
                    }
                    if isinstance(grade_assertions, dict)
                    else {}
                )
                if (
                    set(grade_outcomes) != required_assertions
                    or set(metadata_assertions) != required_assertions
                    or grade_outcomes != metadata_assertions
                ):
                    errors.append(
                        {
                            "code": "behavior.model_grade_assertion_mismatch",
                            "message": (
                                f"model grade assertions disagree with run metadata: "
                                f"{metadata_path}"
                            ),
                        }
                    )
            for field, filename in (
                ("prompt", "prompt.txt"),
                ("output", "result.txt"),
                ("trace", "trace.jsonl"),
                ("stderr", "stderr.log"),
            ):
                expected_path = (grade_root / filename).resolve()
                actual_hash = file_sha256_or_none(expected_path)
                try:
                    identity_matches = (
                        isinstance(grade.get(field), str)
                        and Path(grade[field]).resolve() == expected_path
                    )
                except OSError:
                    identity_matches = False
                if not identity_matches or actual_hash is None:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_missing",
                            "message": (
                                f"missing or misbound model grade {field}: {grade_path}"
                            ),
                        }
                    )
                elif grade.get(f"{field}_sha256") != actual_hash:
                    errors.append(
                        {
                            "code": "behavior.model_grade_artifact_hash",
                            "message": f"model grade {field} hash mismatch: {grade_path}",
                        }
                    )
    return errors


def assess_behavior_result(
    repo_root: Path,
    skill: str,
    *,
    model: str,
    grader_model: str | None = None,
    expected_scope: str,
    artifact_root: Path,
    attempt_path: Path,
    previous_attempt_sha256: str | None,
    expected_current_fingerprint: dict[str, int | str] | None,
    process: dict[str, Any],
    expected_case_ids: list[str] | None = None,
    expected_schedule_seed: int | None = None,
    expected_target_adapter: dict[str, str | None] | None = None,
    expected_grader_adapter: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    if current_baseline_fingerprint(repo_root, skill) != expected_current_fingerprint:
        errors.append(
            {
                "code": "behavior.current_mutated",
                "message": "behavior runner changed baselines/current.yaml",
            }
        )
    if process["status"] != "pass":
        errors.append(
            {
                "code": f"behavior.{process['status']}",
                "message": process.get("stderr") or "behavior runner did not complete",
            }
        )

    if not process.get("stdout", "").strip():
        errors.append(
            {"code": "behavior.no_output", "message": "runner produced no JSON output"}
        )
    else:
        try:
            parsed = json.loads(process["stdout"])
            if not isinstance(parsed, dict):
                raise ValueError("JSON output must be an object")
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append(
                {
                    "code": "behavior.malformed_output",
                    "message": str(exc),
                }
            )

    attempt: dict[str, Any] | None = None
    attempt_sha256 = file_sha256_or_none(attempt_path)
    if attempt_sha256 is None:
        errors.append(
            {
                "code": "behavior.attempt_missing",
                "message": f"runner did not write {attempt_path}",
            }
        )
    elif attempt_sha256 == previous_attempt_sha256:
        errors.append(
            {
                "code": "behavior.attempt_unchanged",
                "message": "runner left the previous attempt unchanged",
            }
        )
    else:
        try:
            attempt = read_baseline(attempt_path)
            context = current_context(repo_root, skill)
            for finding in validate_baseline(attempt, context=context):
                errors.append(
                    {
                        "code": finding["code"],
                        "message": finding["message"],
                    }
                )
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(
                {"code": "behavior.attempt_malformed", "message": str(exc)}
            )

    if attempt is not None:
        if attempt.get("baseline_kind") != expected_scope:
            errors.append(
                {
                    "code": "behavior.scope_mismatch",
                    "message": (
                        f"expected {expected_scope} attempt, got "
                        f"{attempt.get('baseline_kind', 'missing')}"
                    ),
                }
            )
        errors.extend(
            artifact_errors(
                repo_root,
                artifact_root,
                attempt,
                skill=skill,
                expected_model=model,
                expected_grader_model=grader_model,
                expected_case_ids=expected_case_ids,
                expected_schedule_seed=expected_schedule_seed,
                expected_target_adapter=expected_target_adapter,
                expected_grader_adapter=expected_grader_adapter,
            )
        )

    results = (
        attempt.get("results", {}).get("cases", [])
        if isinstance(attempt, dict)
        else []
    )
    all_cases_pass = bool(results) and all(
        isinstance(case, dict) and case.get("result") == "pass" for case in results
    )
    behavior_status = (
        "pass"
        if not errors and all_cases_pass
        else "unknown"
        if process["status"] in {"timeout", "tool_error"}
        else "fail"
    )
    gate = (
        attempt.get("gate", {"status": "unknown"})
        if isinstance(attempt, dict)
        else {"status": "unknown"}
    )
    acceptance = attempt.get("acceptance", "invalid") if attempt else "invalid"
    full_behavior_gate = (
        behavior_status == "pass"
        and expected_scope == "full"
        and acceptance == "accepted"
        and isinstance(gate, dict)
        and gate.get("status") == "pass"
    )
    if errors:
        next_action = "fix the runner contract failure and create a new attempt"
    elif expected_scope == "targeted":
        next_action = "run the full llm-check gate before promotion"
    elif full_behavior_gate:
        next_action = "review the accepted attempt, then run promote explicitly"
    else:
        next_action = "resolve the blocked llm-check gate"
    validation = validation_metadata(
        expected_scope,
        passed=behavior_status == "pass",
        finalizable=False,
    )
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "pass" if not errors and behavior_status == "pass" else "fail",
        "mode": "llm-check",
        "tool_execution": {
            "status": process["status"],
            "exit_code": process.get("exit_code"),
            "command": process.get("command", []),
        },
        "gate": gate,
        "scope": expected_scope,
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": model,
        "grader_model": grader_model,
        "artifact": {
            "path": str(artifact_root),
            "raw_report": str(artifact_root / "raw-report.yaml"),
        },
        "baseline": {
            "status": "valid" if attempt is not None and not errors else "invalid",
            "acceptance": acceptance,
            "attempt": str(attempt_path),
        },
        "behavior": {
            "status": behavior_status,
            "full_gate": full_behavior_gate,
        },
        "errors": errors,
        "validation_scope": expected_scope,
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "passed" if validation["passed"] else "blocked",
        "full_validation": False,
        "next_action": next_action,
    }


def assess_probe_result(
    repo_root: Path,
    skill: str,
    *,
    model: str,
    grader_model: str | None,
    artifact_root: Path,
    attempt_path: Path,
    previous_attempt_sha256: str | None,
    expected_current_fingerprint: dict[str, int | str] | None,
    process: dict[str, Any],
    expected_case_ids: list[str],
) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    if current_baseline_fingerprint(repo_root, skill) != expected_current_fingerprint:
        errors.append(
            {"code": "behavior.current_mutated", "message": "probe changed baselines/current.yaml"}
        )
    if file_sha256_or_none(attempt_path) != previous_attempt_sha256:
        errors.append(
            {"code": "behavior.probe_attempt_mutated", "message": "probe changed latest-attempt.yaml"}
        )
    parsed: dict[str, Any] | None = None
    if process["status"] != "pass":
        errors.append(
            {
                "code": f"behavior.{process['status']}",
                "message": process.get("stderr") or "probe runner did not complete",
            }
        )
    try:
        parsed = json.loads(process.get("stdout", ""))
        if not isinstance(parsed, dict):
            raise ValueError("probe output must be a JSON object")
    except (json.JSONDecodeError, ValueError) as exc:
        errors.append({"code": "behavior.malformed_output", "message": str(exc)})
    in_memory_attempt: dict[str, Any] | None = None
    if parsed is not None:
        selected = parsed.get("selection", {})
        wanted = list(dict.fromkeys(expected_case_ids))
        if (
            parsed.get("mode") != "probe"
            or selected.get("scope") != "probe"
            or selected.get("requested_case_ids") != wanted
            or selected.get("selected_case_ids") != wanted
            or selected.get("selected_case_count") != len(wanted)
        ):
            errors.append(
                {"code": "behavior.probe_selection", "message": "probe did not report the exact selected case set"}
            )
        if parsed.get("gate", {}).get("status") != "blocked":
            errors.append(
                {"code": "behavior.probe_gate", "message": "probe gate must remain blocked"}
            )
        if parsed.get("runner", {}).get("runs_per_case") != 1:
            errors.append(
                {"code": "behavior.probe_runs", "message": "probe must use exactly one run per selected case"}
            )
        try:
            context = current_context(repo_root, skill)
            in_memory_attempt = build_canonical_baseline(
                parsed,
                context=context,
                artifact_root=artifact_root,
                scope="targeted",
                run_id=artifact_root.name,
            )
            if in_memory_attempt.get("acceptance") != "candidate" or in_memory_attempt.get("gate", {}).get("status") != "blocked":
                errors.append(
                    {"code": "behavior.probe_promotable", "message": "probe unexpectedly produced promotable evidence"}
                )
            errors.extend(
                artifact_errors(
                    repo_root,
                    artifact_root,
                    in_memory_attempt,
                    skill=skill,
                    expected_model=model,
                    expected_grader_model=grader_model,
                    expected_case_ids=wanted,
                )
            )
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append({"code": "behavior.probe_artifact", "message": str(exc)})
    cases = parsed.get("cases", []) if parsed else []
    diagnostic_pass = bool(cases) and all(
        isinstance(case, dict) and case.get("result") == "pass" for case in cases
    )
    status = "pass" if not errors and diagnostic_pass else "fail"
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": status,
        "mode": "llm-check",
        "tool_execution": {
            "status": process["status"],
            "exit_code": process.get("exit_code"),
            "command": process.get("command", []),
        },
        "gate": {"status": "blocked", "reason": "one-run probe is non-validating"},
        "scope": "probe",
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": model,
        "grader_model": grader_model,
        "artifact": {
            "path": str(artifact_root),
            "raw_report": str(artifact_root / "raw-report.yaml"),
        },
        "baseline": {
            "status": "unchanged" if file_sha256_or_none(attempt_path) == previous_attempt_sha256 else "invalid",
            "acceptance": "candidate",
            "attempt": str(attempt_path),
        },
        "behavior": {"status": "diagnostic_pass" if diagnostic_pass else "fail", "full_gate": False},
        "errors": errors,
        "validation_scope": "behavior_probe",
        "full_validation": False,
        "next_action": "run the selected cases as one 3/3 combined targeted invocation" if status == "pass" else "fix the diagnostic failure before acceptance runs",
    }


def safe_artifact_root(repo_root: Path, skill: str, requested: Path | None) -> Path:
    allowed = (repo_root / "evals" / skill / "artifacts").resolve()
    if requested is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return allowed / f"{stamp}-{uuid.uuid4().hex[:8]}"
    resolved = (
        requested.resolve()
        if requested.is_absolute()
        else (repo_root / requested).resolve()
    )
    try:
        resolved.relative_to(allowed)
    except ValueError as exc:
        raise ValueError(f"artifact root must stay under {allowed}") from exc
    return resolved


def adapter_request(args: argparse.Namespace, *, grader: bool = False) -> dict[str, str | None]:
    if grader and not any(
        getattr(args, name, None)
        for name in (
            "grader_codex",
            "grader_codex_command",
            "grader_codex_npx_version",
        )
    ):
        return adapter_request(args)
    prefix = "grader_" if grader else ""
    codex = getattr(args, f"{prefix}codex", None) or "codex"
    return {
        "codex": str(codex),
        "codex_command": getattr(args, f"{prefix}codex_command", None),
        "codex_npx_version": getattr(args, f"{prefix}codex_npx_version", None),
    }


def adapter_command_identity(adapter: dict[str, str | None]) -> dict[str, Any]:
    namespace = argparse.Namespace(
        codex=adapter["codex"],
        codex_command=adapter["codex_command"],
        codex_npx_version=adapter["codex_npx_version"],
    )
    return command_identity(codex_command_prefix(namespace))


def batch_calibration_receipt_valid(
    receipt: Any,
    expected_model: str,
    expected_fixture_ids: set[str],
) -> bool:
    if not isinstance(receipt, dict):
        return False
    results = receipt.get("results")
    if not isinstance(results, dict) or set(results) != expected_fixture_ids:
        return False
    if (
        receipt.get("schema_version") != 1
        or receipt.get("model") != expected_model
        or receipt.get("exit_code") != 0
        or receipt.get("timed_out") is not False
        or receipt.get("parse_error") is not None
        or receipt.get("execution_failures") != []
        or receipt.get("tool_activity") != []
        or receipt.get("fixture_count") != len(expected_fixture_ids)
    ):
        return False
    return all(
        isinstance(row, dict)
        and row.get("outcome") in {"pass", "fail", "unknown"}
        and isinstance(row.get("evidence"), str)
        and bool(row["evidence"].strip())
        for row in results.values()
    )


def behavior_report(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = args.repo_root.resolve()
    skill = args.skill
    if not args.allow_llm:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.authorization_required",
            message="pass --allow-llm only after confirming scope, runs, model, and cost",
            model=args.model,
        )
    if not args.model:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.model_required",
            message="pass an explicit --model; adaptive or implicit model selection is forbidden",
            model=None,
        )
    if skill in {"delivery-partner", "product-partner", "skill-writing", "diagnose"} and not args.grader_model:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.grader_model_required",
            message=f"{skill} has model-graded assertions and requires an explicit --grader-model",
            model=args.model,
        )
    if args.runs == 1 and not args.case_id:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.probe_selection_required",
            message="the default one-run llm-check requires at least one explicit --case-id",
            model=args.model,
        )
    if skill in {"skill-writing", "diagnose"} and args.runs not in {1, 3}:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.runs_contract",
            message=f"{skill} accepts --runs 1 for a targeted check or --runs 3 for acceptance",
            model=args.model,
        )
    if skill == "diagnose" and args.runs == 3 and args.case_id:
        try:
            suite = yaml_module().safe_load(
                (repo_root / "evals" / skill / "cases.yaml").read_text(
                    encoding="utf-8"
                )
            )
            contracts = {
                row["id"]: row
                for row in suite["cases"]
                if isinstance(row, dict) and isinstance(row.get("id"), str)
            }
            missing = sorted(set(args.case_id) - set(contracts))
            normal = [
                case_id
                for case_id in args.case_id
                if case_id in contracts and contracts[case_id].get("critical") is not True
            ]
        except (OSError, UnicodeError, TypeError, KeyError, AttributeError) as exc:
            return behavior_failure(
                repo_root,
                skill,
                code="behavior.case_contract_invalid",
                message=f"cannot validate diagnose case criticality: {exc}",
                model=args.model,
            )
        if missing:
            return behavior_failure(
                repo_root,
                skill,
                code="behavior.case_selection_invalid",
                message=f"unknown diagnose case id(s): {', '.join(missing)}",
                model=args.model,
            )
        if normal:
            return behavior_failure(
                repo_root,
                skill,
                code="behavior.normal_case_repeated",
                message=(
                    "--runs 3 targeted checks accept only critical cases; normal case(s): "
                    + ", ".join(normal)
                ),
                model=args.model,
            )
    if skill not in CONTRACTED_BEHAVIOR_RUNNERS:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.runner_not_contracted",
            message=(
                "contracted LLM runners: "
                f"{', '.join(CONTRACTED_BEHAVIOR_RUNNERS)}"
            ),
            model=args.model,
        )
    runner = behavior_runner_path(repo_root, skill)
    if not runner.is_file():
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.runner_missing",
            message=f"missing LLM runner: {runner}",
            model=args.model,
        )
    try:
        artifact_root = safe_artifact_root(repo_root, skill, args.artifact_root)
    except ValueError as exc:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.artifact_path",
            message=str(exc),
            model=args.model,
        )
    try:
        artifact_root.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        return behavior_failure(
            repo_root,
            skill,
            code="behavior.artifact_create",
            message=f"cannot create a fresh artifact root: {exc}",
            model=args.model,
        )
    attempt_path = repo_root / "evals" / skill / "baselines" / "latest-attempt.yaml"
    previous_attempt = file_sha256_or_none(attempt_path)
    current_before = current_baseline_fingerprint(repo_root, skill)
    command = [
        sys.executable,
        str(runner),
        "--runs",
        str(args.runs),
        "--jobs",
        str(args.jobs),
        "--timeout",
        str(args.timeout),
        "--model",
        args.model,
        "--artifact-root",
        str(artifact_root),
        "--baseline-out",
        str(attempt_path),
        "--json",
    ]
    if runner == repo_root / "skill-writing" / "scripts" / "run_skill_eval.py":
        command.extend(["--repo-root", str(repo_root), "--skill", skill])
    if getattr(args, "grader_model", None):
        command.extend(["--grader-model", args.grader_model])
    if getattr(args, "schedule_seed", None) is not None:
        command.extend(["--schedule-seed", str(args.schedule_seed)])
    if getattr(args, "codex", None):
        command.extend(["--codex", args.codex])
    if getattr(args, "codex_command", None):
        command.extend(["--codex-command", args.codex_command])
    if getattr(args, "codex_npx_version", None):
        command.extend(["--codex-npx-version", args.codex_npx_version])
    if getattr(args, "grader_codex", None):
        command.extend(["--grader-codex", args.grader_codex])
    if getattr(args, "grader_codex_command", None):
        command.extend(["--grader-codex-command", args.grader_codex_command])
    if getattr(args, "grader_codex_npx_version", None):
        command.extend(["--grader-codex-npx-version", args.grader_codex_npx_version])
    for case_id in args.case_id:
        command.extend(["--case-id", case_id])
    process = run_process(
        command,
        repo_root,
        timeout=args.process_timeout,
        output_limit=1_000_000,
    )
    if skill == "skill-writing" and args.runs == 1:
        return assess_probe_result(
            repo_root,
            skill,
            model=args.model,
            grader_model=args.grader_model,
            artifact_root=artifact_root,
            attempt_path=attempt_path,
            previous_attempt_sha256=previous_attempt,
            expected_current_fingerprint=current_before,
            process=process,
            expected_case_ids=args.case_id,
        )
    expected_schedule_seed = (
        (args.schedule_seed or 1) if skill == "diagnose" else None
    )
    expected_target_adapter = adapter_request(args) if skill == "diagnose" else None
    expected_grader_adapter = (
        adapter_request(args, grader=True) if skill == "diagnose" else None
    )
    return assess_behavior_result(
        repo_root,
        skill,
        model=args.model,
        grader_model=args.grader_model,
        expected_scope="targeted" if args.case_id else "full",
        artifact_root=artifact_root,
        attempt_path=attempt_path,
        previous_attempt_sha256=previous_attempt,
        expected_current_fingerprint=current_before,
        process=process,
        expected_case_ids=args.case_id,
        expected_schedule_seed=expected_schedule_seed,
        expected_target_adapter=expected_target_adapter,
        expected_grader_adapter=expected_grader_adapter,
    )


def regression_report(args: argparse.Namespace) -> dict[str, Any]:
    """Run a declared regression slice; it is intentionally never a full gate."""

    repo_root = args.repo_root.resolve()
    skill = args.skill
    declared, case_errors = regression_case_sets(
        repo_root,
        skill,
        args.affected_case_id,
        args.adjacent_case_id,
    )
    if not args.allow_llm:
        return regression_failure(
            repo_root,
            skill,
            code="regression.authorization_required",
            message="pass --allow-llm only after confirming the declared regression scope and cost",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if not args.model or not args.grader_model:
        return regression_failure(
            repo_root,
            skill,
            code="regression.model_required",
            message=(
                "program-and-llm-check requires explicit, separately recorded "
                "--model and --grader-model"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if args.model == args.grader_model:
        return regression_failure(
            repo_root,
            skill,
            code="regression.model_independence",
            message=(
                "program-and-llm-check requires different target and grader "
                "model configurations"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if args.runs != 1:
        return regression_failure(
            repo_root,
            skill,
            code="regression.runs_required",
            message="program-and-llm-check requires exactly 1 run per selected case",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if args.schedule_seed is None:
        return regression_failure(
            repo_root,
            skill,
            code="regression.seed_required",
            message="program-and-llm-check requires an explicit --schedule-seed",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if case_errors:
        required_level = (
            "full-validated"
            if any(error["code"] == "regression.case_set_empty" for error in case_errors)
            else "regression-checked"
        )
        return regression_failure(
            repo_root,
            skill,
            code=case_errors[0]["code"],
            message=case_errors[0]["message"],
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            required_level=required_level,
        )
    program_check = program_check_report(repo_root, unit_timeout=300.0)
    if program_check["status"] != "pass":
        return regression_failure(
            repo_root,
            skill,
            code="regression.fast_failed",
            message=(
                "program-check must pass before program-and-llm-check runs "
                "the selected LLM cases"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            program_check=program_check,
        )
    selected = declared["affected"] + declared["adjacent"]
    behavior_args = argparse.Namespace(**vars(args), case_id=selected)
    behavior = behavior_report(behavior_args)
    attempt: dict[str, Any] | None = None
    attempt_path_text = behavior.get("baseline", {}).get("attempt")
    if isinstance(attempt_path_text, str):
        try:
            loaded = yaml_module().safe_load(
                Path(attempt_path_text).read_text(encoding="utf-8")
            )
            if isinstance(loaded, dict):
                attempt = loaded
        except (OSError, UnicodeError):
            pass
    artifact = behavior.get("artifact")
    artifact_path = artifact.get("path") if isinstance(artifact, dict) else None
    artifact_root = Path(artifact_path) if isinstance(artifact_path, str) else None
    contract_errors: list[dict[str, str]] = []
    raw: dict[str, Any] = {}
    if artifact_root is None:
        contract_errors.append(
            {
                "code": "regression.artifact_missing",
                "message": "targeted behavior did not produce a fresh artifact root",
            }
        )
    else:
        contract_errors, raw = regression_artifact_errors(
            artifact_root,
            attempt,
            repo_root=repo_root,
            skill=skill,
            target_model=args.model,
            grader_model=args.grader_model,
            schedule_seed=args.schedule_seed,
            selected_case_ids=set(selected),
        )
    behavior_errors = behavior.get("errors", [])
    errors = [
        *(
            [
                {
                    "code": "regression.targeted_behavior_failed",
                    "message": "declared targeted behavior gate did not pass",
                }
            ]
            if behavior.get("status") != "pass"
            else []
        ),
        *contract_errors,
    ]
    results = (
        attempt.get("results", {}).get("cases", []) if isinstance(attempt, dict) else []
    )
    checked = not errors and bool(results)
    validation = validation_metadata("regression", passed=checked)
    ledger = raw.get("execution_ledger") if isinstance(raw, dict) else None
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "pass" if checked else "fail",
        "mode": "program-and-llm-check",
        "tool_execution": behavior.get("tool_execution", {"status": "not_run"}),
        "gate": {
            "status": "pass" if checked else "blocked",
            "blockers": [error["message"] for error in errors],
        },
        "scope": "regression",
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": {"target": args.model, "grader": args.grader_model},
        "artifact": behavior.get("artifact"),
        "baseline": {
            "status": "provenance_only",
            "acceptance": behavior.get("baseline", {}).get("acceptance", "invalid"),
            "attempt": attempt_path_text,
        },
        "program_check": program_check,
        "fast": program_check,
        "regression": {
            "affected_case_ids": declared["affected"],
            "adjacent_case_ids": declared["adjacent"],
            "case_results": results,
            "targeted_behavior": behavior.get("behavior", {}).get("status", "unknown"),
            "execution_ledger": ledger,
            "snapshot": raw.get("snapshot") if isinstance(raw, dict) else None,
            "runner": raw.get("runner") if isinstance(raw, dict) else None,
            "schedule": raw.get("schedule") if isinstance(raw, dict) else None,
        },
        "behavior": behavior.get("behavior", {"status": "unknown"}),
        "regression_checked": checked,
        "errors": errors,
        "upstream_behavior_errors": behavior_errors,
        "validation_scope": "regression",
        "validation_level": validation["level"],
        "attained_validation_level": validation["attained_level"],
        "validation_conclusion": validation["conclusion"],
        "validation_label": validation["label"],
        "acceptance_status": "passed" if validation["passed"] else "blocked",
        "full_validation": False,
        "next_action": "promote is forbidden for program-and-llm-check; run a fresh full gate for current acceptance"
        if checked
        else "resolve every program-and-llm-check blocker and create a fresh targeted artifact",
    }


def promote_report(repo_root: Path, skill: str) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    try:
        baseline = promote_baseline(repo_root, skill)
        status = "pass"
        errors: list[dict[str, str]] = []
        next_action = "run program-check and bind review to the final candidate SHA"
    except (OSError, ValueError, RuntimeError) as exc:
        baseline = None
        status = "fail"
        errors = [{"code": "promote.rejected", "message": str(exc)}]
        next_action = "fix or replace the rejected latest attempt"
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": status,
        "mode": "promote",
        "tool_execution": {"status": status},
        "gate": baseline.get("gate", {"status": "blocked"})
        if baseline
        else {"status": "blocked"},
        "scope": baseline.get("baseline_kind", "unknown") if baseline else "unknown",
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": baseline.get("runner", {}).get("model") if baseline else None,
        "artifact": baseline.get("artifacts") if baseline else None,
        "baseline": {
            "status": "promoted" if baseline else "rejected",
            "acceptance": baseline.get("acceptance", "invalid") if baseline else "invalid",
        },
        "behavior": {
            "status": "pass" if baseline else "unknown",
            "note": "promotion reuses prior evidence and does not run behavior",
        },
        "errors": errors,
        "validation_scope": "promotion_only",
        "validation_level": "none",
        "attained_validation_level": "none",
        "validation_conclusion": "none",
        "validation_label": "仅晋升记录（不构成验收）",
        "acceptance_status": "blocked",
        "full_validation": False,
        "next_action": next_action,
    }


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['mode']}")
    if report["mode"] == "program-check":
        summary = report["summary"]
        print(
            f"{summary['skills']} skills, {summary['checks']} checks, "
            f"{summary['failures']} failures, {summary['warnings']} warnings"
        )
        behavior = report["behavior"]
        print(
            "behavior runners: "
            f"{len(behavior['present'])} present, "
            f"{len(behavior['contracted'])} contracted, "
            f"{len(behavior['missing'])} missing (not run)"
        )
        for check in report["checks"]:
            if check["status"] != "pass":
                print(f"{check['status'].upper()} {check['id']}")
                for finding in check.get("errors", []):
                    detail = finding.get("message", finding.get("target", ""))
                    print(f"  [{finding['code']}] {detail}")
    elif report["mode"] == "status":
        print(
            f"{len(report['skills'])} skills; "
            f"{report['baseline']['invalid']} invalid current baselines"
        )
    else:
        if report.get("skill"):
            print(f"skill: {report['skill']}")
        print(f"gate: {report['gate'].get('status', 'unknown')}")
        print(f"full validation: {str(report['full_validation']).lower()}")
        for finding in report.get("errors", []):
            print(f"  [{finding['code']}] {finding['message']}")
    print(f"next: {report['next_action']}")


def main(argv: Sequence[str] | None = None) -> int:
    require_python_runtime()
    args = parse_args(argv)
    if args.mode == "program-check":
        report = program_check_report(args.repo_root, unit_timeout=args.unit_timeout)
    elif args.mode == "status":
        report = status_report(args.repo_root)
    elif args.mode == "llm-check":
        report = behavior_report(args)
    elif args.mode == "program-and-llm-check":
        report = regression_report(args)
    else:
        report = promote_report(args.repo_root, args.skill)
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
