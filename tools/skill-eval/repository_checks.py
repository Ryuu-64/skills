"""Run deterministic repository structure, policy, baseline, and unit checks."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Sequence

import validate_baselines
from baseline_contract import behavior_runner_path
from harbor_evidence import uses_harbor, validate_harbor_tasks
from process_execution import run_process
from receipt_context import candidate_sha, platform_receipt
from skill_validation import common as validation_common
from skill_validation import policy as validation_policy
from skill_validation import validator as validate_skill
from validation_levels import validation_metadata


RECEIPT_SCHEMA_VERSION = 1


CONTRACTED_BEHAVIOR_RUNNERS = (
    "article-writing",
    "browser-qa",
    "source-code-comments",
    "code-naming",
    "finish-development-branch",
    "memory-maintenance",
    "plain-language",
    "codex-task",
    "codex-task-write-review-loop",
    "conventional-commits",
    "delivery-partner",
    "diagnose",
    "docs-audit",
    "durable-docs-writing",
    "durable-context-placement",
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
    "verification-before-completion",
    "zoom-out",
)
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
        harbor_tasks = repo_root / "evals" / skill / "harbor" / "tasks"
        baseline = repo_root / "evals" / skill / "baselines" / "current.yaml"
        has_harbor_cases = harbor_tasks.is_dir() and any(
            harbor_tasks.glob("*/case.yaml")
        )
        if not cases.is_file() and not has_harbor_cases:
            errors.append(
                {
                    "code": "coverage.cases_missing",
                    "skill": skill,
                    "target": f"{cases} or {harbor_tasks}",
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
    policy_path = repo_root / ".skill-eval.yaml"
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
        harbor_errors = validate_harbor_tasks(repo_root, skill) if uses_harbor(repo_root, skill) else []
        report["errors"].extend(harbor_errors)
        if harbor_errors:
            report["status"] = "fail"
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
        "mode": "check",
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
        else "run only the risk-required LLM cases explicitly with run",
    }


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
