#!/usr/bin/env python3
"""Run the repository's cross-platform deterministic validation gate."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

import validate_baselines
import validate_skill


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--unit-timeout",
        type=positive_number,
        default=300.0,
        help="hard timeout in seconds for each deterministic test file",
    )
    return parser.parse_args(argv)


def positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def discover_skills(repo_root: Path) -> list[str]:
    return sorted(
        path.parent.name for path in repo_root.glob("*/SKILL.md") if path.is_file()
    )


def discover_test_files(repo_root: Path) -> list[Path]:
    found = []
    tests_root = repo_root / "tests"
    if tests_root.is_dir():
        found.extend(path for path in tests_root.rglob("test_*.py") if path.is_file())

    evals_root = repo_root / "evals"
    if evals_root.is_dir():
        for skill_root in evals_root.iterdir():
            if skill_root.is_dir():
                found.extend(path for path in skill_root.glob("test_*.py") if path.is_file())
    return sorted(found)


def behavior_inventory(repo_root: Path, skills: Sequence[str]) -> dict[str, list[str]]:
    inventory = {"present": [], "missing": []}
    for skill in skills:
        runner = repo_root / "evals" / skill / "runner.py"
        if runner.is_file():
            inventory["present"].append(skill)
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


def output_tail(value: str | bytes, limit: int = 8000) -> str:
    text = (
        value.decode("utf-8", errors="replace")
        if isinstance(value, bytes)
        else value
    )
    return text if len(text) <= limit else text[-limit:]


def run_process(
    command: Sequence[str],
    cwd: Path,
    *,
    timeout: float,
) -> dict[str, Any]:
    try:
        result = subprocess.run(
            list(command),
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "status": "timeout",
            "command": list(command),
            "exit_code": None,
            "stdout": output_tail(exc.stdout or ""),
            "stderr": output_tail(exc.stderr or ""),
        }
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


def fast_report(repo_root: Path, *, unit_timeout: float) -> dict[str, Any]:
    skills = discover_skills(repo_root)
    inventory = behavior_inventory(repo_root, skills)
    checks = [structure_check(repo_root, skills)]
    checks.extend(skill_checks(repo_root, skills))
    checks.append(baseline_check(repo_root, skills))
    checks.extend(unit_checks(repo_root, timeout=unit_timeout))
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
            "behavior_runner_present": len(inventory["present"]),
            "behavior_missing": len(inventory["missing"]),
        },
        "checks": checks,
        "behavior": {
            "status": "not_run",
            **inventory,
            "note": "Behavior/LLM runners are inventoried only and never executed here.",
        },
        "validation_scope": "deterministic",
        "full_validation": False,
        "next_action": "fix failed deterministic checks"
        if failures
        else "run only the risk-required behavior cases explicitly",
    }


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['mode']}")
    summary = report["summary"]
    print(
        f"{summary['skills']} skills, {summary['checks']} checks, "
        f"{summary['failures']} failures, {summary['warnings']} warnings"
    )
    behavior = report["behavior"]
    print(
        "behavior runners: "
        f"{len(behavior['present'])} present, "
        f"{len(behavior['missing'])} missing (not run)"
    )
    print("full validation: false")
    for check in report["checks"]:
        if check["status"] != "pass":
            print(f"{check['status'].upper()} {check['id']}")
            for finding in check.get("errors", []):
                detail = finding.get("message", finding.get("target", ""))
                print(f"  [{finding['code']}] {detail}")
    print(f"next: {report['next_action']}")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = args.repo_root.resolve()
    report = fast_report(repo_root, unit_timeout=args.unit_timeout)
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
