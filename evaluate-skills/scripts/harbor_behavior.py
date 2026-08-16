"""Run selected skill behavior through Harbor and record bounded evidence."""

from __future__ import annotations

import argparse
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from baseline_contract import current_context, sha256_tree
from harbor_contract import (
    harbor_calibration_spec,
    uses_harbor,
    validate_harbor_tasks,
)
from harbor_evidence import (
    harbor_calibration_command,
    harbor_command as build_harbor_command,
    read_harbor_version,
    write_harbor_attempt,
)
from process_execution import run_process
from portable_workspace import materialize_workspace
from receipt_context import (
    candidate_sha,
    platform_receipt,
    suite_receipt,
    target_receipt,
)


RECEIPT_SCHEMA_VERSION = 1


def _behavior_failure(
    repo_root: Path,
    skill: str,
    *,
    code: str,
    message: str,
) -> dict[str, Any]:
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "fail",
        "mode": "run",
        "tool_execution": {"status": "not_run"},
        "gate": {"status": "blocked"},
        "scope": "unknown",
        "repo_root": str(repo_root.resolve()),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root.resolve()),
        "platform": platform_receipt(),
        "model": None,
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


def behavior_report(args: argparse.Namespace) -> dict[str, Any]:
    if getattr(args, "skill_path", None) is not None:
        target = args.skill_path.resolve()
        suite = args.suite_path.resolve()
        try:
            before = sha256_tree(target)
            suite_before = suite_receipt(suite)
            workspace, skill = materialize_workspace(
                target,
                suite,
                args.artifact_dir,
                adjacent_skill_paths=args.adjacent_skill_path,
            )
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            return _behavior_failure(
                Path.cwd(),
                Path(args.skill_path).name,
                code="portable.materialization",
                message=str(exc),
            )
        portable_args = argparse.Namespace(**vars(args))
        portable_args.repo_root = workspace
        portable_args.skill = skill
        report = _harbor_behavior_report(portable_args) if uses_harbor(
            workspace, skill
        ) else _behavior_failure(
            workspace,
            skill,
            code="harbor.required",
            message="portable behavior evaluation requires a Harbor suite",
        )
        try:
            after = sha256_tree(target)
            suite_after = suite_receipt(suite)
            report["target"] = target_receipt(target)
            report["suite"] = suite_after
            report["workspace_root"] = str(workspace)
            report.pop("repo_root", None)
            if before != after:
                report["status"] = "fail"
                report["gate"] = {"status": "blocked"}
                report.setdefault("errors", []).append(
                    {
                        "code": "target.modified",
                        "message": "the target changed during portable behavior evaluation",
                    }
                )
            if suite_before["sha256"] != suite_after["sha256"]:
                report["status"] = "fail"
                report["gate"] = {"status": "blocked"}
                report.setdefault("errors", []).append(
                    {
                        "code": "suite.modified",
                        "message": "the suite changed during portable behavior evaluation",
                    }
                )
        except (OSError, ValueError) as exc:
            report["status"] = "fail"
            report["gate"] = {"status": "blocked"}
            report.setdefault("errors", []).append(
                {"code": "target.receipt", "message": str(exc)}
            )
        return report
    repo_root = args.repo_root.resolve()
    if uses_harbor(repo_root, args.skill):
        return _harbor_behavior_report(args)
    return _behavior_failure(
        repo_root,
        args.skill,
        code="harbor.required",
        message="this repository runs skill behavior only through Harbor",
    )


