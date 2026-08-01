#!/usr/bin/env python3
"""Run the repository's deterministic gate or one explicit behavior runner."""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import validate_baselines
import validate_skill


BEHAVIOR_REQUIRED_FLAGS = {
    "--skill-path",
    "--eval-file",
    "--runs",
    "--timeout",
    "--artifact-root",
    "--baseline-out",
    "--json",
}


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--behavior",
        metavar="SKILL",
        help="run one explicit model-backed behavior adapter instead of the fast gate",
    )
    parser.add_argument(
        "--allow-llm",
        action="store_true",
        help="required acknowledgement for a model-backed behavior run",
    )
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--model")
    return parser.parse_args(argv)


def discover_skills(repo_root: Path) -> list[str]:
    return sorted(
        path.parent.name for path in repo_root.glob("*/SKILL.md") if path.is_file()
    )


def discover_test_files(repo_root: Path) -> list[Path]:
    roots = (repo_root / "tests", repo_root / "evals")
    return sorted(
        path
        for root in roots
        if root.is_dir()
        for path in root.rglob("test_*.py")
        if path.is_file()
    )


def runner_flags(path: Path) -> set[str]:
    try:
        text = path.read_text(encoding="utf-8-sig")
        tree = ast.parse(text, filename=str(path))
    except (OSError, SyntaxError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "add_argument":
            continue
        for argument in node.args:
            if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                if argument.value.startswith("--"):
                    found.add(argument.value)
    return found


def behavior_inventory(repo_root: Path, skills: Sequence[str]) -> dict[str, list[str]]:
    inventory = {"standard": [], "legacy": [], "missing": []}
    for skill in skills:
        runner = repo_root / "evals" / skill / "runner.py"
        if not runner.is_file():
            inventory["missing"].append(skill)
        elif BEHAVIOR_REQUIRED_FLAGS.issubset(runner_flags(runner)):
            inventory["standard"].append(skill)
        else:
            inventory["legacy"].append(skill)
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
        yaml = validate_skill.yaml_module()
        policy = validate_skill.load_policy(policy_path, yaml)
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
    errors: list[dict[str, str]] = []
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
            errors=errors,
            warnings=warnings,
        )
    return {
        "id": "current-baselines",
        "kind": "deterministic",
        "status": "fail" if errors else "pass",
        "checked": checked,
        "errors": errors,
        "warnings": warnings,
    }


def output_tail(value: str, limit: int = 8000) -> str:
    return value if len(value) <= limit else value[-limit:]


