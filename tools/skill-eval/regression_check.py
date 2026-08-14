"""Run explicit check-and-run regression slices and validate their evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

import repository_checks
from artifact_contract import frozen_snapshot_files
from baseline_contract import current_context, yaml_module
from harbor_behavior import behavior_report
from harbor_evidence import uses_harbor
from receipt_context import candidate_sha, platform_receipt
from runner_support import sha256_file, sha256_tree
from validation_levels import validation_metadata


RECEIPT_SCHEMA_VERSION = 1


def _regression_failure(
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
        "mode": "check-and-run",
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


def _regression_case_sets(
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
        known = {row.get("id") for row in current_context(repo_root, skill).cases}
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


def _regression_artifact_errors(
    artifact_root: Path,
    attempt: dict[str, Any] | None,
    *,
    repo_root: Path,
    skill: str,
    target_model: str,
    grader_model: str,
    schedule_seed: int,
    runs: int,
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
        if runner.get("runs_per_case") != runs:
            errors.append(
                {
                    "code": "regression.runner_config",
                    "message": (
                        f"runner.runs_per_case must equal the requested "
                        f"--runs value ({runs})"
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
                repo_root / "tools" / "skill-eval" / "runner_support.py"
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


def regression_report(args: argparse.Namespace) -> dict[str, Any]:
    """Run a declared regression slice; it is intentionally never a full gate."""

    repo_root = args.repo_root.resolve()
    skill = args.skill
    harbor = uses_harbor(repo_root, skill)
    declared, case_errors = _regression_case_sets(
        repo_root,
        skill,
        args.affected_case_id,
        args.adjacent_case_id,
    )
    if not args.allow_llm:
        return _regression_failure(
            repo_root,
            skill,
            code="regression.authorization_required",
            message="pass --allow-llm only after confirming the declared regression scope and cost",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if not harbor and (not args.model or not args.grader_model):
        return _regression_failure(
            repo_root,
            skill,
            code="regression.model_required",
            message=(
                "check-and-run requires explicit, separately recorded "
                "--model and --grader-model"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if not harbor and args.model == args.grader_model:
        return _regression_failure(
            repo_root,
            skill,
            code="regression.model_independence",
            message=(
                "check-and-run requires different target and grader "
                "model configurations"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if args.runs != 1:
        return _regression_failure(
            repo_root,
            skill,
            code="regression.runs_required",
            message="check-and-run requires exactly 1 run per selected case",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if not harbor and args.schedule_seed is None:
        return _regression_failure(
            repo_root,
            skill,
            code="regression.seed_required",
            message="check-and-run requires an explicit --schedule-seed",
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
        )
    if case_errors:
        required_level = (
            "full-validated"
            if any(error["code"] == "regression.case_set_empty" for error in case_errors)
            else "regression-checked"
        )
        return _regression_failure(
            repo_root,
            skill,
            code=case_errors[0]["code"],
            message=case_errors[0]["message"],
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            required_level=required_level,
        )
    program_check = repository_checks.program_check_report(
        repo_root,
        unit_timeout=300.0,
    )
    if program_check["status"] != "pass":
        return _regression_failure(
            repo_root,
            skill,
            code="regression.fast_failed",
            message=(
                "check must pass before check-and-run runs "
                "the selected LLM cases"
            ),
            affected_case_ids=declared["affected"],
            adjacent_case_ids=declared["adjacent"],
            program_check=program_check,
        )
    selected = declared["affected"] + declared["adjacent"]
    behavior_args = argparse.Namespace(**vars(args), case_id=selected, full=False)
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
    if harbor:
        evidence = behavior.get("evidence", {})
        if evidence.get("status") != "pass":
            contract_errors.extend(evidence.get("errors", []))
            if not contract_errors:
                contract_errors.append(
                    {
                        "code": "regression.harbor_evidence",
                        "message": "Harbor evidence is incomplete",
                    }
                )
    elif artifact_root is None:
        contract_errors.append(
            {
                "code": "regression.artifact_missing",
                "message": "targeted behavior did not produce a fresh artifact root",
            }
        )
    else:
        contract_errors, raw = _regression_artifact_errors(
            artifact_root,
            attempt,
            repo_root=repo_root,
            skill=skill,
            target_model=args.model,
            grader_model=args.grader_model,
            schedule_seed=args.schedule_seed,
            runs=args.runs,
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
        "mode": "check-and-run",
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
        "model": behavior.get("model")
        if harbor
        else {"target": args.model, "grader": args.grader_model},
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
        "evidence": behavior.get("evidence", {"status": "unknown"}),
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
        "next_action": "promote is forbidden for check-and-run; run a fresh full gate for current acceptance"
        if checked
        else "resolve every check-and-run blocker and create a fresh targeted artifact",
    }