def _harbor_behavior_report(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = args.repo_root.resolve()
    skill = args.skill
    if not args.allow_llm:
        return _behavior_failure(
            repo_root,
            skill,
            code="harbor.authorization_required",
            message="run requires --allow-llm after confirming the selected Harbor cases and cost",
        )
    if bool(args.case_id) == bool(args.full):
        return _behavior_failure(
            repo_root,
            skill,
            code="harbor.scope_required",
            message="select one or more --case-id values, or pass --full; do not use both",
        )
    task_errors = validate_harbor_tasks(repo_root, skill)
    if task_errors:
        report = _behavior_failure(
            repo_root,
            skill,
            code=task_errors[0]["code"],
            message=task_errors[0]["message"],
        )
        report["errors"] = task_errors
        report["evidence"] = {"status": "fail", "errors": task_errors}
        return report
    try:
        context = current_context(repo_root, skill)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        return _behavior_failure(
            repo_root,
            skill,
            code="harbor.case_contract",
            message=str(exc),
        )
    known = {case["id"] for case in context.cases}
    unknown = sorted(set(args.case_id) - known)
    if unknown:
        return _behavior_failure(
            repo_root,
            skill,
            code="harbor.case_unknown",
            message="unknown case IDs: " + ", ".join(unknown),
        )

    try:
        runner_version = read_harbor_version(args.harbor_command)
    except ValueError as exc:
        return _behavior_failure(
            repo_root,
            skill,
            code="harbor.version",
            message=str(exc),
        )

    calibration = harbor_calibration_command(repo_root, skill)
    if calibration is not None:
        calibration_spec = harbor_calibration_spec(repo_root, skill)
        assert calibration_spec is not None
        missing_env = [
            name
            for name in calibration_spec["required_env"]
            if not os.environ.get(name)
        ]
        if missing_env:
            return _behavior_failure(
                repo_root,
                skill,
                code="harbor.calibration_env",
                message="missing calibration environment: " + ", ".join(missing_env),
            )
        calibration_command, calibration_artifacts = calibration
        calibration_artifacts.mkdir(parents=True, exist_ok=True)
        calibration_environment = os.environ.copy()
        calibration_environment["PYTHONUTF8"] = "1"
        calibration_process = run_process(
            calibration_command,
            repo_root,
            timeout=args.process_timeout,
            output_limit=1_000_000,
            environment=calibration_environment,
            output_encoding="utf-8",
        )
        if calibration_process["status"] != "pass":
            return {
                **_behavior_failure(
                    repo_root,
                    skill,
                    code=f"harbor.calibration_{calibration_process['status']}",
                    message=(
                        calibration_process.get("stderr")
                        or "Harbor grader calibration did not pass"
                    ),
                ),
                "calibration_execution": calibration_process,
                "evidence": {"status": "fail"},
                "artifact": {"path": str(calibration_artifacts)},
            }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    job_name = f"{skill}-harbor-{stamp}-{uuid.uuid4().hex[:8]}"
    job_dir = repo_root / "evals" / skill / "artifacts" / "harbor" / job_name
    command = build_harbor_command(
        repo_root,
        skill,
        executable=args.harbor_command,
        job_name=job_name,
        case_ids=args.case_id,
    )
    harbor_environment = os.environ.copy()
    harbor_environment["PYTHONUTF8"] = "1"
    process = run_process(
        command,
        repo_root,
        timeout=args.process_timeout,
        output_limit=1_000_000,
        environment=harbor_environment,
        output_encoding="utf-8",
    )
    if process["status"] != "pass":
        return {
            **_behavior_failure(
                repo_root,
                skill,
                code=f"harbor.{process['status']}",
                message=process.get("stderr") or "Harbor did not complete",
            ),
            "tool_execution": process,
            "evidence": {"status": "fail"},
            "artifact": {"path": str(job_dir)},
        }

    attempt, evidence_errors, attempt_path = write_harbor_attempt(
        repo_root,
        skill,
        job_dir,
        command=command,
        selected_case_ids=args.case_id,
        runner_version=runner_version,
    )
    case_results = attempt.get("results", {}).get("cases", [])
    behavior_passed = bool(case_results) and all(
        isinstance(case, dict) and case.get("result") == "pass"
        for case in case_results
    )
    evidence_passed = not evidence_errors
    return {
        "schema_version": RECEIPT_SCHEMA_VERSION,
        "status": "pass" if evidence_passed and behavior_passed else "fail",
        "mode": "run",
        "tool_execution": {
            "status": process["status"],
            "exit_code": process.get("exit_code"),
            "command": command,
        },
        "evidence": {
            "status": "pass" if evidence_passed else "fail",
            "errors": evidence_errors,
        },
        "behavior": {
            "status": "pass" if behavior_passed else "fail",
            "cases": case_results,
        },
        "gate": attempt.get("gate", {"status": "blocked"}),
        "scope": attempt.get("baseline_kind", "unknown"),
        "repo_root": str(repo_root),
        "skill": skill,
        "candidate_sha": candidate_sha(repo_root),
        "platform": platform_receipt(),
        "model": attempt.get("runner", {}).get("model", "unknown"),
        "artifact": {"path": str(job_dir)},
        "baseline": {
            "status": "recorded",
            "acceptance": attempt.get("acceptance", "candidate"),
            "attempt": str(attempt_path),
        },
        "errors": evidence_errors,
        "validation_scope": attempt.get("baseline_kind", "unknown"),
        "validation_level": "none",
        "attained_validation_level": "none",
        "validation_conclusion": "none",
        "validation_label": "Harbor 证据已记录；skill 行为结果单独报告",
        "acceptance_status": "passed" if attempt.get("acceptance") == "accepted" else "blocked",
        "full_validation": False,
        "next_action": (
            "review the accepted full attempt before accept-baseline"
            if attempt.get("acceptance") == "accepted"
            else "review the recorded Harbor failures; infrastructure evidence remains valid"
        ),
    }
