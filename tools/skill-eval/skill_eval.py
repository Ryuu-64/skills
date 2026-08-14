#!/usr/bin/env python3
"""Run programmatic repository checks and explicitly selected LLM checks."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

import repository_checks
from harbor_behavior import behavior_report
from baseline_contract import (
    behavior_runner_path,
    current_context,
    validate_baseline,
    yaml_module,
)
from promote_baseline import promote_baseline
from receipt_context import candidate_sha, platform_receipt
from regression_check import regression_report
from runtime_contract import require_python_runtime


SOURCE_REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_SUPPORT = SOURCE_REPO_ROOT / "evals"
if str(EVAL_SUPPORT) not in sys.path:
    sys.path.insert(0, str(EVAL_SUPPORT))

RECEIPT_SCHEMA_VERSION = 1
DEFAULT_JOBS = 6
COMMAND_ALIASES = {
    "fast": "check",
    "behavior": "run",
    "regression": "check-and-run",
}
COMMANDS = {
    "check",
    "run",
    "check-and-run",
    *COMMAND_ALIASES,
    "status",
    "accept-baseline",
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
        "check",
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
        "run",
        aliases=["behavior"],
        help="run LLM checks for exactly one explicitly selected skill",
    )
    add_common_arguments(llm_check)
    llm_check.add_argument("--skill", required=True)
    llm_check.add_argument("--allow-llm", action="store_true")
    llm_check.add_argument("--full", action="store_true")
    llm_check.add_argument("--harbor-command", default="harbor")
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
        "check-and-run",
        aliases=["regression"],
        help=(
            "run all programmatic checks, then LLM checks for exactly one "
            "explicitly selected skill"
        ),
    )
    add_common_arguments(program_and_llm_check)
    program_and_llm_check.add_argument("--skill", required=True)
    program_and_llm_check.add_argument("--allow-llm", action="store_true")
    program_and_llm_check.add_argument("--harbor-command", default="harbor")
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
        "accept-baseline",
        help="promote one contract-valid accepted attempt",
    )
    add_common_arguments(promote)
    promote.add_argument("--skill", required=True)
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    values = list(sys.argv[1:] if argv is None else argv)
    if not values:
        values.insert(0, "check")
    elif values[0] != "--help" and values[0] not in COMMANDS:
        values.insert(0, "check")
    parser = build_parser()
    invoked_mode = values[0] if values else "check"
    canonical_mode = COMMAND_ALIASES.get(invoked_mode, invoked_mode)
    skill_option_count = sum(
        value == "--skill" or value.startswith("--skill=") for value in values
    )
    if canonical_mode in {"run", "check-and-run"}:
        if skill_option_count == 0:
            parser.error(f"{canonical_mode} requires --skill <name>")
        if skill_option_count > 1:
            parser.error(f"{canonical_mode} accepts exactly one --skill <name>")
    args = parser.parse_args(values)
    args.invoked_mode = invoked_mode
    args.mode = COMMAND_ALIASES.get(args.mode, args.mode)
    return args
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
            if runner.is_file() and skill in repository_checks.CONTRACTED_BEHAVIOR_RUNNERS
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
    statuses = [
        skill_status(repo_root, skill)
        for skill in repository_checks.discover_skills(repo_root)
    ]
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
        else "run check for programmatic acceptance",
    }
def promote_report(repo_root: Path, skill: str) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    try:
        baseline = promote_baseline(repo_root, skill)
        status = "pass"
        errors: list[dict[str, str]] = []
        next_action = "run check and bind review to the final candidate SHA"
    except (OSError, ValueError, RuntimeError) as exc:
        baseline = None
        status = "fail"
        errors = [{"code": "promote.rejected", "message": str(exc)}]
        next_action = "fix or replace the rejected latest attempt"
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": status,
        "mode": "accept-baseline",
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
    if report["mode"] == "check":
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
        if "evidence" in report:
            print(f"Harbor evidence: {report['evidence'].get('status', 'unknown')}")
        if "behavior" in report:
            print(f"skill behavior: {report['behavior'].get('status', 'unknown')}")
        print(f"gate: {report['gate'].get('status', 'unknown')}")
        print(f"full validation: {str(report['full_validation']).lower()}")
        for finding in report.get("errors", []):
            print(f"  [{finding['code']}] {finding['message']}")
    print(f"next: {report['next_action']}")


def main(argv: Sequence[str] | None = None) -> int:
    require_python_runtime()
    args = parse_args(argv)
    if args.mode == "check":
        report = repository_checks.program_check_report(
            args.repo_root,
            unit_timeout=args.unit_timeout,
        )
    elif args.mode == "status":
        report = status_report(args.repo_root)
    elif args.mode == "run":
        report = behavior_report(args)
    elif args.mode == "check-and-run":
        report = regression_report(args)
    else:
        report = promote_report(args.repo_root, args.skill)
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
