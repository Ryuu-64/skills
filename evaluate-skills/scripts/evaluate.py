#!/usr/bin/env python3
"""Validate or evaluate one Agent Skill from any filesystem location."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from runtime_contract import require_python_runtime

require_python_runtime()

from evaluation_results import benchmark_report  # noqa: E402
from harbor_evaluation import (  # noqa: E402
    harbor_command,
    materialize_dataset,
    run_condition,
    select_cases,
)
from harbor_runtime import require_harbor_runtime  # noqa: E402
from receipt_context import evals_receipt, platform_receipt, target_receipt  # noqa: E402
from repository_harbor_suite import (  # noqa: E402
    add_arguments as add_repository_suite_arguments,
    run_repository_suite,
)
from skill_validation.eval_contract import load_evals  # noqa: E402
from target_checks import target_check_report  # noqa: E402


def positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be a number") from exc
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than zero")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)

    validate = subparsers.add_parser(
        "validate", help="validate Agent Skills structure and optional official evals"
    )
    validate.add_argument("--skill-path", type=Path, required=True)
    validate.add_argument("--evals-path", type=Path)
    validate.add_argument("--json", action="store_true")

    run = subparsers.add_parser(
        "run", help="compare a skill with no skill or a previous skill through Harbor"
    )
    run.add_argument("--skill-path", type=Path, required=True)
    run.add_argument("--evals-path", type=Path)
    run.add_argument("--comparison-skill-path", type=Path)
    run.add_argument("--artifact-dir", type=Path, required=True)
    run.add_argument("--case-id", action="append", default=[])
    run.add_argument("--agent", required=True)
    run.add_argument("--model", required=True)
    run.add_argument("--environment", help="Harbor environment provider")
    run.add_argument("--judge", required=True)
    run.add_argument("--judge-model")
    run.add_argument(
        "--verifier-env",
        action="append",
        default=[],
        metavar="NAME",
        help="host environment variable name to pass to the RewardKit verifier",
    )
    run.add_argument(
        "--network-mode", choices=("public", "no-network"), default="public"
    )
    run.add_argument("--harbor-command", default="harbor")
    run.add_argument("--process-timeout", type=positive_number, default=7200.0)
    run.add_argument("--allow-agent-calls", action="store_true")
    run.add_argument("--json", action="store_true")

    repository_suite = subparsers.add_parser(
        "repository-suite",
        help="run one repository-owned Harbor suite",
    )
    add_repository_suite_arguments(repository_suite)
    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    values = sys.argv[1:] if argv is None else list(argv)
    parser = build_parser()
    if values[:1] == ["repository-suite"]:
        try:
            separator = values.index("--")
        except ValueError:
            repository_args = values
            harbor_args = []
        else:
            repository_args = values[:separator]
            harbor_args = values[separator + 1 :]
        args = parser.parse_args(repository_args)
        args.harbor_args = harbor_args
        return args
    return parser.parse_args(values)


def _failure(mode: str, code: str, message: str) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "status": "fail",
        "mode": mode,
        "platform": platform_receipt(),
        "errors": [{"code": code, "message": message}],
        "behavior": {"status": "not_run"},
    }


def _outside_inputs(artifacts: Path, inputs: Sequence[Path]) -> None:
    resolved = artifacts.resolve()
    for item in inputs:
        path = item.resolve()
        if (
            resolved == path
            or resolved.is_relative_to(path)
            or path.is_relative_to(resolved)
        ):
            raise ValueError(
                f"artifact directory and evaluation input must not contain each other: {path}"
            )


def _preservation_errors(
    target: Path,
    target_before: dict[str, Any],
    evals_path: Path,
    evals_before: dict[str, str],
    comparison: Path | None,
    comparison_before: dict[str, Any] | None,
) -> list[dict[str, str]]:
    checks = [
        ("target", lambda: target_receipt(target), target_before),
        ("evals", lambda: evals_receipt(evals_path), evals_before),
    ]
    if comparison is not None:
        checks.append(
            ("comparison", lambda: target_receipt(comparison), comparison_before)
        )
    errors = []
    for label, current, before in checks:
        try:
            changed = current() != before
        except (OSError, RuntimeError, UnicodeError, ValueError) as exc:
            errors.append({"code": f"{label}.unreadable", "message": str(exc)})
        else:
            if changed:
                errors.append(
                    {
                        "code": f"{label}.modified",
                        "message": f"{label} changed during evaluation",
                    }
                )
    return errors


def _run_plan(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any] | None]:
    validation = target_check_report(args.skill_path, evals_path=args.evals_path)
    if validation["status"] != "pass":
        return validation, None
    target = Path(validation["target"]["path"])
    evals_path = (
        args.evals_path.resolve()
        if args.evals_path
        else target / "evals" / "evals.json"
    )
    if not evals_path.is_file():
        return _failure(
            "run",
            "evals.missing",
            "behavior evaluation requires evals/evals.json or --evals-path",
        ), None
    try:
        suite = load_evals(evals_path)
        selected = select_cases(suite, args.case_id)
        comparison = None
        inputs = [target, evals_path]
        if args.comparison_skill_path:
            comparison_validation = target_check_report(
                args.comparison_skill_path, check_evals=False
            )
            if comparison_validation["status"] != "pass":
                return _failure(
                    "run",
                    "comparison.invalid",
                    "comparison skill does not satisfy Agent Skills structure",
                ), None
            comparison = Path(comparison_validation["target"]["path"])
            inputs.append(comparison)
        _outside_inputs(args.artifact_dir, inputs)
        reserved = [
            args.artifact_dir.resolve() / "dataset",
            args.artifact_dir.resolve() / "benchmark.json",
        ]
        conflicts = [str(path) for path in reserved if path.exists()]
        if conflicts:
            raise ValueError(
                "evaluation output already exists: " + ", ".join(conflicts)
            )
        comparison_label = "previous_skill" if comparison else "without_skill"
        verifier_env = list(dict.fromkeys(args.verifier_env))
        invalid_env = [
            name
            for name in verifier_env
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name)
        ]
        if invalid_env:
            raise ValueError(
                "invalid verifier environment names: " + ", ".join(invalid_env)
            )
        missing_env = [name for name in verifier_env if name not in os.environ]
        if args.allow_agent_calls and missing_env:
            return _failure(
                "run",
                "credentials.missing",
                "missing verifier environment variables: " + ", ".join(missing_env),
            ), None
    except (OSError, RuntimeError, UnicodeError, ValueError) as exc:
        return _failure("run", "run.input", str(exc)), None

    dataset = args.artifact_dir.resolve() / "dataset"
    jobs_dir = args.artifact_dir.resolve() / "harbor-jobs"
    plan = {
        "schema_version": 1,
        "status": "pass",
        "mode": "run",
        "backend": "harbor",
        "target": validation["target"],
        "evals": evals_receipt(evals_path),
        "platform": platform_receipt(),
        "selection": {
            "case_ids": [case["id"] for case in selected],
            "case_count": len(selected),
        },
        "agent": args.agent,
        "model": args.model,
        "environment": args.environment,
        "judge": args.judge,
        "judge_model": args.judge_model,
        "network_mode": args.network_mode,
        "credentials": {
            "verifier_env": [
                {"name": name, "available": name not in missing_env}
                for name in verifier_env
            ]
        },
        "comparison": {
            "kind": comparison_label,
            "skill_path": str(comparison) if comparison else None,
        },
        "artifact_dir": str(args.artifact_dir.resolve()),
        "commands": [
            harbor_command(
                dataset,
                jobs_dir,
                job_name="evaluate-skills-with-skill-<run-id>",
                agent=args.agent,
                model=args.model,
                skill=target,
                environment=args.environment,
                executable=args.harbor_command,
            ),
            harbor_command(
                dataset,
                jobs_dir,
                job_name=f"evaluate-skills-{comparison_label}-<run-id>",
                agent=args.agent,
                model=args.model,
                skill=comparison,
                environment=args.environment,
                executable=args.harbor_command,
            ),
        ],
        "authorization": "granted" if args.allow_agent_calls else "required",
        "behavior": {"status": "not_run"},
        "errors": [],
    }
    return plan, {
        "suite": suite,
        "target": target,
        "evals": evals_path,
        "comparison": comparison,
    }


def run_report(args: argparse.Namespace) -> dict[str, Any]:
    plan, inputs = _run_plan(args)
    if inputs is None or not args.allow_agent_calls:
        return plan
    try:
        args.harbor_command = require_harbor_runtime(args.harbor_command)
    except RuntimeError as exc:
        plan.update(
            {
                "status": "fail",
                "authorization": "granted",
                "errors": [{"code": "harbor.runtime", "message": str(exc)}],
            }
        )
        return plan
    target = inputs["target"]
    evals_path = inputs["evals"]
    comparison = inputs["comparison"]
    target_before = target_receipt(target)
    evals_before = evals_receipt(evals_path)
    comparison_before = target_receipt(comparison) if comparison else None

    def preservation_errors() -> list[dict[str, str]]:
        return _preservation_errors(
            target,
            target_before,
            evals_path,
            evals_before,
            comparison,
            comparison_before,
        )

    def failed_run(
        code: str,
        message: str,
        executions: Sequence[dict[str, Any]] = (),
        *,
        behavior: str = "not_run",
    ) -> dict[str, Any]:
        errors = [{"code": code, "message": message}, *preservation_errors()]
        plan.update(
            {
                "status": "fail",
                "authorization": "granted",
                "executions": list(executions),
                "behavior": {"status": behavior},
                "errors": errors,
            }
        )
        return plan

    try:
        dataset, manifest = materialize_dataset(
            inputs["suite"],
            target,
            args.artifact_dir,
            judge=args.judge,
            judge_model=args.judge_model,
            case_ids=args.case_id,
            network_mode=args.network_mode,
            verifier_env=list(dict.fromkeys(args.verifier_env)),
        )
    except (OSError, UnicodeError, ValueError) as exc:
        return failed_run("harbor.materialization", str(exc))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
    jobs_dir = args.artifact_dir.resolve() / "harbor-jobs"
    with_skill = run_condition(
        dataset,
        jobs_dir,
        condition="with-skill",
        agent=args.agent,
        model=args.model,
        skill=target,
        environment=args.environment,
        executable=args.harbor_command,
        timeout=args.process_timeout,
        run_id=run_id,
    )
    if with_skill["execution"]["status"] != "pass":
        return failed_run(
            "harbor.with_skill",
            with_skill["execution"].get("stderr") or "Harbor failed",
            [with_skill],
        )

    comparison_label = "previous-skill" if comparison else "without-skill"
    compared = run_condition(
        dataset,
        jobs_dir,
        condition=comparison_label,
        agent=args.agent,
        model=args.model,
        skill=comparison,
        environment=args.environment,
        executable=args.harbor_command,
        timeout=args.process_timeout,
        run_id=run_id,
    )
    executions = [with_skill, compared]
    if compared["execution"]["status"] != "pass":
        return failed_run(
            "harbor.comparison",
            compared["execution"].get("stderr") or "Harbor failed",
            executions,
            behavior="unknown",
        )

    comparison_key = "previous_skill" if comparison else "without_skill"
    benchmark = benchmark_report(
        manifest,
        Path(with_skill["job_dir"]),
        Path(compared["job_dir"]),
        comparison_label=comparison_key,
    )
    benchmark_path = args.artifact_dir.resolve() / "benchmark.json"
    try:
        with benchmark_path.open("x", encoding="utf-8") as handle:
            json.dump(benchmark, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except OSError as exc:
        return failed_run("artifact.write", str(exc), executions, behavior="unknown")

    preserved = preservation_errors()

    plan.update(
        {
            "status": "fail" if preserved or benchmark["status"] != "pass" else "pass",
            "authorization": "granted",
            "dataset": str(dataset),
            "executions": executions,
            "behavior": {
                "status": benchmark["status"],
                "benchmark": str(benchmark_path),
            },
            "errors": preserved,
        }
    )
    return plan


def emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(f"{report['status'].upper()}: {report['mode']}")
    if report["mode"] == "validate":
        print(f"target: {report['target']['path']}")
        print(f"evals: {report['evals']['status']}")
    else:
        print(f"cases: {report.get('selection', {}).get('case_count', 0)}")
        print(f"authorization: {report.get('authorization', 'unknown')}")
        print(f"behavior: {report.get('behavior', {}).get('status', 'unknown')}")
    for finding in report.get("errors", []):
        print(f"  [{finding['code']}] {finding['message']}")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.mode == "repository-suite":
        return run_repository_suite(args)
    report = (
        target_check_report(args.skill_path, evals_path=args.evals_path)
        if args.mode == "validate"
        else run_report(args)
    )
    emit(report, args.json)
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