def run_process(command: Sequence[str], cwd: Path) -> dict[str, Any]:
    try:
        result = subprocess.run(
            list(command),
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        return {
            "status": "tool_error",
            "command": list(command),
            "exit_code": None,
            "stdout": "",
            "stderr": str(exc),
        }
    return {
        "status": "pass" if result.returncode == 0 else "fail",
        "command": list(command),
        "exit_code": result.returncode,
        "stdout": output_tail(result.stdout),
        "stderr": output_tail(result.stderr),
    }


def unit_checks(repo_root: Path) -> list[dict[str, Any]]:
    checks = []
    for path in discover_test_files(repo_root):
        process = run_process([sys.executable, str(path)], repo_root)
        checks.append(
            {
                "id": f"unit:{path.relative_to(repo_root).as_posix()}",
                "kind": "unit",
                **process,
                "errors": []
                if process["status"] == "pass"
                else [
                    {
                        "code": "unit.failed",
                        "message": process["stderr"] or process["stdout"],
                    }
                ],
                "warnings": [],
            }
        )
    return checks


def fast_report(repo_root: Path) -> dict[str, Any]:
    skills = discover_skills(repo_root)
    inventory = behavior_inventory(repo_root, skills)
    checks = [structure_check(repo_root, skills)]
    checks.extend(skill_checks(repo_root, skills))
    checks.append(baseline_check(repo_root, skills))
    checks.extend(unit_checks(repo_root))
    failures = [check for check in checks if check["status"] != "pass"]
    warning_count = sum(len(check.get("warnings", [])) for check in checks)
    return {
        "schema_version": 1,
        "status": "fail" if failures else "pass",
        "mode": "fast",
        "repo_root": str(repo_root),
        "summary": {
            "skills": len(skills),
            "checks": len(checks),
            "failures": len(failures),
            "warnings": warning_count,
            "behavior_standard": len(inventory["standard"]),
            "behavior_legacy": len(inventory["legacy"]),
            "behavior_missing": len(inventory["missing"]),
        },
        "checks": checks,
        "behavior": {
            "status": "available"
            if not inventory["legacy"] and not inventory["missing"]
            else "partial",
            **inventory,
            "note": "Behavior/LLM runs are not part of the fast gate.",
        },
        "next_action": "fix failed deterministic checks"
        if failures
        else "run only the risk-required behavior cases explicitly",
    }


def behavior_command(
    repo_root: Path,
    skill: str,
    args: argparse.Namespace,
) -> tuple[list[str], Path]:
    if not args.allow_llm:
        raise ValueError("behavior runs require explicit --allow-llm acknowledgement")
    if args.runs < 1 or args.jobs < 1 or args.timeout < 1:
        raise ValueError("--runs, --jobs, and --timeout must be positive integers")

    skill_path = repo_root / skill
    cases = repo_root / "evals" / skill / "cases.yaml"
    runner = repo_root / "evals" / skill / "runner.py"
    if skill not in discover_skills(repo_root):
        raise ValueError(f"unknown skill: {skill}")
    if not cases.is_file():
        raise ValueError(f"missing behavior cases: {cases}")
    flags = runner_flags(runner)
    if not runner.is_file():
        raise ValueError(f"behavior runner unavailable for {skill}")
    missing = sorted(BEHAVIOR_REQUIRED_FLAGS - flags)
    if missing:
        raise ValueError(
            f"behavior runner for {skill} uses a legacy interface; missing {', '.join(missing)}"
        )
    if args.model and "--model" not in flags:
        raise ValueError(f"behavior runner for {skill} does not accept --model")
    if args.case_id and "--case-id" not in flags:
        raise ValueError(f"behavior runner for {skill} does not accept targeted --case-id runs")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"unified-{timestamp}-{uuid.uuid4().hex[:8]}"
    artifact_root = repo_root / "evals" / skill / "artifacts" / run_id
    baseline_out = repo_root / "evals" / skill / "baselines" / "latest-attempt.yaml"
    command = [
        sys.executable,
        str(runner),
        "--skill-path",
        str(skill_path),
        "--eval-file",
        str(cases),
        "--runs",
        str(args.runs),
        "--timeout",
        str(args.timeout),
        "--artifact-root",
        str(artifact_root),
        "--baseline-out",
        str(baseline_out),
        "--json",
    ]
    if "--jobs" in flags:
        command.extend(["--jobs", str(args.jobs)])
    for case_id in args.case_id:
        command.extend(["--case-id", case_id])
    if args.model:
        command.extend(["--model", args.model])
    return command, artifact_root


def behavior_report(repo_root: Path, args: argparse.Namespace) -> dict[str, Any]:
    try:
        command, artifact_root = behavior_command(repo_root, args.behavior, args)
    except ValueError as exc:
        return {
            "schema_version": 1,
            "status": "fail",
            "mode": "behavior",
            "skill": args.behavior,
            "errors": [{"code": "behavior.unavailable", "message": str(exc)}],
            "next_action": "satisfy the explicit behavior-run contract",
        }
    process = run_process(command, repo_root)
    return {
        "schema_version": 1,
        "status": process["status"],
        "mode": "behavior",
        "skill": args.behavior,
        "artifact_root": str(artifact_root.relative_to(repo_root)),
        "command": process["command"],
        "exit_code": process["exit_code"],
        "stdout": process["stdout"],
        "stderr": process["stderr"],
        "errors": []
        if process["status"] == "pass"
        else [{"code": "behavior.failed", "message": process["stderr"] or process["stdout"]}],
        "next_action": "review the candidate baseline and artifacts"
        if process["status"] == "pass"
        else "preserve the failing trace and fix the smallest protocol gap",
    }


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['mode']}")
    if report["mode"] == "fast":
        summary = report["summary"]
        print(
            f"{summary['skills']} skills, {summary['checks']} checks, "
            f"{summary['failures']} failures, {summary['warnings']} warnings"
        )
        behavior = report["behavior"]
        print(
            "behavior adapters: "
            f"{len(behavior['standard'])} standard, "
            f"{len(behavior['legacy'])} legacy, "
            f"{len(behavior['missing'])} missing (not run)"
        )
        for check in report["checks"]:
            if check["status"] != "pass":
                print(f"{check['status'].upper()} {check['id']}")
                for finding in check.get("errors", []):
                    print(f"  [{finding['code']}] {finding.get('message', finding.get('target', ''))}")
    else:
        print(f"skill: {report.get('skill')}")
        for finding in report.get("errors", []):
            print(f"  [{finding['code']}] {finding['message']}")
    print(f"next: {report['next_action']}")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    report = behavior_report(repo_root, args) if args.behavior else fast_report(repo_root)
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
